/**
 * Cola Offline IndexedDB — Prometheus Analytics Platform (PWA Fase 3)
 * Persiste mutaciones críticas de campo (telemetría IoT, acknowledge de alertas)
 * cuando el dispositivo está sin señal y las sincroniza automáticamente al volver en línea.
 */

export interface OfflineMutation {
  id?: number;
  path: string;
  method: "POST" | "PATCH" | "PUT";
  body: string;
  createdAt: string;
}

const DB_NAME = "pap_offline_db";
const STORE_NAME = "mutation_queue";
const DB_VERSION = 1;

// Fallback en memoria para entornos sin IndexedDB (p.ej. tests Vitest en Node)
let memoryFallback: OfflineMutation[] = [];

function hasIndexedDb(): boolean {
  return typeof indexedDB !== "undefined";
}

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, DB_VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME, { keyPath: "id", autoIncrement: true });
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

export async function enqueueOfflineMutation(
  mutation: Omit<OfflineMutation, "id" | "createdAt">
): Promise<OfflineMutation> {
  const item: OfflineMutation = {
    ...mutation,
    createdAt: new Date().toISOString(),
  };
  if (!hasIndexedDb()) {
    const withId = { ...item, id: memoryFallback.length + 1 };
    memoryFallback.push(withId);
    return withId;
  }
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readwrite");
    const store = tx.objectStore(STORE_NAME);
    const req = store.add(item);
    req.onsuccess = () => resolve({ ...item, id: Number(req.result) });
    req.onerror = () => reject(req.error);
  });
}

export async function listOfflineMutations(): Promise<OfflineMutation[]> {
  if (!hasIndexedDb()) {
    return [...memoryFallback];
  }
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readonly");
    const store = tx.objectStore(STORE_NAME);
    const req = store.getAll();
    req.onsuccess = () => resolve((req.result as OfflineMutation[]) || []);
    req.onerror = () => reject(req.error);
  });
}

export async function removeOfflineMutation(id: number): Promise<void> {
  if (!hasIndexedDb()) {
    memoryFallback = memoryFallback.filter((m) => m.id !== id);
    return;
  }
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, "readwrite");
    const store = tx.objectStore(STORE_NAME);
    const req = store.delete(id);
    req.onsuccess = () => resolve();
    req.onerror = () => reject(req.error);
  });
}

export async function flushOfflineMutations(
  sender: (path: string, init: RequestInit) => Promise<unknown>
): Promise<{ synced: number; remaining: number }> {
  const pending = await listOfflineMutations();
  let synced = 0;
  for (const item of pending) {
    try {
      await sender(item.path, { method: item.method, body: item.body });
      if (item.id !== undefined) {
        await removeOfflineMutation(item.id);
      }
      synced += 1;
    } catch {
      // Detener si sigue sin red para preservar orden FIFO
      break;
    }
  }
  const left = await listOfflineMutations();
  return { synced, remaining: left.length };
}
