-- ============================================================
-- TRUSTED SCHEMA - Datos validados, deduplicados y con reglas de negocio
-- ============================================================

CREATE SCHEMA IF NOT EXISTS trusted;

DROP TABLE IF EXISTS trusted.scada_readings CASCADE;
DROP TABLE IF EXISTS trusted.scada_equipment CASCADE;
DROP TABLE IF EXISTS trusted.scada_alerts CASCADE;
DROP TABLE IF EXISTS trusted.primavera_risk CASCADE;
DROP TABLE IF EXISTS trusted.primavera_activity CASCADE;
DROP TABLE IF EXISTS trusted.primavera_project CASCADE;
DROP TABLE IF EXISTS trusted.primavera_location CASCADE;
DROP TABLE IF EXISTS trusted.erp_transaction CASCADE;
DROP TABLE IF EXISTS trusted.erp_purchase_order CASCADE;
DROP TABLE IF EXISTS trusted.maint_work_order CASCADE;
DROP TABLE IF EXISTS trusted.maint_equipment CASCADE;
DROP TABLE IF EXISTS trusted.hr_attendance CASCADE;
DROP TABLE IF EXISTS trusted.hr_payroll CASCADE;
DROP TABLE IF EXISTS trusted.hr_employee CASCADE;
DROP TABLE IF EXISTS trusted.proc_delivery CASCADE;
DROP TABLE IF EXISTS trusted.proc_contract CASCADE;
DROP TABLE IF EXISTS trusted.proc_vendor CASCADE;

CREATE TABLE trusted.scada_equipment (
    equipment_id         TEXT PRIMARY KEY,
    equipment_name       TEXT NOT NULL,
    equipment_type       TEXT NOT NULL,
    location             TEXT,
    manufacturer         TEXT,
    install_date         DATE,
    status               TEXT NOT NULL,
    batch_id             UUID NOT NULL,
    updated_at           TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE trusted.scada_readings (
    reading_id           BIGSERIAL PRIMARY KEY,
    equipment_id         TEXT NOT NULL REFERENCES trusted.scada_equipment(equipment_id),
    sensor_type          TEXT NOT NULL,
    reading_value        NUMERIC(18, 4) NOT NULL,
    unit                 TEXT,
    reading_timestamp    TIMESTAMP NOT NULL,
    quality_flag         BOOLEAN NOT NULL,
    location             TEXT,
    batch_id             UUID NOT NULL,
    UNIQUE (equipment_id, sensor_type, reading_timestamp)
);

CREATE TABLE trusted.scada_alerts (
    alert_id             TEXT PRIMARY KEY,
    equipment_id         TEXT NOT NULL,
    sensor_type          TEXT NOT NULL,
    alert_type           TEXT NOT NULL,
    threshold            NUMERIC(18, 4),
    current_value        NUMERIC(18, 4),
    unit                 TEXT,
    alert_timestamp      TIMESTAMP,
    severity             TEXT NOT NULL,
    batch_id             UUID NOT NULL
);

CREATE TABLE trusted.primavera_location (
    location_id          TEXT PRIMARY KEY,
    country              TEXT NOT NULL,
    region               TEXT NOT NULL,
    city                 TEXT NOT NULL,
    site_name            TEXT NOT NULL,
    batch_id             UUID NOT NULL
);

CREATE TABLE trusted.primavera_project (
    project_id           TEXT PRIMARY KEY,
    project_name         TEXT NOT NULL,
    project_type         TEXT NOT NULL,
    location_id          TEXT,
    start_date           DATE NOT NULL,
    end_date             DATE NOT NULL,
    baseline_budget      NUMERIC(18, 2) NOT NULL CHECK (baseline_budget > 0),
    status               TEXT NOT NULL,
    percent_complete     NUMERIC(8, 2) NOT NULL CHECK (percent_complete BETWEEN 0 AND 100),
    batch_id             UUID NOT NULL,
    CHECK (end_date >= start_date)
);

CREATE TABLE trusted.primavera_activity (
    activity_id          TEXT PRIMARY KEY,
    project_id           TEXT NOT NULL REFERENCES trusted.primavera_project(project_id),
    activity_name        TEXT NOT NULL,
    wbs_code             TEXT,
    duration_days        NUMERIC(10, 2) CHECK (duration_days >= 0),
    planned_start        DATE,
    planned_finish       DATE,
    actual_start         DATE,
    actual_finish        DATE,
    pct_complete         NUMERIC(8, 2) CHECK (pct_complete BETWEEN 0 AND 100),
    predecessor_ids      TEXT,
    is_milestone         BOOLEAN,
    batch_id             UUID NOT NULL
);

CREATE TABLE trusted.primavera_risk (
    risk_event_id        TEXT PRIMARY KEY,
    risk_id              TEXT NOT NULL,
    risk_name            TEXT NOT NULL,
    risk_category        TEXT NOT NULL,
    risk_description     TEXT,
    project_id           TEXT NOT NULL REFERENCES trusted.primavera_project(project_id),
    probability          NUMERIC(5, 2) NOT NULL CHECK (probability BETWEEN 0 AND 1),
    severity_score       INTEGER NOT NULL CHECK (severity_score BETWEEN 1 AND 10),
    impact_cost          NUMERIC(18, 2) NOT NULL CHECK (impact_cost >= 0),
    impact_days          INTEGER NOT NULL CHECK (impact_days >= 0),
    risk_date            DATE NOT NULL,
    batch_id             UUID NOT NULL
);

CREATE TABLE trusted.proc_vendor (
    vendor_id            TEXT PRIMARY KEY,
    vendor_name          TEXT NOT NULL,
    category             TEXT NOT NULL,
    country              TEXT NOT NULL,
    batch_id             UUID NOT NULL
);

CREATE TABLE trusted.erp_transaction (
    transaction_id       TEXT PRIMARY KEY,
    transaction_type     TEXT NOT NULL,
    project_id           TEXT NOT NULL,
    vendor_id            TEXT,
    planned_amount       NUMERIC(18, 2) NOT NULL CHECK (planned_amount > 0),
    amount               NUMERIC(18, 2) NOT NULL CHECK (amount > 0),
    currency             TEXT NOT NULL,
    transaction_date     DATE NOT NULL,
    cost_center          TEXT,
    description          TEXT,
    status               TEXT,
    batch_id             UUID NOT NULL
);

CREATE TABLE trusted.erp_purchase_order (
    po_id                TEXT PRIMARY KEY,
    vendor_id            TEXT NOT NULL,
    project_id           TEXT NOT NULL,
    order_date           DATE NOT NULL,
    expected_delivery    DATE,
    actual_delivery      DATE,
    total_amount         NUMERIC(18, 2) NOT NULL CHECK (total_amount > 0),
    currency             TEXT NOT NULL,
    status               TEXT NOT NULL,
    items_count          INTEGER,
    batch_id             UUID NOT NULL
);

CREATE TABLE trusted.maint_equipment (
    equipment_id         TEXT PRIMARY KEY,
    equipment_name       TEXT NOT NULL,
    equipment_type       TEXT NOT NULL,
    location             TEXT,
    status               TEXT NOT NULL,
    hours_operated       NUMERIC(12, 2),
    last_maintenance     DATE,
    next_scheduled       DATE,
    batch_id             UUID NOT NULL
);

CREATE TABLE trusted.maint_work_order (
    work_order_id        TEXT PRIMARY KEY,
    equipment_id         TEXT NOT NULL REFERENCES trusted.maint_equipment(equipment_id),
    order_type           TEXT NOT NULL,
    priority             TEXT NOT NULL,
    status               TEXT NOT NULL,
    created_date         DATE NOT NULL,
    completed_date       DATE,
    downtime_hours       NUMERIC(10, 2) NOT NULL CHECK (downtime_hours > 0),
    cost                 NUMERIC(18, 2) NOT NULL CHECK (cost > 0),
    description          TEXT,
    batch_id             UUID NOT NULL
);

CREATE TABLE trusted.hr_employee (
    employee_id          TEXT PRIMARY KEY,
    full_name            TEXT NOT NULL,
    department           TEXT NOT NULL,
    position             TEXT NOT NULL,
    hire_date            DATE,
    salary               NUMERIC(14, 2) NOT NULL CHECK (salary >= 0),
    employment_type      TEXT NOT NULL,
    status               TEXT NOT NULL,
    location             TEXT,
    batch_id             UUID NOT NULL
);

CREATE TABLE trusted.hr_payroll (
    payroll_id           TEXT PRIMARY KEY,
    employee_id          TEXT NOT NULL REFERENCES trusted.hr_employee(employee_id),
    pay_period           TEXT NOT NULL,
    base_salary          NUMERIC(14, 2) NOT NULL CHECK (base_salary >= 0),
    overtime_hours       NUMERIC(10, 2) NOT NULL CHECK (overtime_hours >= 0),
    overtime_pay         NUMERIC(14, 2) NOT NULL CHECK (overtime_pay >= 0),
    bonus                NUMERIC(14, 2) NOT NULL CHECK (bonus >= 0),
    deductions           NUMERIC(14, 2) NOT NULL CHECK (deductions >= 0),
    net_pay              NUMERIC(14, 2) NOT NULL CHECK (net_pay >= 0),
    payment_date         DATE NOT NULL,
    batch_id             UUID NOT NULL
);

CREATE TABLE trusted.hr_attendance (
    attendance_id        TEXT PRIMARY KEY,
    employee_id          TEXT NOT NULL REFERENCES trusted.hr_employee(employee_id),
    project_id           TEXT,
    attendance_date      DATE NOT NULL,
    hours_worked         NUMERIC(10, 2) NOT NULL CHECK (hours_worked BETWEEN 0 AND 24),
    overtime_hours       NUMERIC(10, 2) NOT NULL CHECK (overtime_hours >= 0),
    productivity_score   NUMERIC(5, 2) NOT NULL CHECK (productivity_score BETWEEN 0 AND 1),
    status               TEXT NOT NULL,
    check_in             TEXT,
    check_out            TEXT,
    location             TEXT,
    batch_id             UUID NOT NULL
);

CREATE TABLE trusted.proc_contract (
    contract_id          TEXT PRIMARY KEY,
    vendor_id            TEXT NOT NULL,
    project_id           TEXT NOT NULL,
    contract_type        TEXT NOT NULL,
    total_amount         NUMERIC(18, 2) NOT NULL CHECK (total_amount > 0),
    paid_amount          NUMERIC(18, 2) NOT NULL CHECK (paid_amount >= 0),
    start_date           DATE NOT NULL,
    end_date             DATE NOT NULL,
    status               TEXT NOT NULL,
    description          TEXT,
    payment_terms        TEXT,
    batch_id             UUID NOT NULL
);

CREATE TABLE trusted.proc_delivery (
    delivery_id          TEXT PRIMARY KEY,
    contract_id          TEXT NOT NULL REFERENCES trusted.proc_contract(contract_id),
    vendor_id            TEXT NOT NULL,
    project_id           TEXT NOT NULL,
    material             TEXT NOT NULL,
    quantity             NUMERIC(14, 2) NOT NULL CHECK (quantity > 0),
    unit                 TEXT NOT NULL,
    order_date           DATE NOT NULL,
    expected_date        DATE,
    actual_date          DATE,
    status               TEXT NOT NULL,
    inspection_status    TEXT,
    batch_id             UUID NOT NULL
);

COMMENT ON SCHEMA trusted IS 'Capa trusted: datos validados, deduplicados y con integridad referencial.';

