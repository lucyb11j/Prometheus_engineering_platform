# Arquitectura General del Sistema — Prometheus Engineering Platform

> **Versión:** 3.0 (Releases 1–7 Completados + Consola SuperAdmin Multi-Admin)  
> **Estado:** 100% Verificado contra el Código Real del Repositorio  
> **Fecha:** Diciembre 2026  
> **Ámbito:** Topología de Capas, Puertos, Esquemas de Base de Datos, RBAC Multi-Admin y Flujos de Datos Reales

---

## 1. Verificación del Stack Real en Ejecución

Se auditó el código fuente y los procesos activos en el entorno. La plataforma opera en los siguientes servicios y puertos:

| Servicio | Puerto | Tecnología / Runtime | Ruta / Proceso Real | Rol en la Plataforma |
| :--- | :---: | :--- | :--- | :--- |
| **Data Warehouse** | `5432` | **PostgreSQL 16** (`analytics_db`) | `localhost:5432` | Esquemas `staging`, `raw`, `trusted`, `curated`, `app`, `audit`, `metadata` |
| **Simuladores de Origen** | `8000` | **FastAPI + Uvicorn** | `source_apis/main.py` | 6 APIs: SCADA, P6, ERP, CMMS, HR, Procura |
| **Core API Backend** | `8001` | **FastAPI + SQLAlchemy 2.0 + Scikit-Learn + Statsmodels** | `backend/main.py` | **11 Routers v1** + WebSocket SCADA + Cron Scheduler + `/metrics` |
| **Frontend Web PWA** | `5173` | **React 18 + TypeScript + Vite 5 + Leaflet + Recharts** | `frontend/src/` | **11 Vistas** + `ThemeProvider` Light/Dark + IndexedDB Offline Queue |
| **Linaje & Docs dbt** | `8080` | **dbt-core 1.8 + dbt-postgres** | `dbt/engineering_platform/` | Marts, snapshots SCD2, 21 tests y macro `post_hook` de vistas |
| **Explorador Analítico** | `8501` | **Streamlit + Plotly** | `analytics/dashboard.py` | Explorador complementario de ingeniería |
| **Observabilidad** | `9090` | **Prometheus** | `observability/` | Scraping de métricas HTTP/ETL desde `/metrics` |

---

## 2. Diagrama de Capas y Componentes Reales

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                    CAPA DE PRESENTACIÓN & EXPERIENCIA PWA (UI/UX)                      │
│  - React 18 + TypeScript + Vite 5 + React Router 6 (Puerto 5173)                       │
│  - ThemeProvider Light/Dark Centralizado (0% colores hex hardcodeados)                 │
│  - KPI Cards 3D con CSS Grid sin desborde + Recharts (maxBarSize unificado) + Leaflet  │
│  - Service Worker (public/sw.js) + Cola Offline IndexedDB (utils/offlineQueue.ts)      │
│  - 11 Vistas Reales:                                                                   │
│    ├── DashboardPage.tsx        (/dashboard — Control Tower EVM, Curva S, Cash-Flow)   │
│    ├── ProjectDetailView.tsx    (/projects/:projectId — Ficha 360° de proyecto)        │
│    ├── OperationsPage.tsx       (/operations — Costos, Varianza WBS, Heatmap 5×5)      │
│    ├── AssetsWorkforcePage.tsx  (/assets — Equipos ISO 14224 y Fuerza Laboral)         │
│    ├── ForecastingPage.tsx      (/forecasting — AutoML, Holt-Winters, RUL, EMV)        │
│    ├── AdvancedAnalyticsPage.tsx(/advanced — Monte Carlo, Tornado ETC, LinProg, RAG)   │
│    ├── DigitalTwinPage.tsx      (/digital-twin — Mapa Leaflet, WS Live, Simulador)     │
│    ├── SourcesEtlPage.tsx       (/sources-etl — Catálogo fuentes, ETL, Cron, DQ, DLQ)  │
│    ├── UsersPage.tsx            (/users — Gestión Multi-Admin por organización + RLS)  │
│    ├── SuperAdminPage.tsx       (/superadmin — Consola exclusiva SuperAdmin 4 tabs)    │
│    └── LoginPage.tsx            (/login — Autenticación JWT + MFA TOTP RFC 6238)       │
└───────────────────────────────────────────┬────────────────────────────────────────────┘
                                            │ HTTPS / REST API / WSS / JWT Bearer + Cookie
                                            ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                         CAPA DE SERVICIOS CORE & APIS (FastAPI)                        │
│  - Puerto 8001 | Uvicorn ASGI Server (`backend/main.py`) + Scheduler Cron en fondo     │
│  - 11 Módulos de API v1 (`backend/api/v1/`):                                           │
│    ├── /auth         (Login, Refresh con rotación, Logout/Revocación, MFA TOTP)        │
│    ├── /analytics    (EVM, Curva S, Cash-Flow, WBS, Costos, Riesgos, Flota, Personal)  │
│    ├── /forecasts    (Holt-Winters, AutoML Champion/Challenger, RUL, EMV, run_history) │
│    ├── /advanced     (Monte Carlo 2,000 corridas, Tornado ETC, Optimización, RAG)      │
│    ├── /digital-twin (Snapshot 5 sensores, Estrés, Ingesta IoT, Ack, WS /ws/telemetry) │
│    ├── /etl          (Sync state, Run, Jobs, Cron Schedules, DQ, DLQ + Retry)          │
│    ├── /sources      (Catálogo cifrado Fernet en app.data_sources, Test, Preview)      │
│    ├── /users        (CRUD Multi-Admin aislado por organización, RLS, Auditoría)       │
│    ├── /alerts       (Evaluación de umbrales EVM/SCADA y despacho Webhooks FR-060)     │
│    ├── /reports      (Informes ejecutivos PDF, Excel y CSVs filtrados)                 │
│    └── /superadmin   (EXCLUSIVO SuperAdmin: Overview, Upload-Ingest, ML Retrain timed) │
└───────────────────┬────────────────────────────────────────┬───────────────────────────┘
                    │                                        │
                    ▼                                        ▼
┌────────────────────────────────────────┐  ┌────────────────────────────────────────────┐
│      CAPA DE MACHINE LEARNING (MLOps)  │  │      SIMULADORES Y FUENTES EXTERNAS        │
│               (`ml/*.py`)              │  │               (Puerto 8000)                │
│  - models.py (AutoML RF vs GB, K-Fold) │  │  - primavera_api.py (Oracle P6 WBS/Curva S)│
│  - forecasting.py (Holt-Winters, RUL)  │  │  - erp_api.py (SAP/ERP Costos e Invoices)  │
│  - anomaly.py (Isolation Forest SCADA) │  │  - scada_api.py (Telemetría multi-sensor)  │
│  - digital_twin.py (5 sensores + GPS)  │  │  - maintenance_api.py (Órdenes CMMS)       │
│  - copilot.py (TF-IDF Cosine RAG)      │  │  - hr_api.py & procurement_api.py          │
│  - optimization.py (Monte Carlo + LP)  │  │  - data/uploads/ (CSV/Excel/XER SuperAdmin)│
│  - registry.py (artefactos+run_history)│  │                                            │
└───────────────────┬────────────────────┘  └─────────────────────┬──────────────────────┘
                    │                                             │
                    └──────────────────────┬──────────────────────┘
                                           │ Conexión PostgreSQL (psycopg2 / SQLAlchemy)
                                           ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                     CAPA DE DATOS: DATA WAREHOUSE POSTGRESQL 16                        │
│                               (analytics_db:5432)                                      │
│                                                                                        │
│  ┌──────────────────────┐  ┌─────────────────────────┐  ┌───────────────────────────┐  │
│  │  STAGING / RAW /     │  │    ESQUEMA CURATED      │  │    ESQUEMA APP & AUDIT    │  │
│  │  TRUSTED (Bronze/Sil)│  │     (Gold + Marts)      │  │                           │  │
│  │ - scada_readings     │  │ - dim_project, dim_date │  │ - app.users (org+managed) │  │
│  │ - primavera_activity │  │ - dim_location (lat/lon)│  │ - app.data_sources (enc)  │  │
│  │ - erp_transaction    │──┼─> fact_cost (Partic.)   │  │ - app.revoked_tokens      │  │
│  │ - maintenance_order  │  │ - fact_schedule (Part.) │  │ - app.etl_jobs/schedules  │  │
│  │ - hr_timesheets      │  │ - fact_scada_readings   │  │ - app.etl_dlq_entries     │  │
│  │ - scada_alerts       │  │ - mart_project_perf +   │  │ - app.alert_notifications │  │
│  │                      │  │   v_project_dashboard   │  │ - app.alert_ack / audit   │  │
│  └──────────────────────┘  └─────────────────────────┘  └───────────────────────────┘  │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Esquemas de Base de Datos y Particionamiento Físico

El Data Warehouse en `analytics_db` implementa arquitectura Medallion física sobre PostgreSQL 16:

1. **Esquemas `staging`, `raw` y `trusted`:** Ingesta sin pérdida, normalización tipada, reglas de negocio y cuarentena (`audit.rejected_records`).
2. **Esquema `curated` (Capa Gold + dbt Marts):**
   - **Coordenadas Geográficas Nativas:** `curated.dim_location` incluye `latitude` y `longitude` (`warehouse/sql/migrations/001_dim_location_geo.sql` y `dbt/.../stg_location.sql`) para alimentar el mapa interactivo Leaflet.
   - **Particionamiento por Rango Anual:** `fact_cost`, `fact_schedule`, `fact_maintenance`, `fact_workforce` y `fact_risk` particionadas por año (`2024`, `2025`, `2026`, `default`).
   - **Vistas Unificadas con `post_hook`:** `dbt/engineering_platform/macros/refresh_curated_views.sql` garantiza que `curated.v_project_dashboard` y `curated.v_executive_summary` siempre queden sincronizadas sobre `mart_project_performance` tras cada `dbt run`.
3. **Esquema `app`:** `users` (con `organization`, `managed_by`, `allowed_projects`, `mfa_secret_enc`), `user_activity_audit`, `data_sources`, `etl_jobs`, `etl_schedules`, `etl_dlq_entries`, `revoked_tokens`, `alert_notifications`, `alert_acknowledgements`.
4. **Esquema `audit`:** `sync_state`, `data_quality_log`, `pipeline_execution_log`, `rejected_records`.

---

## 4. Control de Acceso Basado en Roles (RBAC), Multi-Admin y RLS

Definido en [`backend/core/security.py`](backend/core/security.py), [`backend/services/auth_service.py`](backend/services/auth_service.py) y [`frontend/src/config/rbac.ts`](frontend/src/config/rbac.ts):

| Rol | Alcance Organizacional / RLS | Permisos Clave en Frontend & API | Vistas y Controles Accesibles |
| :--- | :--- | :--- | :--- |
| **`SuperAdmin`** | **Global** (`Platform Global`, sin restricción RLS) | `platform:superadmin`, `ml:manage`, `digital_twin:manage`, `sources:write`, `etl:run`, `users:manage`, `reports:export` | **Todas las 11 vistas** incluida **Consola SuperAdmin (`/superadmin`)**, creación de múltiples `Admin` por organización, subida directa de archivos, reentrenamiento ML y acciones IoT/SCADA. |
| **`Admin`** | **Solo su `organization`** (sin restricción RLS interna) | `users:manage` (solo subordinados de su org), `analytics:read`, `reports:export`, `sources:read` | Control Tower, Ficha 360°, Operaciones, Activos, ML (lectura), Simulación, Twin (lectura), Fuentes/ETL (lectura) y Usuarios de su organización. **Bloqueado (`403`)** en `/superadmin` y gestión de otros `Admin`/`SuperAdmin`. |
| **`Executive`** | Proyectos en `allowed_projects` (o global si `null`) | `analytics:read`, `reports:export` | Resumen Ejecutivo, Ficha 360°, Proyecciones, Simulación/Copilot y exportación PDF/Excel/CSV. |
| **`Director`** | Proyectos en `allowed_projects` (o global si `null`) | `analytics:read`, `reports:export` | Resumen Ejecutivo, Ficha 360°, Operaciones, Activos/Personal, Proyecciones, Simulación/Copilot y reportes. |
| **`Analyst`** | Proyectos en `allowed_projects` (o global si `null`) | `analytics:read`, `reports:export` | Resumen Ejecutivo, Ficha 360°, Operaciones, Activos/Personal, Proyecciones ML, Simulación/Copilot y exportación de reportes. |
| **`Engineer`** | Proyectos en `allowed_projects` (o global si `null`) | `analytics:read` | Resumen, Ficha 360°, Operaciones, Activos/Mantenimiento, Proyecciones y monitoreo del Gemelo Digital SCADA (solo lectura de controles técnicos). |

---

## 5. Flujos de Datos Verificados en Vivo

1. **Ingesta, Verificación y DLQ:** 6 sistemas fuente (`hr`, `scada`, `primavera`, `erp`, `procurement`, `maintenance`) + subida directa de archivos por `SuperAdmin` (`/api/v1/superadmin/upload-ingest`), trazabilidad de última subida/modificación (`audit.sync_state`) y recuperación de registros fallidos en `app.etl_dlq_entries`.
2. **Flujo EVM y Finanzas:** Cálculo dinámico de `PV`, `AC`, `EV`, `CV`, `SPI`, `CPI`, `EAC`, `ETC`, `VAC`, `TCPI`, Cash-Flow y Varianza WBS divergente.
3. **Gemelo Digital SCADA en Tiempo Real + Offline:** WebSocket autenticado (`/api/v1/digital-twin/ws/telemetry`), mapa interactivo Leaflet con tiles adaptativos Light/Dark, simulador de estrés y cola IndexedDB (`offlineQueue.ts`) que sincroniza automáticamente al recuperar conexión.
