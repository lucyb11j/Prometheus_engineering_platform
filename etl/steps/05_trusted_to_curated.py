import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

log = logging.getLogger("etl.steps.05_trusted_to_curated")

SQL_STATEMENTS = {
    "dim_project_from_primavera": """
        INSERT INTO curated.dim_project (
            project_id, project_name, project_type, status,
            start_date, end_date, baseline_budget, is_active
        )
        SELECT
            project_id,
            COALESCE(project_name, project_id) AS project_name,
            COALESCE(project_type, 'Unknown') AS project_type,
            COALESCE(status, 'Active') AS status,
            start_date, end_date, baseline_budget,
            CASE WHEN status = 'Active' THEN TRUE ELSE FALSE END
        FROM trusted.primavera_project
        ON CONFLICT (project_id) DO UPDATE SET
            project_name = EXCLUDED.project_name,
            status = EXCLUDED.status,
            baseline_budget = EXCLUDED.baseline_budget
    """,
    "dim_equipment_from_scada": """
        INSERT INTO curated.dim_equipment (
            equipment_id, equipment_name, equipment_type, location,
            manufacturer, install_date, status, source_system
        )
        SELECT
            equipment_id, equipment_name, equipment_type, location,
            manufacturer, install_date, status, 'scada'
        FROM trusted.scada_equipment
        ON CONFLICT (equipment_id) DO UPDATE SET
            equipment_name = EXCLUDED.equipment_name,
            status = EXCLUDED.status
    """,
    "dim_equipment_from_maint": """
        INSERT INTO curated.dim_equipment (
            equipment_id, equipment_name, equipment_type, location,
            status, source_system
        )
        SELECT
            equipment_id, equipment_name, equipment_type, location,
            status, 'maintenance'
        FROM trusted.maint_equipment
        ON CONFLICT (equipment_id) DO UPDATE SET
            equipment_name = EXCLUDED.equipment_name,
            status = EXCLUDED.status
    """,
    "dim_employee": """
        INSERT INTO curated.dim_employee (
            employee_id, full_name, department, position,
            hire_date, employment_type, status, location
        )
        SELECT
            employee_id, full_name, department, position,
            hire_date, employment_type, status, location
        FROM trusted.hr_employee
        ON CONFLICT (employee_id) DO UPDATE SET
            full_name = EXCLUDED.full_name,
            department = EXCLUDED.department,
            status = EXCLUDED.status
    """,
    "dim_vendor_from_proc": """
        INSERT INTO curated.dim_vendor (vendor_id, vendor_name)
        SELECT DISTINCT
            vendor_id,
            COALESCE(vendor_id, 'Unknown') AS vendor_name
        FROM trusted.proc_contract
        WHERE vendor_id IS NOT NULL
        ON CONFLICT (vendor_id) DO NOTHING
    """,
    "fact_scada": """
        INSERT INTO curated.fact_scada_readings (
            equipment_sk, sensor_sk, date_key, reading_timestamp,
            reading_value, quality_flag, batch_id
        )
        SELECT
            de.equipment_sk,
            ds.sensor_sk,
            dd.date_key,
            t.reading_timestamp,
            t.reading_value,
            t.quality_flag,
            t.batch_id
        FROM trusted.scada_readings t
        JOIN curated.dim_equipment de ON de.equipment_id = t.equipment_id
        JOIN curated.dim_sensor ds ON ds.sensor_type = t.sensor_type
        LEFT JOIN curated.dim_date dd ON dd.full_date = t.reading_timestamp::DATE
        WHERE t.batch_id NOT IN (SELECT DISTINCT batch_id FROM curated.fact_scada_readings)
    """,
    "fact_primavera": """
        INSERT INTO curated.fact_primavera_activity (
            project_sk, activity_id, activity_name, wbs_code,
            duration_days, planned_start, planned_finish,
            actual_start, actual_finish, pct_complete,
            is_milestone, batch_id
        )
        SELECT
            dp.project_sk,
            t.activity_id, t.activity_name, t.wbs_code,
            t.duration_days, t.planned_start, t.planned_finish,
            t.actual_start, t.actual_finish, t.pct_complete,
            t.is_milestone, t.batch_id
        FROM trusted.primavera_activity t
        LEFT JOIN curated.dim_project dp ON dp.project_id = t.project_id
        WHERE t.batch_id NOT IN (SELECT DISTINCT batch_id FROM curated.fact_primavera_activity)
    """,
    "fact_erp": """
        INSERT INTO curated.fact_erp_transaction (
            transaction_id, transaction_type, project_sk, vendor_sk,
            amount, currency, transaction_date, cost_center, batch_id
        )
        SELECT
            t.transaction_id, t.transaction_type,
            dp.project_sk, dv.vendor_sk,
            t.amount, t.currency, t.transaction_date, t.cost_center,
            t.batch_id
        FROM trusted.erp_transaction t
        LEFT JOIN curated.dim_project dp ON dp.project_id = t.project_id
        LEFT JOIN curated.dim_vendor dv ON dv.vendor_id = t.vendor_id
        WHERE t.batch_id NOT IN (SELECT DISTINCT batch_id FROM curated.fact_erp_transaction)
    """,
    "fact_maintenance": """
        INSERT INTO curated.fact_maintenance_order (
            equipment_sk, work_order_id, order_type, priority,
            status, created_date, completed_date, downtime_hours,
            cost, batch_id
        )
        SELECT
            de.equipment_sk,
            t.work_order_id, t.order_type, t.priority,
            t.status, t.created_date, t.completed_date,
            t.downtime_hours, t.cost, t.batch_id
        FROM trusted.maint_work_order t
        JOIN curated.dim_equipment de ON de.equipment_id = t.equipment_id
        WHERE t.batch_id NOT IN (SELECT DISTINCT batch_id FROM curated.fact_maintenance_order)
    """,
    "fact_payroll": """
        INSERT INTO curated.fact_hr_payroll (
            employee_sk, pay_period, base_salary,
            overtime_hours, overtime_pay, bonus, deductions,
            net_pay, payment_date, batch_id
        )
        SELECT
            de.employee_sk,
            t.pay_period, t.base_salary,
            t.overtime_hours, t.overtime_pay, t.bonus, t.deductions,
            t.net_pay, t.payment_date, t.batch_id
        FROM trusted.hr_payroll t
        JOIN curated.dim_employee de ON de.employee_id = t.employee_id
        WHERE t.batch_id NOT IN (SELECT DISTINCT batch_id FROM curated.fact_hr_payroll)
    """,
    "fact_attendance": """
        INSERT INTO curated.fact_hr_attendance (
            employee_sk, date_key, attendance_date,
            hours_worked, overtime_hours, status, location, batch_id
        )
        SELECT
            de.employee_sk,
            dd.date_key,
            t.attendance_date,
            t.hours_worked, t.overtime_hours, t.status, t.location,
            t.batch_id
        FROM trusted.hr_attendance t
        JOIN curated.dim_employee de ON de.employee_id = t.employee_id
        LEFT JOIN curated.dim_date dd ON dd.full_date = t.attendance_date
        WHERE t.batch_id NOT IN (SELECT DISTINCT batch_id FROM curated.fact_hr_attendance)
    """,
    "fact_procurement": """
        INSERT INTO curated.fact_procurement_delivery (
            contract_id, vendor_sk, project_sk, material,
            quantity, unit, order_date, expected_date, actual_date,
            delivery_status, batch_id
        )
        SELECT
            t.contract_id, dv.vendor_sk, dp.project_sk,
            t.material, t.quantity, t.unit,
            t.order_date, t.expected_date, t.actual_date,
            t.status, t.batch_id
        FROM trusted.proc_delivery t
        LEFT JOIN curated.dim_vendor dv ON dv.vendor_id = t.vendor_id
        LEFT JOIN curated.dim_project dp ON dp.project_id = t.project_id
        WHERE t.batch_id NOT IN (SELECT DISTINCT batch_id FROM curated.fact_procurement_delivery)
    """,
}


def run() -> dict:
    """
    Paso 5: Trusted → Curated

    Transición: Datos validados → Modelo dimensional

    Responsabilidad:
    - Construir dimensiones (SCD Type 1/2)
    - Construir hechos
    - Generar claves sustitutas
    - Agregaciones
    - NO repetir validaciones de Trusted
    """
    log.info("=" * 50)
    log.info("STEP 05: TRUSTED → CURATED")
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
    log.info("Step 05 completed: %d total records in %.2fs", total, elapsed)
    return counts
