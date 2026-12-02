# Runbook de Operaciones e Incidentes — Prometheus Analytics Platform (PAP)

> **Entregable PMBOK:** D-08 (Manual de Operaciones y Respuesta a Incidentes)  
> **Versión:** 2.0 · **Fecha:** 2026-12-01  
> **Objetivos SLA:** Disponibilidad >= 99.5% · RPO <= 1 hora · RTO <= 4 horas · Latencia P95 < 1.8 s

---

## 1. Topología de Servicios y Puertos

| Servicio | Puerto | Comando / Contenedor | Endpoint Health / Observabilidad |
| :--- | :---: | :--- | :--- |
| PostgreSQL 16 (DWH) | `5432` | `platform_postgres` | `pg_isready -U $DB_USER -d $DB_NAME` |
| Source APIs (Simuladores) | `8000` | `platform_source_apis` | `GET http://localhost:8000/health` |
| Core Backend FastAPI | `8001` | `platform_backend` | `GET /health` · `GET /metrics` · `GET /api/v1/superadmin/overview` · `WS /api/v1/digital-twin/ws/telemetry` |
| Frontend React 18 / Nginx | `5173` | `platform_frontend` | `GET http://localhost:5173/` (proxy REST + WebSocket hacia `:8001`) |
| Prometheus Metrics | `9090` | `platform_prometheus` | `GET http://localhost:9090/-/healthy` |
| dbt Docs (opcional) | `8080` | `dbt docs serve` | `http://localhost:8080` |
| Streamlit Demo (opcional) | `8501` | `streamlit run analytics/dashboard.py` | `http://localhost:8501` |

---

## 2. Configuración Obligatoria de Variables de Entorno (`.env`)

Antes de desplegar en `ENVIRONMENT=production`, copie [`.env.example`](../.env.example) a `.env` y configure valores únicos. El backend **rechazará arrancar** (`validate_production_security()`) si detecta credenciales por defecto:

- `ENVIRONMENT=production`
- `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`
- `JWT_SECRET_KEY` (mínimo 24–32 caracteres aleatorios)
- `CREDENTIAL_ENCRYPTION_KEY` (mínimo 24–32 caracteres aleatorios, distinto a `JWT_SECRET_KEY`)
- `DEFAULT_SUPERADMIN_USERNAME`, `DEFAULT_SUPERADMIN_EMAIL`, `DEFAULT_SUPERADMIN_PASSWORD` (cambiar tras el primer login y activar MFA TOTP)
- `DEFAULT_ADMIN_USERNAME`, `DEFAULT_ADMIN_EMAIL`, `DEFAULT_ADMIN_PASSWORD` (cambiar tras el primer login y activar MFA TOTP)
- `COOKIE_SECURE=true` (obligatorio sobre HTTPS)
- `CORS_ORIGINS` (orígenes productivos exactos separados por coma)
- `ALERT_WEBHOOK_URL` (opcional: URL de Slack/Teams/Webhook para alertas push FR-060)

---

## 3. Procedimientos Operativos Estándar (SOP)

### 3.1 Arranque y Parada con Docker Compose
```bash
docker compose up -d --build
docker compose ps
docker compose logs -f backend
```

### 3.2 Arranque en Entorno Local / WSL
```bash
# Backend (:8001)
PYTHONPATH=. venv/bin/uvicorn backend.main:app --host 0.0.0.0 --port 8001

# Frontend (:5173)
cd frontend && npm run dev
```

### 3.3 Ejecución Manual del Pipeline ETL, Migraciones SQL y dbt
```bash
# Pipeline Medallion completo (7 etapas: staging -> raw -> trusted -> curated -> dbt)
venv/bin/python etl/main.py --mode api

# Migración de coordenadas GPS en dim_location (idempotente)
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f warehouse/sql/migrations/001_dim_location_geo.sql

# Reconstruir marts dbt (el macro post_hook refresca automáticamente curated.v_project_dashboard y v_executive_summary)
cd dbt/engineering_platform
../../venv/bin/dbt run
../../venv/bin/dbt test
```

### 3.4 Operación Exclusiva desde Consola SuperAdmin (`/superadmin`)
- **Telemetría consolidada:** `GET /api/v1/superadmin/overview` (fechas de carga/modificación, fallos ETL/auth/DLQ, tiempos `avg_etl_duration_sec`, `ml_check_ms`, `dt_compute_ms` y jerarquía Multi-Admin).
- **Subida directa de archivos:** `POST /api/v1/superadmin/upload-ingest` (almacena en `data/uploads/` y registra automáticamente en `app.data_sources`).
- **Reentrenamiento cronometrado ML:** `POST /api/v1/superadmin/ml/retrain` (AutoML Champion/Challenger + IsolationForest + `ml/artifacts/registry.json` con `run_history`).
- **Gestión DLQ y Cron:** `GET /api/v1/etl/dlq`, `POST /api/v1/etl/dlq/{dlq_id}/retry`, `POST /api/v1/etl/dlq/sync-quarantine`, `POST /api/v1/etl/schedules`.
- **Evaluación de alertas push:** `POST /api/v1/alerts/evaluate`.

---

## 4. Respaldo, Recuperación (RPO/RTO) y Mantenimiento

### 4.1 Respaldo Diario de PostgreSQL (RPO <= 1h con WAL/cron)
```bash
pg_dump -h $DB_HOST -U $DB_USER -Fc $DB_NAME > backup_pap_$(date +%Y%m%d_%H%M).dump
```

### 4.2 Restauración ante Desastre (RTO <= 4h)
```bash
pg_restore -h $DB_HOST -U $DB_USER -d $DB_NAME --clean --if-exists backup_pap_YYYYMMDD_HHMM.dump
```

### 4.3 Limpieza de Tokens Revocados Expirados
```sql
DELETE FROM app.revoked_tokens WHERE expires_at < NOW();
```

---

## 5. Diagnóstico y Resolución de Incidentes Frecuentes

| Síntoma | Causa Probable | Acción Correctiva |
| :--- | :--- | :--- |
| Backend no arranca con `Refusing to start in production` | Secretos por defecto en `.env` | Configurar valores seguros en `JWT_SECRET_KEY`, `CREDENTIAL_ENCRYPTION_KEY`, `DB_PASSWORD`, `DEFAULT_SUPERADMIN_PASSWORD` y `DEFAULT_ADMIN_PASSWORD`. |
| Usuario `Admin` recibe `403 Forbidden` en `/superadmin` o al crear otro `Admin` | Comportamiento esperado de aislamiento Multi-Admin | Solo `SuperAdmin` puede acceder a `/superadmin`, crear cuentas `Admin`/`SuperAdmin` o administrar usuarios de otras organizaciones. |
| Job ETL aparece en `INTERRUPTED` | Reinicio del contenedor backend durante ejecución | `reconcile_orphan_jobs` marca automáticamente procesos huérfanos. Relanzar ETL vía `POST /api/v1/etl/run` y revisar `etl/logs/job_<id>.log`. |
| Registros fallidos acumulados en DLQ (`app.etl_dlq_entries`) | Errores transitorios de red o esquema en fuentes | Inspeccionar en `/sources-etl` o `/superadmin` y ejecutar reintento vía `POST /api/v1/etl/dlq/{id}/retry`. |
| Usuarios reciben `403 Row-Level Security` | Proyecto no incluido en `allowed_projects` del usuario | Actualizar `allowed_projects` vía `PATCH /api/v1/users/{id}` desde el `Admin` de su organización o `SuperAdmin`. |
| WebSocket SCADA no conecta en Nginx / Vite | Falta cabecera `Upgrade` / `Connection` o token expirado | Verificar proxy `location /api/v1/digital-twin/ws/` en `infra/nginx.conf` / `frontend/vite.config.ts` y renovar Access Token. |
| Latencia alta en dashboards (`> 1.8s` P95) | Estadísticas PostgreSQL desactualizadas | Ejecutar `VACUUM ANALYZE;` en esquema `curated` y `dbt run`. |
| Alertas Webhook con estado `FAILED` | Endpoint externo inaccesible o timeout (`>5s`) | Verificar `ALERT_WEBHOOK_URL`; todas las alertas permanecen auditadas en `app.alert_notifications`. |
