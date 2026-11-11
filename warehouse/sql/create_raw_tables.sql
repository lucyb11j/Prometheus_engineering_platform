-- ============================================================
-- RAW SCHEMA - Datos tipados + metadata de carga (histórico)
-- ============================================================

CREATE SCHEMA IF NOT EXISTS raw;

DROP TABLE IF EXISTS raw.scada_readings CASCADE;
CREATE TABLE raw.scada_readings (
    raw_id               BIGSERIAL PRIMARY KEY,
    equipment_id         TEXT,
    sensor_type          TEXT,
    reading_value        NUMERIC(18, 4),
    unit                 TEXT,
    reading_timestamp    TIMESTAMP,
    quality_flag         BOOLEAN,
    location             TEXT,
    batch_id             UUID NOT NULL,
    source_system        TEXT,
    source_endpoint      TEXT,
    load_date            TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT
);
CREATE INDEX IF NOT EXISTS idx_raw_scada_readings_batch ON raw.scada_readings(batch_id);

DROP TABLE IF EXISTS raw.scada_equipment CASCADE;
CREATE TABLE raw.scada_equipment (
    raw_id               BIGSERIAL PRIMARY KEY,
    equipment_id         TEXT,
    equipment_name       TEXT,
    equipment_type       TEXT,
    location             TEXT,
    manufacturer         TEXT,
    install_date         DATE,
    status               TEXT,
    batch_id             UUID NOT NULL,
    source_system        TEXT,
    source_endpoint      TEXT,
    load_date            TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT
);

DROP TABLE IF EXISTS raw.scada_alerts CASCADE;
CREATE TABLE raw.scada_alerts (
    raw_id               BIGSERIAL PRIMARY KEY,
    alert_id             TEXT,
    equipment_id         TEXT,
    sensor_type          TEXT,
    alert_type           TEXT,
    threshold            NUMERIC(18, 4),
    current_value        NUMERIC(18, 4),
    unit                 TEXT,
    alert_timestamp      TIMESTAMP,
    severity             TEXT,
    batch_id             UUID NOT NULL,
    source_system        TEXT,
    source_endpoint      TEXT,
    load_date            TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT
);

DROP TABLE IF EXISTS raw.primavera_projects CASCADE;
CREATE TABLE raw.primavera_projects (
    raw_id               BIGSERIAL PRIMARY KEY,
    project_id           TEXT,
    project_name         TEXT,
    project_type         TEXT,
    location_id          TEXT,
    start_date           DATE,
    end_date             DATE,
    baseline_budget      NUMERIC(18, 2),
    status               TEXT,
    percent_complete     NUMERIC(8, 2),
    batch_id             UUID NOT NULL,
    source_system        TEXT,
    source_endpoint      TEXT,
    load_date            TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT
);

DROP TABLE IF EXISTS raw.primavera_activities CASCADE;
CREATE TABLE raw.primavera_activities (
    raw_id               BIGSERIAL PRIMARY KEY,
    project_id           TEXT,
    activity_id          TEXT,
    activity_name        TEXT,
    wbs_code             TEXT,
    duration_days        NUMERIC(10, 2),
    planned_start        DATE,
    planned_finish       DATE,
    actual_start         DATE,
    actual_finish        DATE,
    pct_complete         NUMERIC(8, 2),
    predecessor_ids      TEXT,
    is_milestone         BOOLEAN,
    batch_id             UUID NOT NULL,
    source_system        TEXT,
    source_endpoint      TEXT,
    load_date            TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT
);
CREATE INDEX IF NOT EXISTS idx_raw_primavera_act_batch ON raw.primavera_activities(batch_id);

DROP TABLE IF EXISTS raw.primavera_locations CASCADE;
CREATE TABLE raw.primavera_locations (
    raw_id               BIGSERIAL PRIMARY KEY,
    location_id          TEXT,
    country              TEXT,
    region               TEXT,
    city                 TEXT,
    site_name            TEXT,
    batch_id             UUID NOT NULL,
    source_system        TEXT,
    source_endpoint      TEXT,
    load_date            TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT
);

DROP TABLE IF EXISTS raw.primavera_risks CASCADE;
CREATE TABLE raw.primavera_risks (
    raw_id               BIGSERIAL PRIMARY KEY,
    risk_event_id        TEXT,
    risk_id              TEXT,
    risk_name            TEXT,
    risk_category        TEXT,
    risk_description     TEXT,
    project_id           TEXT,
    probability          NUMERIC(5, 2),
    severity_score       INTEGER,
    impact_cost          NUMERIC(18, 2),
    impact_days          INTEGER,
    risk_date            DATE,
    batch_id             UUID NOT NULL,
    source_system        TEXT,
    source_endpoint      TEXT,
    load_date            TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT
);

DROP TABLE IF EXISTS raw.erp_transactions CASCADE;
CREATE TABLE raw.erp_transactions (
    raw_id               BIGSERIAL PRIMARY KEY,
    transaction_id       TEXT,
    transaction_type     TEXT,
    project_id           TEXT,
    vendor_id            TEXT,
    planned_amount       NUMERIC(18, 2),
    amount               NUMERIC(18, 2),
    currency             TEXT,
    transaction_date     DATE,
    cost_center          TEXT,
    description          TEXT,
    status               TEXT,
    batch_id             UUID NOT NULL,
    source_system        TEXT,
    source_endpoint      TEXT,
    load_date            TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT
);

DROP TABLE IF EXISTS raw.erp_purchase_orders CASCADE;
CREATE TABLE raw.erp_purchase_orders (
    raw_id               BIGSERIAL PRIMARY KEY,
    po_id                TEXT,
    vendor_id            TEXT,
    project_id           TEXT,
    order_date           DATE,
    expected_delivery    DATE,
    actual_delivery      DATE,
    total_amount         NUMERIC(18, 2),
    currency             TEXT,
    status               TEXT,
    items_count          INTEGER,
    batch_id             UUID NOT NULL,
    source_system        TEXT,
    source_endpoint      TEXT,
    load_date            TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT
);

DROP TABLE IF EXISTS raw.maintenance_orders CASCADE;
CREATE TABLE raw.maintenance_orders (
    raw_id               BIGSERIAL PRIMARY KEY,
    equipment_id         TEXT,
    work_order_id        TEXT,
    order_type           TEXT,
    priority             TEXT,
    status               TEXT,
    created_date         DATE,
    completed_date       DATE,
    downtime_hours       NUMERIC(10, 2),
    cost                 NUMERIC(18, 2),
    description          TEXT,
    batch_id             UUID NOT NULL,
    source_system        TEXT,
    source_endpoint      TEXT,
    load_date            TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT
);

DROP TABLE IF EXISTS raw.maintenance_equipment CASCADE;
CREATE TABLE raw.maintenance_equipment (
    raw_id               BIGSERIAL PRIMARY KEY,
    equipment_id         TEXT,
    equipment_name       TEXT,
    equipment_type       TEXT,
    location             TEXT,
    status               TEXT,
    hours_operated       NUMERIC(12, 2),
    last_maintenance     DATE,
    next_scheduled       DATE,
    batch_id             UUID NOT NULL,
    source_system        TEXT,
    source_endpoint      TEXT,
    load_date            TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT
);

DROP TABLE IF EXISTS raw.hr_employees CASCADE;
CREATE TABLE raw.hr_employees (
    raw_id               BIGSERIAL PRIMARY KEY,
    employee_id          TEXT,
    full_name            TEXT,
    department           TEXT,
    position             TEXT,
    hire_date            DATE,
    salary               NUMERIC(14, 2),
    employment_type      TEXT,
    status               TEXT,
    location             TEXT,
    batch_id             UUID NOT NULL,
    source_system        TEXT,
    source_endpoint      TEXT,
    load_date            TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT
);

DROP TABLE IF EXISTS raw.hr_payroll CASCADE;
CREATE TABLE raw.hr_payroll (
    raw_id               BIGSERIAL PRIMARY KEY,
    payroll_id           TEXT,
    employee_id          TEXT,
    pay_period           TEXT,
    base_salary          NUMERIC(14, 2),
    overtime_hours       NUMERIC(10, 2),
    overtime_pay         NUMERIC(14, 2),
    bonus                NUMERIC(14, 2),
    deductions           NUMERIC(14, 2),
    net_pay              NUMERIC(14, 2),
    payment_date         DATE,
    batch_id             UUID NOT NULL,
    source_system        TEXT,
    source_endpoint      TEXT,
    load_date            TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT
);

DROP TABLE IF EXISTS raw.hr_attendance CASCADE;
CREATE TABLE raw.hr_attendance (
    raw_id               BIGSERIAL PRIMARY KEY,
    attendance_id        TEXT,
    employee_id          TEXT,
    project_id           TEXT,
    attendance_date      DATE,
    hours_worked         NUMERIC(10, 2),
    overtime_hours       NUMERIC(10, 2),
    productivity_score   NUMERIC(5, 2),
    status               TEXT,
    check_in             TEXT,
    check_out            TEXT,
    location             TEXT,
    batch_id             UUID NOT NULL,
    source_system        TEXT,
    source_endpoint      TEXT,
    load_date            TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT
);

DROP TABLE IF EXISTS raw.procurement_vendors CASCADE;
CREATE TABLE raw.procurement_vendors (
    raw_id               BIGSERIAL PRIMARY KEY,
    vendor_id            TEXT,
    vendor_name          TEXT,
    category             TEXT,
    country              TEXT,
    batch_id             UUID NOT NULL,
    source_system        TEXT,
    source_endpoint      TEXT,
    load_date            TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT
);

DROP TABLE IF EXISTS raw.procurement_contracts CASCADE;
CREATE TABLE raw.procurement_contracts (
    raw_id               BIGSERIAL PRIMARY KEY,
    contract_id          TEXT,
    vendor_id            TEXT,
    project_id           TEXT,
    contract_type        TEXT,
    total_amount         NUMERIC(18, 2),
    paid_amount          NUMERIC(18, 2),
    start_date           DATE,
    end_date             DATE,
    status               TEXT,
    description          TEXT,
    payment_terms        TEXT,
    batch_id             UUID NOT NULL,
    source_system        TEXT,
    source_endpoint      TEXT,
    load_date            TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT
);

DROP TABLE IF EXISTS raw.procurement_tenders CASCADE;
CREATE TABLE raw.procurement_tenders (
    raw_id               BIGSERIAL PRIMARY KEY,
    tender_id            TEXT,
    project_id           TEXT,
    tender_name          TEXT,
    open_date            DATE,
    close_date           DATE,
    award_date           DATE,
    status               TEXT,
    estimated_value      NUMERIC(18, 2),
    bidders_count        INTEGER,
    awarded_vendor       TEXT,
    batch_id             UUID NOT NULL,
    source_system        TEXT,
    source_endpoint      TEXT,
    load_date            TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT
);

DROP TABLE IF EXISTS raw.procurement_deliveries CASCADE;
CREATE TABLE raw.procurement_deliveries (
    raw_id               BIGSERIAL PRIMARY KEY,
    delivery_id          TEXT,
    contract_id          TEXT,
    vendor_id            TEXT,
    project_id           TEXT,
    material             TEXT,
    quantity             NUMERIC(14, 2),
    unit                 TEXT,
    order_date           DATE,
    expected_date        DATE,
    actual_date          DATE,
    status               TEXT,
    inspection_status    TEXT,
    batch_id             UUID NOT NULL,
    source_system        TEXT,
    source_endpoint      TEXT,
    load_date            TIMESTAMP NOT NULL DEFAULT NOW(),
    record_hash          TEXT
);

COMMENT ON SCHEMA raw IS 'Capa raw: datos tipados desde staging con trazabilidad de batch.';

