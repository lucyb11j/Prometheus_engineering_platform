# Runbook de Operaciones e Incidentes — Prometheus Analytics Platform (PAP)

> **Entregable PMBOK:** D-08 (Manual de Operaciones y Respuesta a Incidentes)  
> **Versión:** 1.2 · **Fecha:** 2026-12-01  
> **Objetivos SLA:** Disponibilidad >= 99.5% · RPO <= 1 hora · RTO <= 4 horas · Latencia P95 < 1.8 s

---

## 1. Topología de Servicios y Puertos

| Servicio | Puerto | Comando / Contenedor | Endpoint Health / Observabilidad |
| :--- | :---: | :--- | :--- |
| PostgreSQL 16 (DWH) | `5432` | `platform_postgres` | `pg_isready -U $DB_USER -d $DB_NAME` |
| Source APIs (Simuladores) | `8000` | `platform_source_apis` | `GET http://localhost:8000/health` |
| Core Backend FastAPI | `8001` | `platform_backend` | `GET /health` · `GET /metrics` (Prometheus) |
| Frontend React 18 / Nginx | `5173` | `platform_frontend` | `GET http://localhost:5173/` |
| Prometheus Metrics | `9090` | `platform_prometheus` | `GET http://localhost:9090/-/healthy` |
| dbt Docs (opcional) | `8080` | `dbt docs serve` | `http://localhost:8080` |
| Streamlit Demo (opcional) | `8501` | `streamlit run analytics/dashboard.py` | `http://localhost:8501` |

---

## 2. Configuración Obligatoria de Variables de Entorno (`.env`)

Antes de desplegar en `ENVIRONMENT=production`, copie `.env.example` a `.env` y configure valores únicos (el backend **rechazará arrancar** si detecta credenciales por defecto):

- `ENVIRONMENT=production`
- `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`
- `JWT_SECRET_KEY` (mínimo 32 caracteres aleatorios)
- `CREDENTIAL_ENCRYPTION_KEY` (mínimo 32 caracteres aleatorios, distinto a `JWT_SECRET_KEY`)
- `DEFAULT_ADMIN_PASSWORD` (contraseña fuerte inicial; cambiar tras el primer login y activar MFA TOTP)
- `COOKIE_SECURE=true` (obligatorio sobre HTTPS)
- `CORS_ORIGINS` (orígenes productivos exactos separados por coma)
- `ALERT_WEBHOOK_URL` (opcional: URL de Slack/Teams/Webhook para alertas push FR-060)

---

## 3. Procedimientos Operativos Estándar (SOP)

### 3.1 Arranque y Parada con Docker Compose
```bash
# Validar variables en .env y levantar pila completa
docker compose up -d --build
docker compose ps
docker compose logs -f backend
```

### 3.2 Arranque en Entorno Local / WSL
```bash
./run_demo.sh
```

### 3.3 Ejecución Manual del Pipeline ETL y Transformaciones dbt
```bash
# Pipeline Medallion completo (7 etapas: staging -> raw -> trusted -> curated -> dbt)
venv/bin/python etl/main.py --mode api

# Reconstruir marts dbt y ejecutar las 21 compuertas de calidad
cd dbt/engineering_platform
../../venv/bin/dbt run
../../venv/bin/dbt test
```

### 3.4 Aplicación de Vistas Curated SQL
```bash
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -f warehouse/sql/table.sql
```

### 3.5 Reentrenamiento de Modelos ML y Evaluación de Alertas
- **Vía API (Admin/Engineer):**
  - `POST /api/v1/forecasts/ml/train` → reentrena `cost_overrun_rf`, `schedule_delay_rf` y `scada_anomaly_iforest` con K-Fold CV y actualiza `ml/artifacts/registry.json`.
  - `POST /api/v1/alerts/evaluate` → evalúa proyectos críticos EVM y alertas SCADA y despacha webhooks.

---

## 4. Respaldo, Recuperación (RPO/RTO) y Rotación de Secretos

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
| Backend no arranca con `Refusing to start in production` | Secretos por defecto en `.env` | Generar claves seguras en `JWT_SECRET_KEY`, `CREDENTIAL_ENCRYPTION_KEY`, `DB_PASSWORD` y `DEFAULT_ADMIN_PASSWORD`. |
| Job ETL aparece en `INTERRUPTED` | Reinicio del contenedor backend durante ejecución | Relanzar ETL vía `POST /api/v1/etl/run` y revisar log en `etl/logs/job_<id>.log`. |
| Usuarios reciben `403 Row-Level Security` | Proyecto no incluido en `allowed_projects` del usuario | Actualizar `allowed_projects` desde `PUT /api/v1/users/{id}` (rol Admin). |
| Latencia alta en dashboards (`> 1.8s` P95) | Estadísticas PostgreSQL desactualizadas o marts sin refrescar | Ejecutar `VACUUM ANALYZE;` en esquema `curated` y `dbt run`. |
| Alertas Webhook con estado `FAILED` | Endpoint externo inaccesible o timeout (`>5s`) | Verificar conectividad saliente y `ALERT_WEBHOOK_URL`; las alertas permanecen auditadas en `app.alert_notifications`. |
