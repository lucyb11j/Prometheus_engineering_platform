-- ============================================================
-- STAGING SCHEMA - Capa de ingesta temporal
-- ============================================================
-- Propósito: Copia exacta de datos desde APIs, sin validación
-- Tipos: Todo TEXT (exactamente como llega del origen)
-- Ciclo de vida: TRUNCATE antes de cada carga diaria
-- No tiene: llaves primarias, foreign keys, validaciones
-- ============================================================

CREATE SCHEMA IF NOT EXISTS staging;

-- ============================================================
-- SCADA - Lecturas de sensores industriales
-- ============================================================
DROP TABLE IF EXISTS staging.scada_readings CASCADE;
CREATE TABLE staging.scada_readings (
    load_id              BIGSERIAL,
    -- Datos del registro (exactamente como viene de la API)
    equipment_id         TEXT,
    sensor_type          TEXT,
    reading_value        TEXT,
    unit                 TEXT,
    reading_timestamp    TEXT,
    quality_flag         TEXT,
    location             TEXT,
    -- Metadata de auditoría
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'scada',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);

CREATE INDEX IF NOT EXISTS idx_scada_batch ON staging.scada_readings(batch_id);
CREATE INDEX IF NOT EXISTS idx_scada_equipment ON staging.scada_readings(equipment_id);
CREATE INDEX IF NOT EXISTS idx_scada_timestamp ON staging.scada_readings(reading_timestamp);

-- ============================================================
-- PRIMAVERA P6 - Actividades de proyectos
-- ============================================================
DROP TABLE IF EXISTS staging.primavera_activities CASCADE;
CREATE TABLE staging.primavera_activities (
    load_id              BIGSERIAL,
    project_id           TEXT,
    activity_id          TEXT,
    activity_name        TEXT,
    wbs_code             TEXT,
    duration_days        TEXT,
    planned_start        TEXT,
    planned_finish       TEXT,
    actual_start         TEXT,
    actual_finish        TEXT,
    pct_complete         TEXT,
    predecessor_ids      TEXT,
    is_milestone         TEXT,
    -- Metadata de auditoría
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'primavera_p6',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);

CREATE INDEX IF NOT EXISTS idx_primavera_batch ON staging.primavera_activities(batch_id);
CREATE INDEX IF NOT EXISTS idx_primavera_project ON staging.primavera_activities(project_id);
CREATE INDEX IF NOT EXISTS idx_primavera_activity ON staging.primavera_activities(activity_id);

-- ============================================================
-- ERP - Transacciones financieras
-- ============================================================
DROP TABLE IF EXISTS staging.erp_transactions CASCADE;
CREATE TABLE staging.erp_transactions (
    load_id              BIGSERIAL,
    transaction_id       TEXT,
    transaction_type     TEXT,
    project_id           TEXT,
    vendor_id            TEXT,
    amount               TEXT,
    currency             TEXT,
    transaction_date     TEXT,
    cost_center          TEXT,
    description          TEXT,
    -- Metadata de auditoría
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'erp',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);

CREATE INDEX IF NOT EXISTS idx_erp_batch ON staging.erp_transactions(batch_id);
CREATE INDEX IF NOT EXISTS idx_erp_project ON staging.erp_transactions(project_id);
CREATE INDEX IF NOT EXISTS idx_erp_type ON staging.erp_transactions(transaction_type);
CREATE INDEX IF NOT EXISTS idx_erp_date ON staging.erp_transactions(transaction_date);

-- ============================================================
-- MAINTENANCE - Órdenes de trabajo
-- ============================================================
DROP TABLE IF EXISTS staging.maintenance_orders CASCADE;
CREATE TABLE staging.maintenance_orders (
    load_id              BIGSERIAL,
    equipment_id         TEXT,
    work_order_id        TEXT,
    order_type           TEXT,
    priority             TEXT,
    status               TEXT,
    created_date         TEXT,
    completed_date       TEXT,
    downtime_hours       TEXT,
    cost                 TEXT,
    description          TEXT,
    -- Metadata de auditoría
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'maintenance',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);

CREATE INDEX IF NOT EXISTS idx_maint_batch ON staging.maintenance_orders(batch_id);
CREATE INDEX IF NOT EXISTS idx_maint_equipment ON staging.maintenance_orders(equipment_id);
CREATE INDEX IF NOT EXISTS idx_maint_wo ON staging.maintenance_orders(work_order_id);

-- ============================================================
-- HR - Registros de recursos humanos
-- ============================================================
DROP TABLE IF EXISTS staging.hr_records CASCADE;
CREATE TABLE staging.hr_records (
    load_id              BIGSERIAL,
    employee_id          TEXT,
    full_name            TEXT,
    department           TEXT,
    position             TEXT,
    hire_date            TEXT,
    salary               TEXT,
    hours_worked         TEXT,
    overtime_hours       TEXT,
    attendance_date      TEXT,
    -- Metadata de auditoría
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'hr',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);

CREATE INDEX IF NOT EXISTS idx_hr_batch ON staging.hr_records(batch_id);
CREATE INDEX IF NOT EXISTS idx_hr_employee ON staging.hr_records(employee_id);
CREATE INDEX IF NOT EXISTS idx_hr_department ON staging.hr_records(department);

-- ============================================================
-- PROCUREMENT - Contratos y adquisiciones
-- ============================================================
DROP TABLE IF EXISTS staging.procurement_contracts CASCADE;
CREATE TABLE staging.procurement_contracts (
    load_id              BIGSERIAL,
    contract_id          TEXT,
    vendor_id            TEXT,
    project_id           TEXT,
    contract_type        TEXT,
    total_amount         TEXT,
    start_date           TEXT,
    end_date             TEXT,
    status               TEXT,
    delivery_date        TEXT,
    -- Metadata de auditoría
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'procurement',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);

CREATE INDEX IF NOT EXISTS idx_proc_batch ON staging.procurement_contracts(batch_id);
CREATE INDEX IF NOT EXISTS idx_proc_contract ON staging.procurement_contracts(contract_id);
CREATE INDEX IF NOT EXISTS idx_proc_project ON staging.procurement_contracts(project_id);
CREATE INDEX IF NOT EXISTS idx_proc_vendor ON staging.procurement_contracts(vendor_id);

COMMENT ON SCHEMA staging IS 'Capa de staging: copia temporal de datos desde APIs. Sin validación, tipos TEXT, se vacía antes de cada carga.';
