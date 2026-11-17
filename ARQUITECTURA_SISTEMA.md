# Arquitectura General del Sistema — Prometheus Engineering Platform

> **Versión:** 2.0 (Release 1 a Release 7)  
> **Fecha:** Noviembre 2026  
> **Ámbito:** Visión técnica integral de capas, componentes, seguridad y flujos de datos

---

## 1. Visión General de la Solución

**Prometheus Engineering Platform** es una plataforma analítica empresarial diseñada para la gestión, control predictivo y gemelo digital de megaproyectos de ingeniería, construcción, minería y energía.

La arquitectura combina un **Data Warehouse moderno con arquitectura Medallion** (Raw $\to$ Curated $\to$ Analytical Marts), transformaciones orquestadas mediante **dbt**, un backend de alto rendimiento en **FastAPI**, modelos de Machine Learning (Random Forest, Isolation Forest, Holt-Winters) y una interfaz web corporativa con diseño **Bento Grid** y tarjetas analíticas interactivas.

---

## 2. Diagrama de Capas del Sistema

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        CAPA DE PRESENTACIÓN & EXPERIENCIA (UI/UX)                     │
│  - React 18 + TypeScript + Vite (Puerto 5173)                                         │
│  - Bento Grid Layout + 3D Flip KPI Cards + Modales Drill-Down                         │
│  - Control Tower Ejecutivo, Curva S, Matriz de Riesgos y Gemelo Digital               │
│  - Dashboard Exploratorio Streamlit (Puerto 8501) | Documentación dbt (Puerto 8080)   │
└───────────────────────────────────────────┬────────────────────────────────────────────┘
                                            │ Peticiones HTTPS / REST API / JWT Bearer
                                            ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                         CAPA DE SERVICIOS CORE & APIS (FastAPI)                        │
│  - Puerto 8001 | Uvicorn ASGI Server                                                  │
│  - Módulos de API v1:                                                                  │
│    ├── /auth         (Login, emisión de JWT, RBAC por roles)                           │
│    ├── /analytics    (EVM, Curva S, Top Proyectos, Tendencias, Desglose)               │
│    ├── /predictive   (Cost Forecasting, Schedule Delay, Fallas Equipos, EMV Scoring)   │
│    ├── /digital-twin (Telemetría multi-sensor, simulador de estrés, alertas SCADA)     │
│    ├── /etl          (Sync state, orquestación de cargas, data quality audit)          │
│    └── /reports      (Generación y exportación de reportes PDF y Excel)                │
└───────────────────┬────────────────────────────────────────┬───────────────────────────┘
                    │                                        │
                    ▼                                        ▼
┌────────────────────────────────────────┐  ┌────────────────────────────────────────────┐
│      CAPA DE MACHINE LEARNING (MLOps)  │  │      SIMULADORES Y FUENTES EXTERNAS        │
│  - Modelos entrenados (RandomForest)   │  │               (Puerto 8000)                │
│  - Inferencia en vivo y backtesting    │  │  - Primavera P6 (Cronograma y Curva S)     │
│  - Detección de anomalías SCADA        │  │  - ERP Financiero (Costos y Facturación)   │
│  - Simulador de estrés del Gemelo      │  │  - CMMS Mantenimiento & SCADA IoT Readings │
└───────────────────┬────────────────────┘  └─────────────────────┬──────────────────────┘
                    │                                             │
                    └──────────────────────┬──────────────────────┘
                                           │
                                           ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                     CAPA DE DATOS: DATA WAREHOUSE POSTGRESQL 16                        │
│                               (analytics_db:5432)                                      │
│                                                                                        │
│  ┌──────────────────────┐  ┌─────────────────────────┐  ┌───────────────────────────┐  │
│  │   ESQUEMA RAW        │  │    ESQUEMA CURATED       │  │    ESQUEMA APP & AUDIT    │  │
│  │  (Bronze Layer)      │  │   (Silver/Gold Layer)    │  │                           │  │
│  │ - scada_readings     │  │ - dim_project, dim_date  │  │ - app.users (RBAC)        │  │
│  │ - primavera_tasks    │──┼─> fact_cost (Particionado)│  │ - app.data_sources        │  │
│  │ - erp_transactions   │  │ - fact_schedule (Curva S)│  │ - audit.sync_state        │  │
│  │ - maintenance_orders │  │ - fact_scada_readings    │  │ - audit.data_quality_log  │  │
│  │ - hr_timesheets      │  │ - fact_risk & v_risk_dash│  │                           │  │
│  └──────────────────────┘  └─────────────────────────┘  └───────────────────────────┘  │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Flujos de Datos Principales

### Flujo 1: Ingesta ETL y Calidad de Datos (Data Quality)
1. **Extracción:** La capa de conectores (`connectors/`) consulta las fuentes industriales (SCADA, P6, ERP, CMMS, HR) vía HTTP/JSON o CSV.
2. **Carga en Staging:** Los registros crudos se almacenan en el esquema `raw.*` con marcas de lote `batch_id` y timestamps de ingesta.
3. **Transformación dbt:** Los modelos dbt limpian datos, aplican tipos canónicos, resuelven claves sustitutas y generan las dimensiones y hechos en `curated.*`.
4. **Validación:** Reglas automáticas de integridad referencial, unicidad y rangos válidos actualizan `audit.data_quality_log`.

### Flujo 2: Cálculo EVM y Análisis de Rendimiento
1. Las consultas del backend calculan:
   - **Valor Ganado ($EV$):** $\text{Presupuesto Base} \times (\text{Avance Real} / 100)$.
   - **Costo Real ($AC$):** Gasto devengado acumulado en `curated.fact_cost`.
   - **Variación de Costo ($CV$):** $EV - AC$.
   - **Índices de Rendimiento:** $SPI = EV / PV$, $CPI = EV / AC$.
2. Los datos son expuestos a la vista de Control Tower (`/analytics/executive-summary`) para alimentar las tarjetas KPI volteables y la Curva S mensual.

### Flujo 3: Telemetría SCADA y Gemelo Digital en Tiempo Real
1. Sensores industriales emiten lecturas continuas (temperatura, vibración, presión de aceite, contrapresión de descarga).
2. El endpoint `/api/v1/digital-twin/telemetry` recibe la lectura, la pivota en series temporales multi-sensor y evalúa si supera el umbral de anomalía estadística:
   $$\text{Anomalía si: } |X_i - \mu| > 2.5 \times \sigma$$
3. Si se detecta anomalía, se genera un evento en `raw.scada_alerts` y se notifica al panel del Gemelo Digital.

---

## 4. Matriz de Control de Acceso Basado en Roles (RBAC)

El acceso a la plataforma está protegido mediante tokens criptográficos JWT y validación estricta de permisos por rol:

| Rol de Usuario | Dashboard Ejecutivo | Costos y Riesgos | Equipos & Workforce | Gemelo Digital | Orquestación ETL | Exportación Informes |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Admin** | Lectura / Detalle | Lectura / Detalle | Lectura / Detalle | Control Total | Ejecución & CRUD | Excel y PDF |
| **Executive** | Lectura / Detalle | Lectura Consolidada| Lectura Consolidada| Lectura / KPIs | Sin Acceso | Excel y PDF |
| **Director** | Lectura / Detalle | Lectura / Detalle | Lectura / Detalle | Lectura / KPIs | Sin Acceso | Excel y PDF |
| **Analyst** | Lectura / Detalle | Lectura / Detalle | Lectura / Detalle | Lectura / KPIs | Sin Acceso | Excel |
| **Engineer** | Lectura Básica | Solo Consulta | Control Técnico | Ingesta IoT | Solo Lectura | Excel |

---

## 5. Estrategia de Escalabilidad y Resiliencia

1. **Particionado de Tablas de Hechos:** Las tablas masivas (`curated.fact_cost`, `curated.fact_schedule`, `curated.fact_scada_readings`) están particionadas físicamente por rangos anuales (`_2024`, `_2025`, `_2026`, `_default`), garantizando consultas sub-segundo incluso con millones de lecturas.
2. **Pool de Conexiones Optimizado:** SQLAlchemy maneja un pool dinámico con reciclado de conexiones para evitar bloqueos por inactividad.
3. **Caché en Cliente:** El frontend Vite utiliza memorización (`useMemo`, lazy loading de rutas) para minimizar renderizados innecesarios y optimizar el rendimiento en laptops y tablets de supervisión.
