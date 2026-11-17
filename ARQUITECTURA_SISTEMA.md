# Arquitectura General del Sistema — Prometheus Engineering Platform

> **Versión:** 2.0 (Release 1 a Release 7)  
> **Estado:** 100% Verificado con el Código Real del Repositorio  
> **Fecha:** Noviembre 2026  
> **Ámbito:** Topología de Capas, Puertos, Esquemas de Base de Datos y Flujos de Datos Reales

---

## 1. Verificación del Stack Real en Ejecución

Se auditó el código fuente y los procesos activos en el entorno. La plataforma opera actualmente en los siguientes 6 puertos y servicios:

| Servicio | Puerto | Tecnología / Runtime | Ruta / Proceso Real | Rol en la Plataforma |
| :--- | :---: | :--- | :--- | :--- |
| **Data Warehouse** | `5432` | **PostgreSQL 16** (`analytics_db`) | `localhost:5432` | Esquemas `raw`, `curated`, `app`, `audit` |
| **Simuladores de Origen** | `8000` | **FastAPI + Uvicorn** | `source_apis/main.py` | 6 APIs: SCADA, P6, ERP, CMMS, HR, Procura |
| **Core API Backend** | `8001` | **FastAPI + SQLAlchemy + Scikit-Learn** | `backend/main.py` | 8 Routers: Analytics, Twin, ML, ETL, etc. |
| **Frontend Web** | `5173` | **React 18 + TypeScript + Vite** | `frontend/src/` | 9 Vistas + Bento Grid + 3D Flip Cards |
| **Linaje & Docs dbt** | `8080` | **dbt-core 1.8 + dbt-postgres** | `dbt/engineering_platform/`| Catálogo de datos y grafo acíclico (DAG) |
| **Explorador Analítico**| `8501` | **Streamlit + Plotly** | `analytics/dashboard.py` | Control de ingeniería interactivo |

---

## 2. Diagrama de Capas y Componentes Reales

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        CAPA DE PRESENTACIÓN & EXPERIENCIA (UI/UX)                     │
│  - React 18 + TypeScript + Vite (Puerto 5173)                                         │
│  - Bento Grid Layout + 3D Flip KPI Cards (Rotación Hover con fórmulas DAX)             │
│  - Modales Drill-Down en gráficos de Recharts (Barras de Costo, Dispersión de Riesgo)  │
│  - 9 Vistas Reales:                                                                    │
│    ├── DashboardPage.tsx       (V1: Resumen Ejecutivo, Control Tower, EVM y Salud)     │
│    ├── OperationsPage.tsx      (V2: Costos Contratista y Matriz de Riesgo P×S)         │
│    ├── AssetsWorkforcePage.tsx (V3: Equipos CMMS/SCADA y Productividad de Personal)    │
│    ├── DigitalTwinPage.tsx     (Gemelo Digital multi-sensor y Simulador de Estrés)     │
│    ├── ForecastingPage.tsx     (ML: Cost Forecasting, Delays, Fallas de Equipo)       │
│    ├── AdvancedAnalyticsPage.tsx (Backtesting, Optimización de Cartera y Copilot)     │
│    ├── SourcesEtlPage.tsx      (Registro modal de fuentes y auditoría DQ de dbt)       │
│    ├── UsersPage.tsx           (Gestión de usuarios y asignación de roles RBAC)        │
│    └── LoginPage.tsx           (Autenticación JWT)                                     │
└───────────────────────────────────────────┬────────────────────────────────────────────┘
                                            │ Peticiones HTTPS / REST API / JWT Bearer
                                            ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                         CAPA DE SERVICIOS CORE & APIS (FastAPI)                        │
│  - Puerto 8001 | Uvicorn ASGI Server (`backend/main.py`)                               │
│  - Módulos de API v1 (`backend/api/v1/`):                                              │
│    ├── /auth         (Login, tokens JWT HS256, roles RBAC)                             │
│    ├── /analytics    (EVM, Curva S, Top Proyectos, Tendencias, Desglose)               │
│    ├── /forecasts    (Predicción de costos, retrasos en cronograma, fallas de equipo)  │
│    ├── /advanced     (Copilot AI de ingeniería, optimización de carteras)              │
│    ├── /digital-twin (Telemetría de 5 sensores, simulación de estrés, alertas)         │
│    ├── /etl          (Sync state de 6 fuentes, disparo de pipeline dbt, auditoría DQ)  │
│    ├── /sources      (Catálogo de fuentes en app.data_sources)                         │
│    ├── /users        (CRUD de usuarios en app.users)                                   │
│    └── /reports      (Generación de informes ejecutivos en PDF y Excel)                │
└───────────────────┬────────────────────────────────────────┬───────────────────────────┘
                    │                                        │
                    ▼                                        ▼
┌────────────────────────────────────────┐  ┌────────────────────────────────────────────┐
│      CAPA DE MACHINE LEARNING (MLOps)  │  │      SIMULADORES Y FUENTES EXTERNAS        │
│          (`ml/*.py`)                   │  │               (Puerto 8000)                │
│  - models.py (RandomForestRegressor,   │  │  - primavera_api.py (Oracle P6 WBS/Curva S)│
│    GradientBoosting, LogisticReg)      │  │  - erp_api.py (SAP/ERP Costos e Invoices)  │
│  - anomaly.py (Isolation Forest SCADA) │  │  - scada_api.py (Telemetría multi-sensor)  │
│  - digital_twin.py (Pivoteo 5 sensores)│  │  - maintenance_api.py (Órdenes CMMS)       │
│  - copilot.py & optimization.py        │  │  - hr_api.py & procurement_api.py          │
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
│  │   ESQUEMA RAW        │  │    ESQUEMA CURATED       │  │    ESQUEMA APP & AUDIT    │  │
│  │  (Bronze Layer)      │  │   (Silver/Gold Layer)    │  │                           │  │
│  │ - scada_readings     │  │ - dim_project, dim_date  │  │ - app.users (RBAC)        │  │
│  │ - primavera_activity │  │ - dim_equipment, sensor  │  │ - app.data_sources        │  │
│  │ - erp_transaction    │──┼─> fact_cost (Particionado)│  │ - audit.sync_state        │  │
│  │ - maintenance_order  │  │ - fact_schedule (Partic.)│  │ - audit.data_quality_log  │  │
│  │ - hr_timesheets      │  │ - fact_scada_readings    │  │                           │  │
│  │ - scada_alerts       │  │ - fact_risk, v_risk_dash │  │                           │  │
│  └──────────────────────┘  └─────────────────────────┘  └───────────────────────────┘  │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Esquemas de Base de Datos y Particionamiento Físico

El Data Warehouse en `analytics_db` implementa arquitectura Medallion física sobre PostgreSQL 16:

1. **Esquema `raw` (Capa Bronze):** Ingesta cruda con columnas de trazabilidad (`batch_id`, `source_system`, `source_endpoint`, `ingested_at`).
2. **Esquema `curated` (Capa Silver / Gold):** Modelo dimensional estrella procesado por dbt.
   - **Particionamiento por Rango Anual:**
     - `curated.fact_cost`: Particionada en `fact_cost_2024`, `fact_cost_2025`, `fact_cost_2026`, `fact_cost_default`.
     - `curated.fact_schedule`: Particionada en `fact_schedule_2024`, `fact_schedule_2025`, `fact_schedule_2026`, `fact_schedule_default`.
     - `curated.fact_maintenance`: Particionada en `fact_maintenance_2024`, `fact_maintenance_2025`, `fact_maintenance_2026`.
     - `curated.fact_workforce`: Particionada en `fact_workforce_2024`, `fact_workforce_2025`, `fact_workforce_2026`.
     - `curated.fact_risk`: Particionada en `fact_risk_2024`, `fact_risk_2025`, `fact_risk_2026`.
   - **Vistas Analíticas Materializadas y Marts:**
     - `curated.v_executive_summary`
     - `curated.v_project_dashboard`
     - `curated.v_cost_dashboard`
     - `curated.v_risk_dashboard`
     - `curated.v_maintenance_dashboard`
     - `curated.v_workforce_dashboard`
3. **Esquema `app`:** Gestión de la plataforma (`app.users`, `app.data_sources`, `app.user_activity_audit`).
4. **Esquema `audit`:** Auditoría de sincronización (`audit.sync_state`) y validación de reglas de calidad (`audit.data_quality_log`).

---

## 4. Control de Acceso Basado en Roles (RBAC) Real

Definido en `backend/core/security.py` y reflejado en `frontend/src/config/rbac.ts`:

| Rol de Usuario | Permisos Reales | Vistas Accesibles en Frontend |
| :--- | :--- | :--- |
| **Admin** | Acceso total: lectura, escritura, ETL, ML, usuarios | Todas las 9 vistas + gestión de usuarios + disparar ETL |
| **Executive** | `analytics:read`, `reports:export` | Resumen Ejecutivo, Curva S, Ficha 360°, Exportar PDF/Excel |
| **Director** | `analytics:read`, `reports:export` | Resumen Ejecutivo, Costos, Riesgos, Flota, Exportar PDF/Excel |
| **Analyst** | `analytics:read`, `reports:export` | Resumen Ejecutivo, Costos, Riesgos, Flota, ML, Exportar Excel |
| **Engineer** | `analytics:read`, `twin:telemetry` | Resumen, Equipos/Flota, Gemelo Digital (Envío lectura IoT) |

---

## 5. Resumen de Flujos de Datos Verificados en Vivo

1. **Flujo de Ingesta y Sincronización:**
   - 6 sistemas de origen activos (`hr`, `scada`, `primavera`, `erp`, `procurement`, `maintenance`).
   - El endpoint `/api/v1/etl/sync-state` audita registros sincronizados por fuente en tiempo real.
2. **Flujo EVM de Proyectos:**
   - Cálculo dinámico de Planned Value ($PV$), Actual Cost ($AC$), Earned Value ($EV$), Variación ($CV$), $SPI$ y $CPI$.
   - Fichas 360° con Curva S interactiva mensual y desglose por contratista.
3. **Flujo de Gemelo Digital IoT:**
   - Equipo `SCADA-EQ001` activo con 5 sensores pivoteados (`temperature`, `pressure`, `vibration`, `oil_pressure`, `discharge_temp`).
   - Simulador de estrés operativo en cliente y detección de anomalías ($> 2.5\sigma$) al enviar telemetría en vivo vía modal superior.
