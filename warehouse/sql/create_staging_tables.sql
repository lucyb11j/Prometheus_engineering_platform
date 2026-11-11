-- ============================================================
-- STAGING SCHEMA - Capa de ingesta temporal (1 tabla por entidad)
-- ============================================================
-- Propósito: Copia exacta de datos desde APIs, sin validación
-- Tipos: Todo TEXT (exactamente como llega del origen)
-- Ciclo de vida: DELETE by source_system antes de cada carga
-- ============================================================

CREATE SCHEMA IF NOT EXISTS staging;

-- ---- SCADA ----
DROP TABLE IF EXISTS staging.scada_readings CASCADE;
CREATE TABLE staging.scada_readings (
    load_id              BIGSERIAL,
    equipment_id         TEXT,
    sensor_type          TEXT,
    reading_value        TEXT,
    unit                 TEXT,
    reading_timestamp    TEXT,
    quality_flag         TEXT,
    location             TEXT,
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'scada',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);
CREATE INDEX IF NOT EXISTS idx_stg_scada_readings_batch ON staging.scada_readings(batch_id);

DROP TABLE IF EXISTS staging.scada_equipment CASCADE;
CREATE TABLE staging.scada_equipment (
    load_id              BIGSERIAL,
    equipment_id         TEXT,
    equipment_name       TEXT,
    equipment_type       TEXT,
    location             TEXT,
    manufacturer         TEXT,
    install_date         TEXT,
    status               TEXT,
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'scada',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);
CREATE INDEX IF NOT EXISTS idx_stg_scada_equipment_batch ON staging.scada_equipment(batch_id);

DROP TABLE IF EXISTS staging.scada_alerts CASCADE;
CREATE TABLE staging.scada_alerts (
    load_id              BIGSERIAL,
    alert_id             TEXT,
    equipment_id         TEXT,
    sensor_type          TEXT,
    alert_type           TEXT,
    threshold            TEXT,
    current_value        TEXT,
    unit                 TEXT,
    timestamp            TEXT,
    severity             TEXT,
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'scada',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);
CREATE INDEX IF NOT EXISTS idx_stg_scada_alerts_batch ON staging.scada_alerts(batch_id);

-- ---- PRIMAVERA P6 ----
DROP TABLE IF EXISTS staging.primavera_projects CASCADE;
CREATE TABLE staging.primavera_projects (
    load_id              BIGSERIAL,
    project_id           TEXT,
    project_name         TEXT,
    project_type         TEXT,
    location_id          TEXT,
    start_date           TEXT,
    end_date             TEXT,
    baseline_budget      TEXT,
    status               TEXT,
    percent_complete     TEXT,
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'primavera',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);
CREATE INDEX IF NOT EXISTS idx_stg_primavera_projects_batch ON staging.primavera_projects(batch_id);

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
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'primavera',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);
CREATE INDEX IF NOT EXISTS idx_stg_primavera_activities_batch ON staging.primavera_activities(batch_id);

DROP TABLE IF EXISTS staging.primavera_locations CASCADE;
CREATE TABLE staging.primavera_locations (
    load_id              BIGSERIAL,
    location_id          TEXT,
    country              TEXT,
    region               TEXT,
    city                 TEXT,
    site_name            TEXT,
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'primavera',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);
CREATE INDEX IF NOT EXISTS idx_stg_primavera_locations_batch ON staging.primavera_locations(batch_id);

DROP TABLE IF EXISTS staging.primavera_risks CASCADE;
CREATE TABLE staging.primavera_risks (
    load_id              BIGSERIAL,
    risk_event_id        TEXT,
    risk_id              TEXT,
    risk_name            TEXT,
    risk_category        TEXT,
    risk_description     TEXT,
    project_id           TEXT,
    probability          TEXT,
    severity_score       TEXT,
    impact_cost          TEXT,
    impact_days          TEXT,
    risk_date            TEXT,
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'primavera',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);
CREATE INDEX IF NOT EXISTS idx_stg_primavera_risks_batch ON staging.primavera_risks(batch_id);

-- ---- ERP ----
DROP TABLE IF EXISTS staging.erp_transactions CASCADE;
CREATE TABLE staging.erp_transactions (
    load_id              BIGSERIAL,
    transaction_id       TEXT,
    transaction_type     TEXT,
    project_id           TEXT,
    vendor_id            TEXT,
    planned_amount       TEXT,
    amount               TEXT,
    currency             TEXT,
    transaction_date     TEXT,
    cost_center          TEXT,
    description          TEXT,
    status               TEXT,
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'erp',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);
CREATE INDEX IF NOT EXISTS idx_stg_erp_tx_batch ON staging.erp_transactions(batch_id);

DROP TABLE IF EXISTS staging.erp_purchase_orders CASCADE;
CREATE TABLE staging.erp_purchase_orders (
    load_id              BIGSERIAL,
    po_id                TEXT,
    vendor_id            TEXT,
    project_id           TEXT,
    order_date           TEXT,
    expected_delivery    TEXT,
    actual_delivery      TEXT,
    total_amount         TEXT,
    currency             TEXT,
    status               TEXT,
    items_count          TEXT,
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'erp',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);
CREATE INDEX IF NOT EXISTS idx_stg_erp_po_batch ON staging.erp_purchase_orders(batch_id);

-- ---- MAINTENANCE ----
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
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'maintenance',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);
CREATE INDEX IF NOT EXISTS idx_stg_maint_orders_batch ON staging.maintenance_orders(batch_id);

DROP TABLE IF EXISTS staging.maintenance_equipment CASCADE;
CREATE TABLE staging.maintenance_equipment (
    load_id              BIGSERIAL,
    equipment_id         TEXT,
    equipment_name       TEXT,
    equipment_type       TEXT,
    location             TEXT,
    status               TEXT,
    hours_operated       TEXT,
    last_maintenance     TEXT,
    next_scheduled       TEXT,
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'maintenance',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);
CREATE INDEX IF NOT EXISTS idx_stg_maint_eq_batch ON staging.maintenance_equipment(batch_id);

-- ---- HR ----
DROP TABLE IF EXISTS staging.hr_employees CASCADE;
CREATE TABLE staging.hr_employees (
    load_id              BIGSERIAL,
    employee_id          TEXT,
    full_name            TEXT,
    department           TEXT,
    position             TEXT,
    hire_date            TEXT,
    salary               TEXT,
    employment_type      TEXT,
    status               TEXT,
    location             TEXT,
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'hr',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);
CREATE INDEX IF NOT EXISTS idx_stg_hr_emp_batch ON staging.hr_employees(batch_id);

DROP TABLE IF EXISTS staging.hr_payroll CASCADE;
CREATE TABLE staging.hr_payroll (
    load_id              BIGSERIAL,
    payroll_id           TEXT,
    employee_id          TEXT,
    pay_period           TEXT,
    base_salary          TEXT,
    overtime_hours       TEXT,
    overtime_pay         TEXT,
    bonus                TEXT,
    deductions           TEXT,
    net_pay              TEXT,
    payment_date         TEXT,
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'hr',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);
CREATE INDEX IF NOT EXISTS idx_stg_hr_payroll_batch ON staging.hr_payroll(batch_id);

DROP TABLE IF EXISTS staging.hr_attendance CASCADE;
CREATE TABLE staging.hr_attendance (
    load_id              BIGSERIAL,
    attendance_id        TEXT,
    employee_id          TEXT,
    project_id           TEXT,
    attendance_date      TEXT,
    hours_worked         TEXT,
    overtime_hours       TEXT,
    productivity_score   TEXT,
    status               TEXT,
    check_in             TEXT,
    check_out            TEXT,
    location             TEXT,
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'hr',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);
CREATE INDEX IF NOT EXISTS idx_stg_hr_att_batch ON staging.hr_attendance(batch_id);

-- ---- PROCUREMENT ----
DROP TABLE IF EXISTS staging.procurement_vendors CASCADE;
CREATE TABLE staging.procurement_vendors (
    load_id              BIGSERIAL,
    vendor_id            TEXT,
    vendor_name          TEXT,
    category             TEXT,
    country              TEXT,
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'procurement',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);
CREATE INDEX IF NOT EXISTS idx_stg_proc_vendors_batch ON staging.procurement_vendors(batch_id);

DROP TABLE IF EXISTS staging.procurement_contracts CASCADE;
CREATE TABLE staging.procurement_contracts (
    load_id              BIGSERIAL,
    contract_id          TEXT,
    vendor_id            TEXT,
    project_id           TEXT,
    contract_type        TEXT,
    total_amount         TEXT,
    paid_amount          TEXT,
    start_date           TEXT,
    end_date             TEXT,
    status               TEXT,
    description          TEXT,
    payment_terms        TEXT,
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'procurement',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);
CREATE INDEX IF NOT EXISTS idx_stg_proc_contracts_batch ON staging.procurement_contracts(batch_id);

DROP TABLE IF EXISTS staging.procurement_tenders CASCADE;
CREATE TABLE staging.procurement_tenders (
    load_id              BIGSERIAL,
    tender_id            TEXT,
    project_id           TEXT,
    tender_name          TEXT,
    open_date            TEXT,
    close_date           TEXT,
    award_date           TEXT,
    status               TEXT,
    estimated_value      TEXT,
    bidders_count        TEXT,
    awarded_vendor       TEXT,
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'procurement',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);
CREATE INDEX IF NOT EXISTS idx_stg_proc_tenders_batch ON staging.procurement_tenders(batch_id);

DROP TABLE IF EXISTS staging.procurement_deliveries CASCADE;
CREATE TABLE staging.procurement_deliveries (
    load_id              BIGSERIAL,
    delivery_id          TEXT,
    contract_id          TEXT,
    vendor_id            TEXT,
    project_id           TEXT,
    material             TEXT,
    quantity             TEXT,
    unit                 TEXT,
    order_date           TEXT,
    expected_date        TEXT,
    actual_date          TEXT,
    status               TEXT,
    inspection_status    TEXT,
    batch_id             UUID NOT NULL DEFAULT gen_random_uuid(),
    source_system        TEXT NOT NULL DEFAULT 'procurement',
    source_endpoint      TEXT,
    ingestion_timestamp  TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT,
    etl_execution_id     UUID,
    file_name            TEXT,
    file_row_number      INTEGER
);
CREATE INDEX IF NOT EXISTS idx_stg_proc_deliveries_batch ON staging.procurement_deliveries(batch_id);

COMMENT ON SCHEMA staging IS 'Capa de staging: copia temporal por entidad desde APIs. Sin validación, tipos TEXT, se limpia antes de cada carga.';
