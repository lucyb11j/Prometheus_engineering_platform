-- ============================================================
-- AUDIT SCHEMA - Trazabilidad y control de calidad
-- ============================================================
-- Propósito: Registrar todas las ejecuciones del pipeline,
--            métricas de ingesta, errores y control de calidad.
-- ============================================================

CREATE SCHEMA IF NOT EXISTS audit;

-- ============================================================
-- Log de ejecuciones del pipeline ETL
-- ============================================================
DROP TABLE IF EXISTS audit.etl_execution_log CASCADE;
CREATE TABLE audit.etl_execution_log (
    execution_id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    pipeline_name        TEXT NOT NULL,
    stage_name           TEXT NOT NULL,
    source_system        TEXT,
    status               TEXT NOT NULL DEFAULT 'RUNNING',
    started_at           TIMESTAMP NOT NULL DEFAULT NOW(),
    completed_at         TIMESTAMP,
    duration_seconds     NUMERIC(10,2),
    records_processed    INTEGER DEFAULT 0,
    records_inserted     INTEGER DEFAULT 0,
    records_updated      INTEGER DEFAULT 0,
    records_deleted      INTEGER DEFAULT 0,
    records_rejected     INTEGER DEFAULT 0,
    error_message        TEXT,
    error_traceback      TEXT,
    config_snapshot      JSONB,
    metadata             JSONB
);

CREATE INDEX IF NOT EXISTS idx_etl_log_pipeline ON audit.etl_execution_log(pipeline_name);
CREATE INDEX IF NOT EXISTS idx_etl_log_stage ON audit.etl_execution_log(stage_name);
CREATE INDEX IF NOT EXISTS idx_etl_log_status ON audit.etl_execution_log(status);
CREATE INDEX IF NOT EXISTS idx_etl_log_started ON audit.etl_execution_log(started_at);

-- ============================================================
-- Log de ejecuciones de APIs/Conectores
-- ============================================================
DROP TABLE IF EXISTS audit.api_execution_log CASCADE;
CREATE TABLE audit.api_execution_log (
    log_id               BIGSERIAL PRIMARY KEY,
    execution_id         UUID NOT NULL,
    source_system        TEXT NOT NULL,
    endpoint             TEXT NOT NULL,
    http_method          TEXT DEFAULT 'GET',
    request_url          TEXT,
    request_params       JSONB,
    response_status      INTEGER,
    response_time_ms     INTEGER,
    records_fetched      INTEGER DEFAULT 0,
    records_inserted     INTEGER DEFAULT 0,
    status               TEXT DEFAULT 'SUCCESS',
    error_message        TEXT,
    batch_id             UUID,
    started_at           TIMESTAMP NOT NULL DEFAULT NOW(),
    completed_at         TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_api_log_exec ON audit.api_execution_log(execution_id);
CREATE INDEX IF NOT EXISTS idx_api_log_source ON audit.api_execution_log(source_system);
CREATE INDEX IF NOT EXISTS idx_api_log_status ON audit.api_execution_log(status);

-- ============================================================
-- Log de calidad de datos
-- ============================================================
DROP TABLE IF EXISTS audit.data_quality_log CASCADE;
CREATE TABLE audit.data_quality_log (
    check_id             BIGSERIAL PRIMARY KEY,
    execution_id         UUID,
    source_system        TEXT NOT NULL,
    table_name           TEXT NOT NULL,
    check_name           TEXT NOT NULL,
    check_type           TEXT NOT NULL,
    column_name          TEXT,
    total_records        INTEGER DEFAULT 0,
    passed_records       INTEGER DEFAULT 0,
    failed_records       INTEGER DEFAULT 0,
    pass_rate            NUMERIC(5,4),
    threshold            NUMERIC(5,4),
    status               TEXT DEFAULT 'PASS',
    details              JSONB,
    checked_at           TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_dq_exec ON audit.data_quality_log(execution_id);
CREATE INDEX IF NOT EXISTS idx_dq_table ON audit.data_quality_log(table_name);
CREATE INDEX IF NOT EXISTS idx_dq_status ON audit.data_quality_log(status);

-- ============================================================
-- Registros rechazados
-- ============================================================
DROP TABLE IF EXISTS audit.rejected_records CASCADE;
CREATE TABLE audit.rejected_records (
    rejection_id         BIGSERIAL PRIMARY KEY,
    execution_id         UUID,
    source_table         TEXT NOT NULL,
    record_id            TEXT,
    rejection_reason     TEXT NOT NULL,
    record_data          JSONB,
    rejected_at          TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_rej_exec ON audit.rejected_records(execution_id);
CREATE INDEX IF NOT EXISTS idx_rej_table ON audit.rejected_records(source_table);

-- ============================================================
-- Métricas del pipeline (time series)
-- ============================================================
DROP TABLE IF EXISTS audit.pipeline_metrics CASCADE;
CREATE TABLE audit.pipeline_metrics (
    metric_id            BIGSERIAL PRIMARY KEY,
    execution_id         UUID,
    metric_name          TEXT NOT NULL,
    metric_value         NUMERIC(18,4),
    metric_unit          TEXT,
    tags                 JSONB,
    recorded_at          TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_metrics_exec ON audit.pipeline_metrics(execution_id);
CREATE INDEX IF NOT EXISTS idx_metrics_name ON audit.pipeline_metrics(metric_name);
CREATE INDEX IF NOT EXISTS idx_metrics_time ON audit.pipeline_metrics(recorded_at);

-- ============================================================
-- Sync state (última sincronización por fuente)
-- ============================================================
DROP TABLE IF EXISTS audit.sync_state CASCADE;
CREATE TABLE audit.sync_state (
    source_system        TEXT PRIMARY KEY,
    last_sync_timestamp  TIMESTAMP,
    last_sync_status     TEXT,
    last_batch_id        UUID,
    records_synced       INTEGER DEFAULT 0,
    updated_at           TIMESTAMP DEFAULT NOW()
);

COMMENT ON SCHEMA audit IS 'Esquema de auditoría: logs de ejecución, calidad de datos, métricas y trazabilidad del pipeline.';
