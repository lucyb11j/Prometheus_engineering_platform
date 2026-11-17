# Plan de Arquitectura de Migración y Modernización: Nuxt 3 Full-Stack + MongoDB Atlas + Cloud Storage + PWA Offline

> **Fecha:** Noviembre 2026  
> **Plataforma:** Prometheus Engineering Platform  
> **Ámbito:** Evolución arquitectónica hacia cliente PWA offline-first, persistencia distribuida y microservicios en nube

---

## 1. Visión General y Motivación Estratégica

La arquitectura actual de **Prometheus Analytics Platform** está optimizada para procesamiento analítico local de alto rendimiento (Data Warehouse en PostgreSQL con particionado por rango, modelos dimensionales dbt, transformaciones Curated y API FastAPI).

El presente documento define la **arquitectura técnica de evolución y migración** para escenarios donde se requiera:
1. **Operación en Campo Desconectada (Offline-First):** Inspecciones de obra en túneles, minas a tajo abierto o subestaciones eléctricas sin cobertura celular mediante **PWA (Progressive Web App)** con base de datos local en el navegador (**IndexedDB / Dexie.js**).
2. **Esquema Documental Flexible:** Almacenamiento de metadatos no estructurados de equipos, bitácoras de mantenimiento, fotos de inspección y checklists variables mediante **MongoDB Atlas**.
3. **Almacenamiento de Archivos Pesados en Nube:** Respaldo de ortofotos, planos CAD/BIM, reportes PDF y telemetría histórica comprimida en **Google Cloud Storage (GCS)** con fallback a almacenamiento local S3-compatible (MinIO).
4. **Capa Web Unificada:** Migración o integración frontend/backend con **Nuxt 3 Full-Stack (Vue 3, Nitro Engine, SSR/SSG y Server Routes)**.

---

## 2. Arquitectura de Coexistencia Híbrida (SQL Relacional + NoSQL Documental)

Para analítica de ingeniería y Earned Value Management (EVM), el motor relacional OLAP (PostgreSQL) es insustituible para cálculos agregados y cumplimiento ACID. La modernización plantea una **arquitectura políglota**:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        CLIENTE PWA (Nuxt 3 / Vue 3 + Dexie.js)                         │
│  - Cache de activos offline (Service Worker)                                           │
│  - Base de datos local IndexedDB (Dexie.js): Outbox de lecturas IoT, actas y fotos    │
└───────────────────────────────────────────┬────────────────────────────────────────────┘
                                            │ Sincronización Bidireccional (HTTPS/JSON)
                                            ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│               CAPA DE SERVICIOS Y GATEWAY: Nuxt 3 Nitro Server / FastAPI               │
│  - Rutas de API Serverless /api/*                                                      │
│  - Control de Acceso Basado en Roles (RBAC) con JWT                                    │
│  - Gestor de Sincronización y Resolución de Conflictos                                 │
└───────────────────┬────────────────────────────────────────┬───────────────────────────┘
                    │                                        │
                    ▼                                        ▼
┌────────────────────────────────────────┐  ┌────────────────────────────────────────────┐
│      MOTOR ANALÍTICO OLAP (PostgreSQL) │  │     ALMACÉN DOCUMENTAL & AUDITORÍA         │
│  - Data Warehouse (curated.fact_*)     │  │                (MongoDB Atlas)             │
│  - Vistas y Marts de Curva S / EVM     │  │  - Checklists de campo no estructurados    │
│  - Modelos dbt y agregaciones rápidas  │  │  - Metadatos de inspección y bitácoras     │
└────────────────────────────────────────┘  └─────────────────────┬──────────────────────┘
                                                                  │ Referencia de URIs
                                                                  ▼
                                            ┌────────────────────────────────────────────┐
                                            │     ALMACENAMIENTO DE OBJETOS BLOB         │
                                            │      (Google Cloud Storage / MinIO)        │
                                            │  - Planos de infraestructura y fotos       │
                                            │  - Archivos PDF exportados y modelos ML    │
                                            └────────────────────────────────────────────┘
```

---

## 3. Especificación Técnica de Componentes

### 3.1 Cliente PWA Offline con Dexie.js (IndexedDB)
El inspector o ingeniero de campo debe registrar lecturas de sensores y observaciones de avance sin conexión.

#### Esquema de Base de Datos Local en el Navegador (`db.ts`):
```typescript
import Dexie, { Table } from 'dexie';

export interface LocalInspectionReading {
  id?: number;
  equipmentId: string;
  sensorType: string;
  readingValue: number;
  unit: string;
  timestamp: string;
  syncStatus: 'pending' | 'synced' | 'conflict';
  photoBlob?: Blob;
}

export class PrometheusLocalDB extends Dexie {
  readings!: Table<LocalInspectionReading>;

  constructor() {
    super('PrometheusOfflineDB');
    this.version(1).stores({
      readings: '++id, equipmentId, sensorType, syncStatus, timestamp'
    });
  }
}

export const localDb = new PrometheusLocalDB();
```

#### Estrategia de Sincronización (Background Sync / Outbox Pattern):
1. **Guardado Local:** Si `navigator.onLine === false`, la transacción se escribe en IndexedDB con `syncStatus = 'pending'`.
2. **Reconexión:** Al dispararse el evento `window.addEventListener('online', ...)`, el Service Worker procesa la cola Outbox contra el endpoint `POST /api/v1/sync/batch`.
3. **Resolución de Conflictos:** Estrategia *Last-Write-Wins (LWW)* respaldada por marcas de tiempo en milisegundos con firma HMAC del usuario.

---

### 3.2 Persistencia Documental con MongoDB Atlas
MongoDB Atlas almacena documentos flexibles de órdenes de inspección y bitácoras de incidentes.

#### Colecciones Propuestas:
- **`inspections`:** Inspecciones técnicas con coordenadas GPS, árbol de componentes y listas dinámicas de verificación.
- **`audit_logs`:** Registro inmutable de actividad de usuarios, exportaciones y sincronizaciones.
- **`equipment_specifications`:** Fichas técnicas de fabricantes (CAT, Komatsu, Volvo) con manuales y tolerancias operativas variables.

```json
{
  "_id": "INS-2026-0042",
  "project_id": "P6-PRJ001",
  "equipment_id": "MNT-EQ004",
  "inspector_id": "HR-EMP004",
  "inspection_date": "2026-11-17T14:30:00Z",
  "checklist_results": [
    { "item": "Presión de aceite de motor", "value": 62.4, "unit": "psi", "status": "PASS" },
    { "item": "Desgaste de rodillos de oruga", "value": 18.2, "unit": "mm", "status": "WARN" }
  ],
  "attachments": [
    { "storage_uri": "gs://prometheus-artifacts-prod/inspections/INS-0042-front.jpg", "type": "image/jpeg" }
  ],
  "sync_metadata": { "received_at": "2026-11-17T14:32:10Z", "client_version": "PWA-1.2.0" }
}
```

---

### 3.3 Almacenamiento en Google Cloud Storage (GCS)
Para archivar documentación técnica pesada y respaldos:
- **Bucket `prometheus-reports-archive`:** Almacenamiento de informes ejecutivos en PDF y hojas Excel generadas.
- **Bucket `prometheus-telemetry-lake`:** Archivos Parquet diarios con la telemetría SCADA para entrenamiento de modelos de Machine Learning.
- **Bucket `prometheus-cad-drawings`:** Planos de arquitectura y esquemáticos de ingeniería.

---

## 4. Hoja de Ruta de Implementación de la Migración

```
Fase 1: Capa Local PWA ───> Fase 2: Conector Mongo Atlas ───> Fase 3: Gateway Nuxt 3 ───> Fase 4: Despliegue GCP
(Service Worker + Dexie)     (Persistencia Documental)        (Server Routes Full-Stack)   (Cloud Run + GCS)
```

1. **Fase 1 (PWA & Offline DB):** Habilitar `vite-plugin-pwa` en el cliente actual, configurar Service Workers con política `Stale-While-Revalidate` y persistencia IndexedDB vía Dexie.js.
2. **Fase 2 (Almacén Documental):** Crear cluster M0/M10 en MongoDB Atlas e integrar motor `motor` / `pymongo` en FastAPI para bitácoras y checklists de campo.
3. **Fase 3 (GCS Blob Storage):** Configurar cliente `@google-cloud/storage` para subida de fotos y reportes con URLs firmadas (Signed URLs con expiración de 15 minutos).
4. **Fase 4 (Despliegue Nuxt 3):** Empaquetar el frontend/backend en contenedor Docker para despliegue serverless en **Google Cloud Run**.
