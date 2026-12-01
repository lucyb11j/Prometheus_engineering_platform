import { ApiResponse, TokenData } from "../types/api";

// Access token de corta duración almacenado en memoria + sessionStorage (no localStorage persistente);
// el refresh token vive en cookie HttpOnly gestionada por el backend.
const SESSION_TOKEN_KEY = "pap_access_token";
let inMemoryAccessToken: string | null = null;
let refreshInFlight: Promise<string | null> | null = null;

let onUnauthorizedCallback: (() => void) | null = null;

export function setUnauthorizedHandler(cb: () => void): void {
  onUnauthorizedCallback = cb;
}

export function getStoredToken(): string | null {
  if (inMemoryAccessToken) return inMemoryAccessToken;
  try {
    // Limpiar posible token legacy en localStorage
    localStorage.removeItem("pap_jwt_token");
    const saved = sessionStorage.getItem(SESSION_TOKEN_KEY);
    if (saved) inMemoryAccessToken = saved;
    return saved;
  } catch {
    return inMemoryAccessToken;
  }
}

export function setStoredToken(token: string | null): void {
  inMemoryAccessToken = token;
  try {
    localStorage.removeItem("pap_jwt_token");
    if (token) {
      sessionStorage.setItem(SESSION_TOKEN_KEY, token);
    } else {
      sessionStorage.removeItem(SESSION_TOKEN_KEY);
    }
  } catch {
    // Fallback seguro solo en memoria
  }
}

async function tryRefreshAccessToken(): Promise<string | null> {
  if (refreshInFlight) return refreshInFlight;
  refreshInFlight = (async () => {
    try {
      const resp = await fetch("/api/v1/auth/refresh", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      if (!resp.ok) return null;
      const body = (await resp.json()) as ApiResponse<TokenData>;
      const newToken = body?.data?.access_token || null;
      if (newToken) setStoredToken(newToken);
      return newToken;
    } catch {
      return null;
    } finally {
      refreshInFlight = null;
    }
  })();
  return refreshInFlight;
}

export async function apiRequest<T>(path: string, options: RequestInit = {}, allowRetry = true): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`/api/v1${path}`, {
    ...options,
    headers,
    credentials: "include",
  });

  if (
    response.status === 401 &&
    allowRetry &&
    !path.startsWith("/auth/login") &&
    !path.startsWith("/auth/refresh") &&
    !path.startsWith("/auth/logout")
  ) {
    const refreshed = await tryRefreshAccessToken();
    if (refreshed) {
      return apiRequest<T>(path, options, false);
    }
  }

  if (response.status === 401 && onUnauthorizedCallback && !path.startsWith("/auth/login")) {
    onUnauthorizedCallback();
  }

  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = payload?.detail || payload?.message || `HTTP ${response.status}`;
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }

  return (payload as ApiResponse<T>).data;
}

export async function downloadReportFile(path: string, filename: string): Promise<void> {
  const token = getStoredToken();
  const headers: Record<string, string> = {};
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(`/api/v1${path}`, { headers, credentials: "include" });
  if (!response.ok) {
    throw new Error(`No se pudo descargar el reporte (HTTP ${response.status})`);
  }

  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

