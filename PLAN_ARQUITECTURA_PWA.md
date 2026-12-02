# Plan de Arquitectura de Migración y Despliegue en Nube: Cloud-Ready Architecture & PWA Offline

> **Plataforma:** Prometheus Engineering Analytics Platform  
> **Versión:** 2.1 (Actualizado Diciembre 2026 — PWA + IndexedDB Offline Queue + WebSocket SCADA Implementados)  
> **Ámbito:** Evolución de la infraestructura real (**React 18 + TypeScript + Vite 5 + Leaflet + FastAPI + PostgreSQL 16 + dbt**) hacia despliegue gestionado en Nube (GCP / AWS) y capacidades PWA Offline-First ya operativas para campo.

---

## 1. Verificación del Stack Real vs Tecnologías

Para garantizar que este documento responda con fidelidad a la plataforma y no contenga tecnologías ajenas, se auditaron las dependencias reales del repositorio (`frontend/package.json` y `requirements.txt`):

| Componente | Stack Real Implementado | Estado Actual & Migración a Nube |
| :--- | :--- | :--- |
| **Frontend UI & PWA** | **React 18 + TypeScript + Vite 5 + Recharts + Leaflet + Lucide + ThemeContext** | **PWA Implementada:** `frontend/public/sw.js`, `manifest.webmanifest`, iconos y cola offline IndexedDB nativa (`frontend/src/utils/offlineQueue.ts`). |
| **Backend API** | **FastAPI + Uvicorn + Pydantic v2 + SQLAlchemy 2.0 + WebSocket** | **Implementado:** 11 routers v1 (`/api/v1/forecasts`, `/api/v1/digital-twin/ws/telemetry`, `/api/v1/superadmin/*`, `/api/v1/etl/dlq*`); listo para Cloud Run / ECS. |
| **Data Warehouse** | **PostgreSQL 16** (`staging`, `raw`, `trusted`, `curated`, `app`, `audit`) | Migración directa a **Google Cloud SQL / AWS RDS PostgreSQL**. |
| **Transformaciones** | **dbt-core 1.8 + dbt-postgres** (21 tests + `post_hook` vistas) | Orquestación mediante Scheduler interno (`scheduler_service.py`), Cloud Composer o Cloud Run Jobs. |
| **Machine Learning** | **Scikit-Learn (AutoML RF vs GB + IsolationForest) + Statsmodels (Holt-Winters) + SciPy (`linprog`) + TF-IDF RAG** | Empaquetado en FastAPI con registro `ml/artifacts/registry.json` (`run_history`) o desplegable en Vertex AI / SageMaker. |
| **Almacén de Archivos** | Local (`reports/`, `data/uploads/` vía SuperAdmin upload-ingest) | Integrable con **Google Cloud Storage (GCS) / AWS S3** para PDFs, Excel y archivos subidos. |

---

## 2. Diagrama de la Arquitectura de Nube (Target GCP / AWS)

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│             CLIENTE INDUSTRIAL PWA (React 18 + Vite + IndexedDB Local)                │
│  - Service Worker (Cache de assets estáticos y páginas)                                │
│  - Persistencia Offline en Navegador: Outbox de lecturas SCADA y reportes en campo     │
└───────────────────────────────────────────┬────────────────────────────────────────────┘
                                            │ HTTPS / WSS / REST API (JWT Bearer)
                                            ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        EDGE & INGRESS: Cloud Load Balancing + CDN                      │
│  - Terminación SSL/TLS, Google Cloud Armor (WAF & Rate Limiting)                       │
│  - Enrutamiento: /* -> Frontend Bucket / API -> Cloud Run Backend Gateway             │
└───────────────────┬────────────────────────────────────────┬───────────────────────────┘
                    │                                        │
                    ▼                                        ▼
┌────────────────────────────────────────┐  ┌────────────────────────────────────────────┐
│   BACKEND GATEWAY (Google Cloud Run)   │  │       SERVICIOS DE SIMULACIÓN Y ETL        │
│   FastAPI Microservices (Docker)       │  │               (Cloud Run Jobs)             │
│   - /api/v1/analytics                  │  │  - pipelines/ (Ingesta SCADA, P6, ERP)     │
│   - /api/v1/digital-twin               │  │  - dbt runner (Modelos Curated y Marts)    │
│   - /api/v1/forecasts (AutoML/HW)      │  │  - Orquestación Cloud Scheduler (Cron)     │
└───────────────────┬────────────────────┘  └─────────────────────┬──────────────────────┘
                    │                                             │
                    └──────────────────────┬──────────────────────┘
                                           │ VPC Private Service Connect (5432)
                                           ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│              DATA WAREHOUSE GESTIONADO: Cloud SQL for PostgreSQL 16                    │
│                                                                                        │
│  ┌──────────────────────┐  ┌─────────────────────────┐  ┌───────────────────────────┐  │
│  │   ESQUEMA RAW        │  │    ESQUEMA CURATED       │  │    ESQUEMA APP & AUDIT    │  │
│  │  (Bronze Layer)      │  │   (Silver/Gold Layer)    │  │                           │  │
│  │ - scada_readings     │  │ - fact_cost (Particionado)│  │ - app.users (RBAC)        │  │
│  │ - primavera_tasks    │──┼─> fact_schedule (Curva S)│  │ - app.data_sources        │  │
│  │ - erp_transactions   │  │ - fact_scada_readings    │  │ - audit.sync_state        │  │
│  │ - maintenance_orders │  │ - v_risk_dashboard       │  │ - audit.data_quality_log  │  │
│  └──────────────────────┘  └─────────────────────────┘  └───────────────────────────┘  │
└───────────────────┬────────────────────────────────────────────────────────────────────┘
                    │ Respaldo y Archivos Pesados
                    ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│             OBJECT STORAGE: Google Cloud Storage (GCS) / AWS S3                        │
│  - gs://prometheus-reports/ (Informes ejecutivos en PDF y Excel auditables)            │
│  - gs://prometheus-ml-models/ (Modelos serializados .pkl / Random Forest)              │
│  - gs://prometheus-raw-backups/ (Archivos Parquet y dumps de contingencia)              │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Estrategia PWA Offline-First para Supervisión en Campo

En megaproyectos de minería o infraestructura vial remota, los ingenieros supervisores pierden conectividad celular periódicamente.

### 3.1 Arquitectura del Cliente React PWA (Implementada en R3)
1. **Service Worker (`frontend/public/sw.js` + `manifest.webmanifest`):**
   - Estrategia `NetworkFirst` con fallback SPA/caché para endpoints analíticos (`/api/v1/analytics/*`).
   - Estrategia `CacheFirst` para assets estáticos, iconos SVG/PNG y bundles JS/CSS.
2. **Base de Datos Local IndexedDB Nativa (`frontend/src/utils/offlineQueue.ts`):**
   - Store local de telemetría offline: encola lecturas SCADA enviadas en campo cuando `navigator.onLine === false` o ante fallos de red.
   - Indicador visual de lecturas pendientes y botón de sincronización manual en `DigitalTwinPage.tsx`.
3. **Módulo de Sincronización Automática (`frontend/src/App.tsx`):**
   - Detecta la reconexión mediante `window.addEventListener('online', ...)` y vacía la cola automáticamente hacia `POST /api/v1/digital-twin/telemetry`.

---

## 4. Almacenamiento de Archivos en Nube (Cloud Storage)

Actualmente la plataforma exporta reportes en PDF y Excel mediante el endpoint `/api/v1/reports/executive/{fmt}` escribiendo en buffers de memoria.

### Integración con Google Cloud Storage (GCS):
- Para preservar el historial auditable de reportes directivos, se añade la persistencia en bucket:
  ```python
  from google.cloud import storage

  def upload_report_to_gcs(bucket_name: str, file_bytes: bytes, destination_blob: str) -> str:
      """Sube reporte generado a GCS y devuelve URI firmado o privado."""
      client = storage.Client()
      bucket = client.bucket(bucket_name)
      blob = bucket.blob(destination_blob)
      blob.upload_from_string(file_bytes, content_type="application/pdf")
      return f"gs://{bucket_name}/{destination_blob}"
  ```
- **Fallback Local:** En entornos de desarrollo local o WSL, la plataforma sigue guardando en disco local sin requerir credenciales de nube obligatorias.

---

## 5. Plan de Ejecución de la Migración a Nube en 4 Fases

### Fase 1: Empaquetado y Pruebas en Contenedores (Completado)
- Dockerfile para Core API (`Dockerfile.backend`).
- Dockerfile para Frontend React (`Dockerfile.frontend`).
- Orquestación mediante `docker-compose.yml` validada con PostgreSQL 16 y Prometheus Observability.

### Fase 2: PWA y Capacidades Offline en React
- Instalación de `vite-plugin-pwa` en `frontend/`.
- Configuración de `manifest.json` e iconos adaptativos para instalación en tablets y smartphones de supervisores.
- Implementación de cola local Outbox en IndexedDB para el módulo de Gemelo Digital e IoT.

### Fase 3: Despliegue de Datos en Cloud SQL PostgreSQL
- Creación de instancia Cloud SQL PostgreSQL 16 con disco SSD auto-escalable.
- Ejecución de migraciones DDL (`raw`, `curated`, `app`, `audit`) y primer ciclo `dbt run`.
- Configuración de réplica de lectura para consultas analíticas de reportabilidad pesada.

### Fase 4: Despliegue Serverless de Servicios en Cloud Run
- Despliegue del contenedor FastAPI en Google Cloud Run con escalado automático de 1 a 10 instancias.
- Despliegue del frontend estático en Cloud Storage + Cloud CDN (o Cloud Run con Nginx).
- Enlace seguro mediante VPC Connector hacia Cloud SQL.

