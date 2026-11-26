# Plan de Arquitectura de Migración y Despliegue en Nube: Cloud-Ready Architecture & PWA Offline

> **Plataforma:** Prometheus Engineering Analytics Platform  
> **Versión:** 2.0 (Alineada al Stack Real de la Aplicación)  
> **Ámbito:** Evolución de la infraestructura real (**React + TypeScript + Vite + FastAPI + PostgreSQL 16 + dbt**) hacia despliegue gestionado en Nube (GCP / AWS) y capacidades PWA Offline-First para operaciones en campo.

---

## 1. Verificación del Stack Real vs Tecnologías

Para garantizar que este documento responda con fidelidad a la plataforma y no contenga tecnologías ajenas, se auditaron las dependencias reales del repositorio (`frontend/package.json` y `requirements.txt`):

| Componente | Stack Real Implementado | Estado de Migración a Nube |
| :--- | :--- | :--- |
| **Frontend UI** | **React 18 + TypeScript + Vite + Recharts + Lucide** | Se mantiene React; se habilita soporte **PWA (Service Workers)**. |
| **Backend API** | **FastAPI + Uvicorn + Pydantic + SQLAlchemy 2.0** | Se mantiene FastAPI; contenedorización para Cloud Run / ECS. |
| **Data Warehouse** | **PostgreSQL 16** (`raw`, `curated`, `app`, `audit`) | Migración directa a **Google Cloud SQL / AWS RDS PostgreSQL**. |
| **Transformaciones** | **dbt-core 1.8 + dbt-postgres** | Orquestación mediante Cloud Composer (Airflow) o Cloud Run Jobs. |
| **Machine Learning**| **Scikit-Learn + Pandas + Isolation Forest** | Modelos empaquetados en FastAPI o gestionados vía Vertex AI / SageMaker. |
| **Almacén de Archivos**| Sistema de Archivos Local (`reports/`) | Integración con **Google Cloud Storage (GCS) / AWS S3** para PDFs/Excel. |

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
│   - /api/v1/predictive (ML Inference)  │  │  - Orquestación Cloud Scheduler (Cron)     │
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

### 3.1 Arquitectura del Cliente React PWA
1. **Service Worker (`vite-plugin-pwa`):**
   - Estrategia `NetworkFirst` para endpoints analíticos (`/api/v1/analytics/*`).
   - Estrategia `CacheFirst` para fuentes, iconos Lucide y bundles JS/CSS de la interfaz.
2. **Base de Datos Local IndexedDB (`idb` o `Dexie.js` en React):**
   - Tabla local `outbox_telemetry`: Almacena lecturas ingresadas en campo (ej. vibración, presión de compresores SCADA) cuando `navigator.onLine === false`.
   - Tabla local `cached_projects`: Almacena un snapshot de la Curva S y Ficha 360° de los proyectos para consulta desconectada.
3. **Módulo de Sincronización Automática:**
   - Detecta la reconexión mediante el evento `window.addEventListener('online', ...)`.
   - Envía las lecturas acumuladas al endpoint existente `POST /api/v1/digital-twin/telemetry`.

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

