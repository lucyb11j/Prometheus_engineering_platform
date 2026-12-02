# Prometheus Analytics Platform (PAP)

> **Versión:** 2.0 (Releases 1–7 Completados + Consola SuperAdmin Multi-Admin)  
> **Estado:** Producción Local / Docker / Cloud-Ready — Verificado con `88/88` tests `pytest`, `21/21` `dbt test`, `6/6` `vitest` y `0` errores ESLint/Bandit/Mypy/Ruff.

## Overview

**Prometheus Analytics Platform (PAP)** es una plataforma empresarial de analítica de ingeniería, control de proyectos (EVM PMI), confiabilidad de activos (ISO 14224), analítica predictiva (AutoML / Holt-Winters), AI Copilot (RAG) y Gemelo Digital SCADA en tiempo real diseñada para construcción, minería, energía e infraestructura.

---

## Arquitectura Real del Sistema

```text
Fuentes (SCADA, Primavera P6, ERP, CMMS, HR, Procura, CSV/Excel/XER)
     │
     ▼
Ingesta & ETL Medallion (7 etapas + Cron + Dead-Letter Queue)
     │
     ▼
PostgreSQL 16 Data Warehouse (staging → raw → trusted → curated + app + audit)
     │
     ▼
dbt-core 1.8 (Marts + 21 Quality Tests + post_hook vistas curated)
     │
     ▼
Core Backend FastAPI (:8001) ─── ML (AutoML, Holt-Winters, IsolationForest, TF-IDF RAG)
     │                           └── WebSocket SCADA (/api/v1/digital-twin/ws/telemetry)
     ▼
Frontend PWA React 18 + TypeScript + Vite (:5173)
  ├── 11 Vistas (Control Tower, Ficha 360°, Operaciones, Activos, ML, Simulación, Twin, ETL, Usuarios, SuperAdmin)
  ├── ThemeProvider Centralizado Light/Dark (0% colores hex hardcodeados)
  ├── Mapa Interactivo Leaflet (coordenadas GPS nativas en dim_location)
  └── Service Worker + Cola Offline IndexedDB (campo sin señal)
```

---

## Stack Tecnológico Verificado

| Capa | Tecnologías Implementadas |
| :--- | :--- |
| **Backend API** | Python 3.12, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0, JWT (`HS256` + `HttpOnly` refresh + revocación), MFA TOTP (RFC 6238), cifrado Fernet |
| **Data Warehouse & ELT** | PostgreSQL 16 (particionamiento anual), `dbt-core 1.8` + `dbt-postgres`, Pipeline Medallion 7 etapas + DLQ + Cron Scheduler |
| **Machine Learning & Optimización** | `scikit-learn` (AutoML Champion/Challenger `RandomForest` vs `GradientBoosting` + `IsolationForest`), `statsmodels` (Holt-Winters Damped Trend), `scipy.optimize.linprog`, Monte Carlo (2,000 corridas), TF-IDF + Cosine RAG Copilot |
| **Frontend & PWA** | React 18, TypeScript 5, Vite 5, React Router 6, Recharts, Leaflet (`leaflet`), Lucide Icons, CSS Variables (`ThemeContext` Light/Dark), Service Worker + IndexedDB (`offlineQueue.ts`) |
| **BI & Reportes** | Exportación PDF (ReportLab), Excel (OpenPyXL), CSV filtrados, Power BI (`analytics/powerbi/`), Streamlit Demo (`analytics/dashboard.py`) |
| **Calidad & DevOps** | Docker Compose, Nginx, Prometheus Metrics (`/metrics`), `pytest` (88 tests), `vitest` (6 tests), `ruff`, `bandit`, `mypy`, `eslint` |

---

## Modelo de Roles RBAC y Jerarquía Multi-Admin

La plataforma implementa **6 roles** con aislamiento organizacional (`organization`, `managed_by`) y seguridad a nivel de fila (**RLS** mediante `allowed_projects`):

| Rol | Alcance Organizacional | Gestión de Usuarios | Módulos y Capacidades Exclusivas |
| :--- | :--- | :--- | :--- |
| **`SuperAdmin`** | **Global** (`Platform Global`) | Crea y administra múltiples **`Admin`** por organización y cualquier usuario del sistema. | **Acceso exclusivo** a `/superadmin` (subida directa CSV/Excel/XER/JSON, verificación de fechas de carga/modificación, fallos de plataforma y tiempos de ejecución ETL/ML/SCADA), reentrenamiento ML (`ml:manage`), control SCADA IoT/Alertas (`digital_twin:manage`), registro de fuentes y ejecución ETL. |
| **`Admin`** | **Aislado a su `organization`** (ej. `Prometheus Corporate`) | Gestiona **solo** roles subordinados (`Executive`, `Director`, `Analyst`, `Engineer`) dentro de su organización. Bloqueado (`403`) para crear `Admin`/`SuperAdmin` o acceder a otras organizaciones. | Control Tower completo, reportes PDF/Excel/CSV, auditoría de usuarios de su organización y asignación RLS (`allowed_projects`). |
| **`Executive`** | Proyectos permitidos (RLS) | Sin gestión de usuarios | Resumen Ejecutivo EVM, Ficha 360°, Proyecciones, Simulación/Copilot y exportación de reportes. |
| **`Director`** | Proyectos permitidos (RLS) | Sin gestión de usuarios | Resumen Ejecutivo, Operaciones (Costos/WBS/Riesgos), Activos/Personal, Proyecciones, Simulación y reportes. |
| **`Analyst`** | Proyectos permitidos (RLS) | Sin gestión de usuarios | Dashboards operativos, costos, riesgos, activos, proyecciones ML, simulación/Copilot y exportación de reportes. |
| **`Engineer`** | Proyectos permitidos (RLS) | Sin gestión de usuarios | Resumen, Operaciones, Activos/Mantenimiento ISO 14224, Proyecciones y monitoreo del Gemelo Digital SCADA (solo lectura de controles técnicos). |

---

## Módulos Principales (11 Vistas en Frontend)

1. **Resumen Ejecutivo (`/dashboard`):** Control Tower EVM PMI, KPI cards 3D sin desborde, Curva S, Cash-Flow, severidad de riesgos y exportación PDF/Excel/CSV.
2. **Ficha 360° de Proyecto (`/projects/:projectId`):** Drill-down completo con EVM, costos mensuales, contratistas, riesgos y personal.
3. **Operaciones: Costos & Riesgos (`/operations`):** Comparativa planificado vs real por proveedor, varianza WBS divergente, matriz heatmap 5×5 (ISO 31000) y dispersión impacto/retraso.
4. **Activos, Mantenimiento & Personal (`/assets`):** Confiabilidad ISO 14224 (Disponibilidad, MTTR, MTBF, PM/CM, horómetros/combustible) y utilización/productividad laboral.
5. **Analítica Predictiva & ML (`/forecasting`):** AutoML Champion/Challenger, Holt-Winters, RUL de equipos, Risk Scoring EMV e historial de corridas (`run_history`).
6. **Simulación & AI Copilot (`/advanced`):** Monte Carlo (P10/P50/P80/P90), Tornado de sensibilidad (basado en ETC real), optimización lineal (`scipy.linprog`) y Copilot RAG sobre el Warehouse.
7. **Gemelo Digital SCADA (`/digital-twin`):** Mapa geográfico interactivo **Leaflet**, streaming **WebSocket en vivo**, simulador de estrés, telemetría multi-sensor y cola offline IndexedDB.
8. **Fuentes, ETL, Calidad & DLQ (`/sources-etl`):** Catálogo cifrado de fuentes, disparo ETL, programación Cron, auditoría de calidad y gestión de Dead-Letter Queue (DLQ).
9. **Administración de Usuarios (`/users`):** CRUD Multi-Admin aislado por organización, gestión de MFA TOTP y asignación RLS (`allowed_projects`).
10. **Consola SuperAdmin (`/superadmin`):** Exclusiva `SuperAdmin` — subida directa de archivos, verificación de frescura/fechas de datos, monitoreo de fallos/tiempos ETL, ML y SCADA, y mapa de jerarquía Multi-Admin.
11. **Autenticación (`/login`):** Login JWT + verificación MFA TOTP (RFC 6238).

---

## Estructura Real del Repositorio

```text
engineering_platform/
├── backend/                # FastAPI Core API (:8001) — 11 routers v1, servicios, modelos, seguridad RBAC/RLS/MFA
├── frontend/               # React 18 + TypeScript + Vite PWA (:5173) — 11 vistas, Leaflet, ThemeContext, IndexedDB
├── ml/                     # AutoML, Holt-Winters, IsolationForest, Monte Carlo, Optimización, TF-IDF RAG Copilot
├── etl/                    # Pipeline Medallion (7 etapas), extractores, transformadores y cargadores
├── ingestion/              # IngestionService y Repository Pattern (PostgreSQL)
├── connectors/             # Conectores SCADA, Primavera P6, ERP, CMMS, HR, Procura
├── source_apis/            # Simuladores FastAPI de los 6 sistemas fuente (:8000)
├── pipelines/              # Orquestadores batch y entrenamiento ML
├── warehouse/sql/          # DDL de esquemas, particiones, vistas curated y migraciones SQL
├── dbt/engineering_platform/ # Modelos staging/marts, snapshots SCD2, 21 tests y macro post_hook
├── analytics/              # Power BI (DAX/guía) y explorador Streamlit (:8501)
├── infra/                  # Nginx reverse proxy (REST + WebSocket) y scripts de infraestructura
├── observability/          # Prometheus scraping y métricas
├── tests/                  # Suite automatizada pytest (88 pruebas)
└── docs/                   # Documentación completa (01..30, Manual de Usuario y Runbook)
```

---

## Arranque Rápido (Desarrollo Local / WSL)

```bash
# 1. Backend FastAPI (:8001)
PYTHONPATH=. venv/bin/uvicorn backend.main:app --host 0.0.0.0 --port 8001

# 2. Frontend React + Vite (:5173)
cd frontend && npm run dev

# 3. Verificación de calidad y pruebas
PYTHONPATH=. venv/bin/pytest -q
cd frontend && npm run lint && npm run test && npm run build
```

**Cuentas de desarrollo inicializadas automáticamente** (cambiar en producción vía `.env`):
- **SuperAdmin:** `superadmin` / `SuperAdmin123!`
- **Admin (`Prometheus Corporate`):** `admin` / `Admin123!`

---

## Documentación

Toda la documentación técnica, funcional y operativa se encuentra en [`docs/`](docs/documentation_index.md):
- [Índice Maestro de Documentación](docs/documentation_index.md)
- [Arquitectura General del Sistema](ARQUITECTURA_SISTEMA.md)
- [Manual de Usuario (ES)](docs/MANUAL_USUARIO.md)
- [Runbook de Operaciones (ES)](docs/RUNBOOK_OPERACIONES.md)
- [Análisis de Diseño, Colorimetría e Iconografía](ANALISIS_DISENO_COLOR_ICONOGRAFIA.md)
- [Plan de Arquitectura Cloud & PWA Offline](PLAN_ARQUITECTURA_PWA.md)

---

## Author

**Luzelena Villanueva** — Analytics Engineering, Data Engineering, Machine Learning & Industrial BI.
