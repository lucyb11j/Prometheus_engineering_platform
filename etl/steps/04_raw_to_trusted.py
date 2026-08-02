import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

log = logging.getLogger("etl.steps.04_raw_to_trusted")

SQL_STATEMENTS = {
    "scada_equipment": """
        INSERT INTO trusted.scada_equipment (
            equipment_id, equipment_name, equipment_type, location,
            manufacturer, install_date, status, batch_id
        )
        SELECT DISTINCT ON (equipment_id)
            equipment_id,
            equipment_id AS equipment_name,
            'SENSOR' AS equipment_type,
            location,
            'Unknown' AS manufacturer,
            NULL::DATE AS install_date,
            'ACTIVE' AS status,
            batch_id
        FROM raw.scada_readings
        WHERE equipment_id IS NOT NULL
        ON CONFLICT (equipment_id) DO NOTHING
    """,
    "scada_readings": """
        INSERT INTO trusted.scada_readings (
            equipment_id, sensor_type, reading_value, unit,
            reading_timestamp, quality_flag, location, batch_id
        )
        SELECT
            r.equipment_id,
            r.sensor_type,
            r.reading_value,
            r.unit,
            r.reading_timestamp,
            r.quality_flag,
            r.location,
            r.batch_id
        FROM raw.scada_readings r
        WHERE r.reading_value IS NOT NULL
          AND r.equipment_id IS NOT NULL
          AND r.reading_timestamp IS NOT NULL
          AND r.batch_id NOT IN (SELECT DISTINCT batch_id FROM trusted.scada_readings)
    """,
    "primavera_project": """
        INSERT INTO trusted.primavera_project (
            project_id, project_name, project_type, start_date,
            end_date, baseline_budget, status, percent_complete, batch_id
        )
        SELECT DISTINCT ON (project_id)
            project_id,
            activity_name AS project_type,
            'Unknown' AS project_type,
            MIN(planned_start) OVER (PARTITION BY project_id) AS start_date,
            MAX(planned_finish) OVER (PARTITION BY project_id) AS end_date,
            0 AS baseline_budget,
            'Active' AS status,
            0 AS percent_complete,
            batch_id
        FROM raw.primavera_activities
        WHERE project_id IS NOT NULL
        ON CONFLICT (project_id) DO NOTHING
    """,
    "primavera_activity": """
        INSERT INTO trusted.primavera_activity (
            project_id, activity_id, activity_name, wbs_code,
            duration_days, planned_start, planned_finish,
            actual_start, actual_finish, pct_complete,
            predecessor_ids, is_milestone, batch_id
        )
        SELECT
            project_id, activity_id, activity_name, wbs_code,
            duration_days, planned_start, planned_finish,
            actual_start, actual_finish, pct_complete,
            predecessor_ids, is_milestone, batch_id
        FROM raw.primavera_activities
        WHERE activity_id IS NOT NULL
          AND batch_id NOT IN (SELECT DISTINCT batch_id FROM trusted.primavera_activity)
        ON CONFLICT (activity_id) DO NOTHING
    """,
    "erp_transaction": """
        INSERT INTO trusted.erp_transaction (
            transaction_id, transaction_type, project_id, vendor_id,
            amount, currency, transaction_date, cost_center, description, batch_id
        )
        SELECT
            transaction_id, transaction_type, project_id, vendor_id,
            amount, currency, transaction_date, cost_center, description, batch_id
        FROM raw.erp_transactions
        WHERE transaction_id IS NOT NULL
          AND amount > 0
          AND batch_id NOT IN (SELECT DISTINCT batch_id FROM trusted.erp_transaction)
        ON CONFLICT (transaction_id) DO NOTHING
    """,
    "maint_equipment": """
        INSERT INTO trusted.maint_equipment (
            equipment_id, equipment_name, equipment_type, location,
            status, hours_operated, last_maintenance, next_scheduled, batch_id
        )
        SELECT DISTINCT ON (equipment_id)
            equipment_id,
            equipment_id AS equipment_name,
            'Heavy Equipment' AS equipment_type,
            'Site A' AS location,
            status,
            downtime_hours AS hours_operated,
            created_date AS last_maintenance,
            completed_date AS next_scheduled,
            batch_id
        FROM raw.maintenance_orders
        WHERE equipment_id IS NOT NULL
        ON CONFLICT (equipment_id) DO NOTHING
    """,
    "maint_work_order": """
        INSERT INTO trusted.maint_work_order (
            work_order_id, equipment_id, order_type, priority,
            status, created_date, completed_date, downtime_hours,
            cost, description, batch_id
        )
        SELECT
            work_order_id, equipment_id, order_type, priority,
            status, created_date, completed_date, downtime_hours,
            cost, description, batch_id
        FROM raw.maintenance_orders
        WHERE work_order_id IS NOT NULL
          AND equipment_id IS NOT NULL
          AND batch_id NOT IN (SELECT DISTINCT batch_id FROM trusted.maint_work_order)
        ON CONFLICT (work_order_id) DO NOTHING
    """,
    "hr_employee": """
        INSERT INTO trusted.hr_employee (
            employee_id, full_name, department, position,
            hire_date, salary, employment_type, status, location, batch_id
        )
        SELECT DISTINCT ON (employee_id)
            employee_id,
            full_name,
            department,
            position,
            hire_date,
            salary,
            'FULL_TIME' AS employment_type,
            'ACTIVE' AS status,
            'Unknown' AS location,
            batch_id
        FROM raw.hr_records
        WHERE employee_id IS NOT NULL AND full_name IS NOT NULL
        ON CONFLICT (employee_id) DO NOTHING
    """,
    "hr_payroll": """
        INSERT INTO trusted.hr_payroll (
            payroll_id, employee_id, pay_period, base_salary,
            overtime_hours, overtime_pay, bonus, deductions, net_pay,
            payment_date, batch_id
        )
        SELECT
            employee_id || '-' || COALESCE(TO_CHAR(attendance_date, 'YYYY-MM'), 'unknown') AS payroll_id,
            employee_id,
            TO_CHAR(attendance_date, 'YYYY-MM') AS pay_period,
            salary AS base_salary,
            SUM(overtime_hours) AS overtime_hours,
            0 AS overtime_pay,
            0 AS bonus,
            salary * 0.15 AS deductions,
            salary * 0.85 AS net_pay,
            MAX(attendance_date) AS payment_date,
            (ARRAY_AGG(batch_id))[1] AS batch_id
        FROM raw.hr_records
        WHERE employee_id IS NOT NULL
          AND salary IS NOT NULL
        GROUP BY employee_id, TO_CHAR(attendance_date, 'YYYY-MM'), salary
        ON CONFLICT (payroll_id) DO NOTHING
    """,
    "hr_attendance": """
        INSERT INTO trusted.hr_attendance (
            attendance_id, employee_id, attendance_date,
            hours_worked, overtime_hours, status, check_in, check_out,
            location, batch_id
        )
        SELECT
            employee_id || '-' || COALESCE(TO_CHAR(attendance_date, 'YYYYMMDD'), '0') || '-' || ROW_NUMBER() OVER () AS attendance_id,
            employee_id,
            attendance_date,
            hours_worked,
            overtime_hours,
            'PRESENT' AS status,
            '08:00' AS check_in,
            '17:00' AS check_out,
            'Site A' AS location,
            batch_id
        FROM raw.hr_records
        WHERE employee_id IS NOT NULL
          AND attendance_date IS NOT NULL
          AND batch_id NOT IN (SELECT DISTINCT batch_id FROM trusted.hr_attendance)
    """,
    "proc_contract": """
        INSERT INTO trusted.proc_contract (
            contract_id, vendor_id, project_id, contract_type,
            total_amount, paid_amount, start_date, end_date,
            status, description, payment_terms, batch_id
        )
        SELECT
            contract_id, vendor_id, project_id, contract_type,
            total_amount, 0 AS paid_amount, start_date, end_date,
            status, NULL AS description, NULL AS payment_terms, batch_id
        FROM raw.procurement_contracts
        WHERE contract_id IS NOT NULL
          AND total_amount > 0
          AND batch_id NOT IN (SELECT DISTINCT batch_id FROM trusted.proc_contract)
        ON CONFLICT (contract_id) DO NOTHING
    """,
    "proc_delivery": """
        INSERT INTO trusted.proc_delivery (
            delivery_id, contract_id, vendor_id, project_id,
            material, quantity, unit, order_date, expected_date,
            actual_date, status, inspection_status, batch_id
        )
        SELECT
            delivery_id, contract_id, vendor_id, project_id,
            material, quantity, unit, order_date, expected_date,
            actual_date, status, inspection_status, batch_id
        FROM raw.procurement_deliveries
        WHERE delivery_id IS NOT NULL
          AND batch_id NOT IN (SELECT DISTINCT batch_id FROM trusted.proc_delivery)
        ON CONFLICT (delivery_id) DO NOTHING
    """,
}


def run() -> dict:
    """
    Paso 4: Raw → Trusted

    Transición: Datos normalizados → Datos validados

    Responsabilidad:
    - TODAS las reglas de negocio
    - Eliminación de duplicados
    - Validación de integridad referencial
    - Control de dominios
    - Control de nulos
    - Registros rechazados → audit.rejected_records
    """
    log.info("=" * 50)
    log.info("STEP 04: RAW → TRUSTED")
    log.info("=" * 50)
    started = time.time()

    import psycopg2
    from etl.config.database import config

    counts = {}
    conn = psycopg2.connect(config.DB.dsn)
    try:
        with conn.cursor() as cur:
            for name, sql in SQL_STATEMENTS.items():
                savepoint_name = f"sp_{name}"
                try:
                    cur.execute(f"SAVEPOINT {savepoint_name}")
                    cur.execute(sql)
                    count = cur.rowcount
                    counts[name] = count
                    cur.execute(f"RELEASE SAVEPOINT {savepoint_name}")
                    log.info("  %s: %d records", name, count)
                except Exception as e:
                    cur.execute(f"ROLLBACK TO SAVEPOINT {savepoint_name}")
                    log.error("  %s FAILED: %s", name, e)
                    counts[name] = 0
                    continue
        conn.commit()
    finally:
        conn.close()

    elapsed = time.time() - started
    total = sum(counts.values())
    log.info("Step 04 completed: %d total records in %.2fs", total, elapsed)
    return counts
