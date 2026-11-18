# Guía Paso a Paso: Despliegue, Migración PWA Offline-First y Operación Multi-Dispositivo (PC Windows, iPad y Android)

> **Plataforma:** Prometheus Engineering Analytics Platform  
> **Arquitectura Base:** FastAPI + PostgreSQL 16 + React 18 / TypeScript + dbt-core + Vite PWA  
> **Dispositivos Objetivo:** PC Windows 11 (Oficina / Control Tower) + iPad / iPadOS (Safari PWA) + Tablet Android (Chrome PWA)  
> **Propósito:** Procedimiento técnico riguroso, probado y adaptado al 100% del código de esta aplicación para el despliegue local en red LAN, instalación como PWA independiente, sincronización offline en campo y despliegue opcional en contenedores Cloud Run.

---

## Índice de Fases

1. [Fase 0: Auditoría y Preparación del Entorno Local](#fase-0-auditoría-y-preparación-del-entorno-local)
2. [Fase 1: Capa de Base de Datos y Data Warehouse (PostgreSQL 16 + dbt + Seed)](#fase-1-capa-de-base-de-datos-y-data-warehouse-postgresql-16--dbt--seed)
3. [Fase 2: Motor de Almacenamiento Dual de Reportes (Filesystem Local vs. GCS)](#fase-2-motor-de-almacenamiento-dual-de-reportes-filesystem-local-vs-gcs)
4. [Fase 3: Core API FastAPI y Seguridad Multi-Tenant (RBAC + JWT)](#fase-3-core-api-fastapi-y-seguridad-multi-tenant-rbac--jwt)
5. [Fase 4: Capa de Cliente Offline-First (React + IndexedDB/Dexie + PWA en iPad/Android)](#fase-4-capa-de-cliente-offline-first-react--indexeddbdexie--pwa-en-ipadandroid)
6. [Fase 5: Dockerización y Despliegue en Servidor Local / Google Cloud Run](#fase-5-dockerización-y-despliegue-en-servidor-local--google-cloud-run)
7. [Fase 6: Pruebas y Validación en Campo (Simulación Offline & Sincronización)](#fase-6-pruebas-y-validación-en-campo-simulación-offline--sincronización)

---

## Fase 0: Auditoría y Preparación del Entorno Local

### 0.1 Verificación de Puertos y Dependencias
La plataforma requiere 6 servicios coordinados. Verificamos que el entorno disponga de Python 3.12, Node.js 20+ y PostgreSQL 16:
```bash
# En terminal WSL / Ubuntu:
python3 --version   # >= 3.12
node -v             # >= 20.x
psql --version      # >= 16.x

# Verificar que el puerto 5432 de PostgreSQL esté activo
sudo service postgresql status || sudo service postgresql start
```

### 0.2 Variables de Entorno del Sistema (`.env`)
Crear el archivo `.env` en `/home/ingen/engineering_platform/.env`:
```ini
# Core Backend
APP_ENV=production
DEBUG=false
SECRET_KEY=clave_maestra_jwt_segura_de_minimo_32_caracteres_prometheus_2026
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=480

# Base de Datos (PostgreSQL 16)
DB_HOST=localhost
DB_PORT=5432
DB_USER=admin
DB_PASSWORD=tu_password_secreto
DB_NAME=analytics_db
DATABASE_URL=postgresql+psycopg2://admin:tu_password_secreto@localhost:5432/analytics_db

# URLs de Comunicación Interna
SOURCE_APIS_URL=http://localhost:8000
BACKEND_CORE_URL=http://localhost:8001
VITE_API_URL=/api/v1

# Almacenamiento Dual de Reportes
STORAGE_DRIVER=local
STORAGE_LOCAL_PATH=/home/ingen/engineering_platform/reports
GCS_BUCKET_NAME=prometheus-reports-archive
```

---

## Fase 1: Capa de Base de Datos y Data Warehouse (PostgreSQL 16 + dbt + Seed)

### 1.1 Conexión Idempotente con SQLAlchemy Pool (`backend/core/database.py`)
Maneja transacciones seguras con esquemas físicos (`raw`, `curated`, `app`, `audit`):
```python
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
import os

DATABASE_URL = os.getenv(
    "DATABASE_URL", 
    "postgresql+psycopg2://admin:tu_password_secreto@localhost:5432/analytics_db"
)

engine = create_engine(
    DATABASE_URL,
    pool_size=15,
    max_overflow=25,
    pool_recycle=1800,
    pool_pre_ping=True
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

### 1.2 Particionado Físico de Hechos por Rango Anual
Las tablas masivas (`curated.fact_cost`, `curated.fact_schedule`, `curated.fact_scada_readings`) están particionadas físicamente por año (`_2024`, `_2025`, `_2026`, `_default`) para asegurar respuestas sub-segundo en tableros ejecutivos.

### 1.3 Inicialización de Fuentes y Sembrado de Conectores (`backend/services/source_service.py`)
Garantiza que al iniciar la plataforma, los 6 conectores industriales queden registrados automáticamente:
```python
from sqlalchemy import text
from sqlalchemy.orm import Session

DEFAULT_CONNECTORS = [
    {"source_id": "SRC-SCADA-01", "name": "SCADA / IoT Telemetry", "source_type": "API", "endpoint_url": "http://localhost:8000/scada"},
    {"source_id": "SRC-P6-01", "name": "Oracle Primavera P6", "source_type": "API", "endpoint_url": "http://localhost:8000/primavera"},
    {"source_id": "SRC-ERP-01", "name": "ERP Financiero", "source_type": "API", "endpoint_url": "http://localhost:8000/erp"},
    {"source_id": "SRC-CMMS-01", "name": "CMMS Mantenimiento", "source_type": "API", "endpoint_url": "http://localhost:8000/maintenance"},
    {"source_id": "SRC-HR-01", "name": "HR / Fuerza Laboral", "source_type": "API", "endpoint_url": "http://localhost:8000/hr"},
    {"source_id": "SRC-PROC-01", "name": "Procurement & Contratos", "source_type": "API", "endpoint_url": "http://localhost:8000/procurement"},
]

def ensure_default_sources(db: Session):
    for c in DEFAULT_CONNECTORS:
        db.execute(text("""
            INSERT INTO app.data_sources (source_id, name, source_type, endpoint_url, is_active)
            VALUES (:source_id, :name, :source_type, :endpoint_url, TRUE)
            ON CONFLICT (source_id) DO NOTHING
        """), c)
    db.commit()
```

---

## Fase 2: Motor de Almacenamiento Dual de Reportes (Filesystem Local vs. GCS)

### 2.1 Interfaz Unificada de Storage (`backend/services/storage_service.py`)
Permite guardar informes PDF y libros Excel auditables tanto en disco local como en buckets Google Cloud Storage:
```python
import os
import io
from abc import ABC, abstractmethod

class IStorageProvider(ABC):
    @abstractmethod
    def save_file(self, relative_path: str, content: bytes, content_type: str) -> str:
        pass

    @abstractmethod
    def get_file(self, relative_path: str) -> io.BytesIO:
        pass

class LocalStorageProvider(IStorageProvider):
    def __init__(self, base_path: str = "/home/ingen/engineering_platform/reports"):
        self.base_path = os.path.abspath(base_path)
        os.makedirs(self.base_path, exist_ok=True)

    def save_file(self, relative_path: str, content: bytes, content_type: str) -> str:
        full_path = os.path.abspath(os.path.join(self.base_path, relative_path))
        if not full_path.startswith(self.base_path):
            raise PermissionError("Path Traversal detectado")
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "wb") as f:
            f.write(content)
        return full_path

    def get_file(self, relative_path: str) -> io.BytesIO:
        full_path = os.path.join(self.base_path, relative_path)
        with open(full_path, "rb") as f:
            return io.BytesIO(f.read())

class GCSStorageProvider(IStorageProvider):
    def __init__(self, bucket_name: str):
        from google.cloud import storage
        self.client = storage.Client()
        self.bucket = self.client.bucket(bucket_name)

    def save_file(self, relative_path: str, content: bytes, content_type: str) -> str:
        blob = self.bucket.blob(relative_path)
        blob.upload_from_string(content, content_type=content_type)
        return f"gs://{self.bucket.name}/{relative_path}"

    def get_file(self, relative_path: str) -> io.BytesIO:
        blob = self.bucket.blob(relative_path)
        return io.BytesIO(blob.download_as_bytes())

def get_storage_provider() -> IStorageProvider:
    driver = os.getenv("STORAGE_DRIVER", "local")
    if driver == "gcs":
        return GCSStorageProvider(os.getenv("GCS_BUCKET_NAME", "prometheus-reports-archive"))
    return LocalStorageProvider(os.getenv("STORAGE_LOCAL_PATH", "./reports"))
```

---

## Fase 3: Core API FastAPI y Seguridad Multi-Tenant (RBAC + JWT)

### 3.1 Control de Acceso Basado en Roles (`backend/core/security.py`)
Garantiza que Directores, Analistas e Ingenieros operen con los privilegios adecuados:
```python
from datetime import datetime, timedelta, timezone
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from backend.core.database import get_db

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

def require_roles(*allowed_roles: str):
    def role_checker(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
        try:
            payload = jwt.decode(token, "clave_maestra_jwt_segura_de_minimo_32_caracteres_prometheus_2026", algorithms=["HS256"])
            user_role = payload.get("role")
            if user_role not in allowed_roles:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permisos insuficientes para esta operación")
            return payload
        except jwt.PyJWTError:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expirado o inválido")
    return role_checker
```

### 3.2 Rutas REST Reales en `backend/api/v1/`
1. `POST /api/v1/auth/login`: Autentica al Administrador (`admin` / `Admin123!`) y retorna el token Bearer.
2. `GET /api/v1/analytics/executive-summary`: Retorna el consolidado EVM de portafolio para las tarjetas KPI 3D Flip.
3. `GET /api/v1/analytics/projects/{id}`: Retorna la Curva S y Ficha 360° del proyecto para la vista modal.
4. `GET /api/v1/digital-twin/assets/{id}`: Retorna telemetría pivoteada de los 5 sensores de maquinaria.
5. `POST /api/v1/digital-twin/telemetry`: Endpoint de ingesta IoT con detección estadística de anomalías ($> 2.5\sigma$).
6. `POST /api/v1/reports/executive/{fmt}`: Genera y emite el informe descargable en PDF o Excel.

---

## Fase 4: Capa de Cliente Offline-First (React + IndexedDB/Dexie + PWA en iPad/Android)

### 4.1 Configuración de PWA y Host en Vite (`frontend/vite.config.ts`)
Configurado para escuchar en `0.0.0.0` y permitir conexiones desde iPad y tablets Android:
```typescript
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0", // Escucha en toda la interfaz de red local
    port: 5173,
    proxy: {
      "/api": {
        target: "http://localhost:8001",
        changeOrigin: true,
      },
    },
  },
  build: {
    chunkSizeWarningLimit: 800,
  },
});
```

### 4.2 Manifiesto de Aplicación para Pantalla Completa (`frontend/public/manifest.json`)
Permite instalar la plataforma como app nativa en iPad y Android:
```json
{
  "name": "Prometheus Analytics Platform",
  "short_name": "Prometheus",
  "description": "Control Tower de Ingeniería, Curva S y Gemelo Digital",
  "start_url": "/",
  "display": "standalone",
  "orientation": "any",
  "background_color": "#0f172a",
  "theme_color": "#1d4ed8",
  "icons": [
    { "src": "/icon-192.png", "sizes": "192x192", "type": "image/png" },
    { "src": "/icon-512.png", "sizes": "512x512", "type": "image/png" }
  ]
}
```

### 4.3 Base de Datos Local en Navegador con Dexie (`frontend/src/offline/db.ts`)
Persiste lecturas IoT y datos en campo cuando se pierde la conexión Wi-Fi:
```typescript
import Dexie, { Table } from "dexie";

export interface OfflineTelemetryReading {
  id?: number;
  equipment_id: string;
  sensor_type: string;
  reading_value: number;
  unit: string;
  timestamp: string;
  synced: number; // 0 = pendiente, 1 = sincronizado
}

export class PrometheusOfflineDB extends Dexie {
  telemetryQueue!: Table<OfflineTelemetryReading, number>;

  constructor() {
    super("Prometheus_Offline_DB");
    this.version(1).stores({
      telemetryQueue: "++id, equipment_id, sensor_type, synced, timestamp"
    });
  }
}

export const offlineDb = new PrometheusOfflineDB();
```

### 4.4 Motor de Sincronización Automática al Reconectar (`frontend/src/offline/syncEngine.ts`)
```typescript
import { offlineDb } from "./db";
import { apiRequest } from "../api/client";

let isSyncing = false;

export function initSyncEngine() {
  window.addEventListener("online", () => {
    console.info("Red recuperada. Disparando sincronización Outbox...");
    flushOfflineTelemetry();
  });
}

export async function flushOfflineTelemetry() {
  if (isSyncing || !navigator.onLine) return;
  isSyncing = true;

  try {
    const pendings = await offlineDb.telemetryQueue.where("synced").equals(0).toArray();
    for (const item of pendings) {
      try {
        await apiRequest("/digital-twin/telemetry", {
          method: "POST",
          body: JSON.stringify({
            equipment_id: item.equipment_id,
            sensor_type: item.sensor_type,
            reading_value: item.reading_value,
            unit: item.unit
          })
        });
        await offlineDb.telemetryQueue.update(item.id!, { synced: 1 });
      } catch (err) {
        console.warn(`Reintento pendiente para lectura ${item.id}:`, err);
        return;
      }
    }
  } finally {
    isSyncing = false;
  }
}
```

---

## Fase 5: Dockerización y Despliegue en Servidor Local / Google Cloud Run

### 5.1 Dockerfile del Core Backend (`Dockerfile.backend`)
```dockerfile
FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends curl libpq-dev gcc && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8001
CMD ["python", "-m", "backend.main"]
```

### 5.2 Dockerfile del Frontend Nginx / PWA (`Dockerfile.frontend`)
```dockerfile
FROM node:20-alpine AS build
WORKDIR /app
COPY frontend/package*.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY infra/nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
```

### 5.3 Despliegue Gestionado en Google Cloud Run (Opcional en Nube)
```bash
# 1. Compilar imagen del backend en Google Artifact Registry
gcloud builds submit --tag gcr.io/TU_PROYECTO_GCP/prometheus-backend:latest -f Dockerfile.backend .

# 2. Desplegar en Cloud Run conectado a Cloud SQL
gcloud run deploy prometheus-backend \
  --image gcr.io/TU_PROYECTO_GCP/prometheus-backend:latest \
  --region us-central1 \
  --platform managed \
  --add-cloudsql-instances=TU_PROYECTO_GCP:us-central1:analytics-db \
  --set-env-vars="DB_HOST=/cloudsql/TU_PROYECTO_GCP:us-central1:analytics-db,DB_USER=admin,DB_PASSWORD=tu_password_secreto,DB_NAME=analytics_db,STORAGE_DRIVER=gcs,GCS_BUCKET_NAME=prometheus-reports-archive"
```

---

## Fase 6: Pruebas y Validación en Campo (Simulación Offline & Sincronización)

### 6.1 Acceso desde PC Windows, iPad y Tablet Android en Red Wi-Fi
1. En Windows, compruebe la dirección IP local de su Wi-Fi (`ipconfig`, ej. `192.168.1.39`).
2. Si corre bajo WSL, reenvíe el puerto al firewall de Windows:
   ```powershell
   netsh interface portproxy add v4tov4 listenaddress=0.0.0.0 listenport=5173 connectaddress=127.0.0.1 connectport=5173
   netsh interface portproxy add v4tov4 listenaddress=0.0.0.0 listenport=8001 connectaddress=127.0.0.1 connectport=8001
   ```
3. En su **iPad (Safari)** o **Tablet Android (Chrome)** ingrese a:
   $$\text{http://192.168.1.39:5173}$$
4. Inicie sesión con `admin` / `Admin123!`.

### 6.2 Prueba de Interacción Táctil y Tarjetas 3D Flip
* Toque con el dedo sobre cualquier tarjeta KPI (Salud, Presupuesto, EVM): La tarjeta rota suavemente $180^\circ$ en 3D mostrando el desglose cuantitativo y la fórmula DAX correspondiente.
* Toque una barra en el gráfico de proyectos: Se despliega la ventana modal centrada con la Ficha 360° del proyecto sin deformar la vista.

### 6.3 Prueba de Operación Desconectada (Offline Test)
1. En el navegador presione `F12` $\to$ Pestaña **Network** $\to$ Cambiar a **Offline**.
2. Navegue entre proyectos: Las fichas ya cargadas permanecen disponibles en caché.
3. Ingrese a Gemelo Digital y presione **`+ Enviar Lectura IoT`**: El registro se guarda en la cola local IndexedDB (`telemetryQueue`).
4. Vuelva a conectar la red (**Online**): El motor `flushOfflineTelemetry()` envía la lectura automáticamente al backend y actualiza los sensores de `SCADA-EQ001`.
