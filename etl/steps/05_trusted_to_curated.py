import logging
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from etl.audit import log_stage_end, log_stage_start

log = logging.getLogger("etl.steps.05_trusted_to_curated")

SQL_STATEMENTS = {
    "dim_date": """
        INSERT INTO curated.dim_date (date_key, full_date, year, quarter, month, month_name, week, day, day_name)
        SELECT
            CAST(TO_CHAR(d, 'YYYYMMDD') AS INTEGER),
            d::DATE,
            EXTRACT(YEAR FROM d)::SMALLINT,
            EXTRACT(QUARTER FROM d)::SMALLINT,
            EXTRACT(MONTH FROM d)::SMALLINT,
            TRIM(TO_CHAR(d, 'Month')),
            EXTRACT(WEEK FROM d)::SMALLINT,
            EXTRACT(DAY FROM d)::SMALLINT,
            TRIM(TO_CHAR(d, 'Day'))
        FROM GENERATE_SERIES('2020-01-01'::DATE, '2035-12-31'::DATE, '1 day'::INTERVAL) AS d
        ON CONFLICT (date_key) DO NOTHING
    """,
    "dim_location": """
        INSERT INTO curated.dim_location (location_id, country, region, city, site_name)
        SELECT location_id, country, region, city, site_name
        FROM trusted.primavera_location
        ON CONFLICT (location_id) DO UPDATE SET
            country = EXCLUDED.country,
            region = EXCLUDED.region,
            city = EXCLUDED.city,
            site_name = EXCLUDED.site_name
    """,
    "dim_vendor": """
        INSERT INTO curated.dim_vendor (vendor_id, vendor_name, category, country)
        SELECT vendor_id, vendor_name, category, country
        FROM trusted.proc_vendor
        ON CONFLICT (vendor_id) DO UPDATE SET
            vendor_name = EXCLUDED.vendor_name,
            category = EXCLUDED.category,
            country = EXCLUDED.country
    """,
    "dim_risk": """
        INSERT INTO curated.dim_risk (risk_id, risk_name, risk_category, risk_description)
        SELECT DISTINCT ON (risk_id)
            risk_id, risk_name, risk_category, risk_description
        FROM trusted.primavera_risk
        ORDER BY risk_id
        ON CONFLICT (risk_id) DO UPDATE SET
            risk_name = EXCLUDED.risk_name,
            risk_category = EXCLUDED.risk_category,
            risk_description = EXCLUDED.risk_description
    """,
    "dim_sensor": """
        INSERT INTO curated.dim_sensor (sensor_type, unit)
        SELECT DISTINCT ON (sensor_type) sensor_type, unit
        FROM trusted.scada_readings
        WHERE sensor_type IS NOT NULL
        ON CONFLICT (sensor_type) DO UPDATE SET
            unit = COALESCE(EXCLUDED.unit, curated.dim_sensor.unit)
    """,
    # SCD Type 2: expirar registros cuya data cambió, luego insertar los nuevos/cambiados
    "dim_project_expire": """
        UPDATE curated.dim_project dp
        SET expiration_date = CURRENT_DATE,
            is_current = FALSE
        FROM trusted.primavera_project tp
        LEFT JOIN curated.dim_location dl ON dl.location_id = tp.location_id
        WHERE dp.project_id = tp.project_id
          AND dp.is_current = TRUE
          AND (
              dp.project_name IS DISTINCT FROM tp.project_name
              OR dp.project_type IS DISTINCT FROM tp.project_type
              OR dp.status IS DISTINCT FROM tp.status
              OR dp.budget IS DISTINCT FROM tp.baseline_budget
              OR dp.location_key IS DISTINCT FROM dl.location_key
          )
    """,
    "dim_project_insert": """
        INSERT INTO curated.dim_project (
            project_id, project_name, project_type, location_key,
            start_date, planned_end_date, status, budget,
            effective_date, expiration_date, is_current
        )
        SELECT
            tp.project_id, tp.project_name, tp.project_type, dl.location_key,
            tp.start_date, tp.end_date, tp.status, tp.baseline_budget,
            CURRENT_DATE, '9999-12-31'::DATE, TRUE
        FROM trusted.primavera_project tp
        LEFT JOIN curated.dim_location dl ON dl.location_id = tp.location_id
        WHERE NOT EXISTS (
            SELECT 1 FROM curated.dim_project dp
            WHERE dp.project_id = tp.project_id AND dp.is_current = TRUE
        )
    """,
    "dim_equipment_scada_expire": """
        UPDATE curated.dim_equipment de
        SET expiration_date = CURRENT_DATE,
            is_current = FALSE
        FROM trusted.scada_equipment te
        WHERE de.equipment_id = te.equipment_id
          AND de.is_current = TRUE
          AND (
              de.equipment_name IS DISTINCT FROM te.equipment_name
              OR de.equipment_type IS DISTINCT FROM te.equipment_type
              OR de.manufacturer IS DISTINCT FROM te.manufacturer
              OR de.status IS DISTINCT FROM te.status
          )
    """,
    "dim_equipment_scada_insert": """
        INSERT INTO curated.dim_equipment (
            equipment_id, equipment_name, equipment_type, manufacturer,
            purchase_date, status, effective_date, expiration_date, is_current
        )
        SELECT
            te.equipment_id, te.equipment_name, te.equipment_type, te.manufacturer,
            te.install_date, te.status, CURRENT_DATE, '9999-12-31'::DATE, TRUE
        FROM trusted.scada_equipment te
        WHERE NOT EXISTS (
            SELECT 1 FROM curated.dim_equipment de
            WHERE de.equipment_id = te.equipment_id AND de.is_current = TRUE
        )
    """,
    "dim_equipment_maint_expire": """
        UPDATE curated.dim_equipment de
        SET expiration_date = CURRENT_DATE,
            is_current = FALSE
        FROM trusted.maint_equipment te
        WHERE de.equipment_id = te.equipment_id
          AND de.is_current = TRUE
          AND (
              de.equipment_name IS DISTINCT FROM te.equipment_name
              OR de.equipment_type IS DISTINCT FROM te.equipment_type
              OR de.status IS DISTINCT FROM te.status
          )
    """,
    "dim_equipment_maint_insert": """
        INSERT INTO curated.dim_equipment (
            equipment_id, equipment_name, equipment_type, manufacturer,
            purchase_date, status, effective_date, expiration_date, is_current
        )
        SELECT
            te.equipment_id, te.equipment_name, te.equipment_type, 'OEM',
            te.last_maintenance, te.status, CURRENT_DATE, '9999-12-31'::DATE, TRUE
        FROM trusted.maint_equipment te
        WHERE NOT EXISTS (
            SELECT 1 FROM curated.dim_equipment de
            WHERE de.equipment_id = te.equipment_id AND de.is_current = TRUE
        )
    """,
    "dim_employee_expire": """
        UPDATE curated.dim_employee de
        SET expiration_date = CURRENT_DATE,
            is_current = FALSE
        FROM trusted.hr_employee te
        WHERE de.employee_id = te.employee_id
          AND de.is_current = TRUE
          AND (
              de.full_name IS DISTINCT FROM te.full_name
              OR de.department IS DISTINCT FROM te.department
              OR de.role IS DISTINCT FROM te.position
              OR de.salary IS DISTINCT FROM te.salary
          )
    """,
    "dim_employee_insert": """
        INSERT INTO curated.dim_employee (
            employee_id, full_name, role, department, salary, hire_date,
            effective_date, expiration_date, is_current
        )
        SELECT
            te.employee_id, te.full_name, te.position, te.department, te.salary, te.hire_date,
            CURRENT_DATE, '9999-12-31'::DATE, TRUE
        FROM trusted.hr_employee te
        WHERE NOT EXISTS (
            SELECT 1 FROM curated.dim_employee de
            WHERE de.employee_id = te.employee_id AND de.is_current = TRUE
        )
    """,
    # ---- KIMBALL FACTS (consumidos por dbt, pytest y Power BI) ----
    "fact_cost": """
        INSERT INTO curated.fact_cost (
            date_key, project_key, vendor_key, planned_cost, actual_cost, cost_variance, forecast_cost
        )
        SELECT
            CAST(TO_CHAR(t.transaction_date, 'YYYYMMDD') AS INTEGER) AS date_key,
            dp.project_key,
            dv.vendor_key,
            t.planned_amount,
            t.amount,
            ROUND(t.amount - t.planned_amount, 2),
            GREATEST(t.planned_amount, t.amount)
        FROM trusted.erp_transaction t
        JOIN curated.dim_project dp ON dp.project_id = t.project_id AND dp.is_current = TRUE
        LEFT JOIN curated.dim_vendor dv ON dv.vendor_id = t.vendor_id
        WHERE NOT EXISTS (
            SELECT 1 FROM curated.fact_cost fc
            WHERE fc.date_key = CAST(TO_CHAR(t.transaction_date, 'YYYYMMDD') AS INTEGER)
              AND fc.project_key = dp.project_key
              AND fc.vendor_key IS NOT DISTINCT FROM dv.vendor_key
              AND fc.planned_cost = t.planned_amount
              AND fc.actual_cost = t.amount
        )
    """,
    "fact_schedule": """
        WITH bounds AS (
            SELECT
                MIN(planned_start) + ((MAX(planned_start) - MIN(planned_start)) / 2) AS mid_date
            FROM trusted.primavera_activity
            WHERE planned_start IS NOT NULL
        ),
        sched_agg AS (
            SELECT
                a.project_id,
                a.planned_start AS report_date,
                LEAST(100.00, GREATEST(5.00, ROUND(AVG(
                    CASE
                        WHEN a.actual_start IS NOT NULL THEN
                            GREATEST(5.00, a.pct_complete + (a.actual_start - a.planned_start) * 1.5)
                        WHEN a.planned_start <= b.mid_date THEN 25.00
                        ELSE 5.00
                    END
                ), 2))) AS planned_progress,
                LEAST(100.00, GREATEST(0.00, ROUND(AVG(a.pct_complete), 2))) AS actual_progress
            FROM trusted.primavera_activity a
            CROSS JOIN bounds b
            WHERE a.planned_start IS NOT NULL
            GROUP BY a.project_id, a.planned_start
        )
        INSERT INTO curated.fact_schedule (
            date_key, project_key, planned_progress, actual_progress, schedule_variance, spi
        )
        SELECT
            CAST(TO_CHAR(s.report_date, 'YYYYMMDD') AS INTEGER) AS date_key,
            dp.project_key,
            s.planned_progress,
            s.actual_progress,
            ROUND(s.actual_progress - s.planned_progress, 2),
            ROUND(s.actual_progress / NULLIF(s.planned_progress, 0), 4)
        FROM sched_agg s
        JOIN curated.dim_project dp ON dp.project_id = s.project_id AND dp.is_current = TRUE
        WHERE NOT EXISTS (
            SELECT 1 FROM curated.fact_schedule fs
            WHERE fs.date_key = CAST(TO_CHAR(s.report_date, 'YYYYMMDD') AS INTEGER)
              AND fs.project_key = dp.project_key
        )
    """,
    "fact_maintenance": """
        INSERT INTO curated.fact_maintenance (
            date_key, equipment_key, maintenance_type, downtime_hours, maintenance_cost
        )
        SELECT
            CAST(TO_CHAR(w.created_date, 'YYYYMMDD') AS INTEGER) AS date_key,
            de.equipment_key,
            w.order_type,
            w.downtime_hours,
            w.cost
        FROM trusted.maint_work_order w
        JOIN curated.dim_equipment de ON de.equipment_id = w.equipment_id AND de.is_current = TRUE
        WHERE NOT EXISTS (
            SELECT 1 FROM curated.fact_maintenance fm
            WHERE fm.date_key = CAST(TO_CHAR(w.created_date, 'YYYYMMDD') AS INTEGER)
              AND fm.equipment_key = de.equipment_key
              AND fm.maintenance_type = w.order_type
              AND fm.downtime_hours = w.downtime_hours
              AND fm.maintenance_cost = w.cost
        )
    """,
    "fact_workforce": """
        WITH wf_agg AS (
            SELECT
                a.attendance_date,
                a.employee_id,
                a.project_id,
                SUM(a.hours_worked) AS hours_worked,
                ROUND(AVG(a.productivity_score) * 100, 2) AS productivity_score
            FROM trusted.hr_attendance a
            WHERE a.project_id IS NOT NULL AND a.hours_worked > 0
            GROUP BY a.attendance_date, a.employee_id, a.project_id
        )
        INSERT INTO curated.fact_workforce (
            date_key, employee_key, project_key, hours_worked, productivity_score
        )
        SELECT
            CAST(TO_CHAR(w.attendance_date, 'YYYYMMDD') AS INTEGER) AS date_key,
            de.employee_key,
            dp.project_key,
            w.hours_worked,
            w.productivity_score
        FROM wf_agg w
        JOIN curated.dim_employee de ON de.employee_id = w.employee_id AND de.is_current = TRUE
        JOIN curated.dim_project dp ON dp.project_id = w.project_id AND dp.is_current = TRUE
        WHERE NOT EXISTS (
            SELECT 1 FROM curated.fact_workforce fw
            WHERE fw.date_key = CAST(TO_CHAR(w.attendance_date, 'YYYYMMDD') AS INTEGER)
              AND fw.employee_key = de.employee_key
              AND fw.project_key = dp.project_key
        )
    """,
    "fact_risk": """
        INSERT INTO curated.fact_risk (
            date_key, project_key, risk_key, probability, severity_score,
            impact_cost, impact_days, risk_score
        )
        SELECT
            CAST(TO_CHAR(r.risk_date, 'YYYYMMDD') AS INTEGER) AS date_key,
            dp.project_key,
            dr.risk_key,
            r.probability,
            r.severity_score,
            r.impact_cost,
            r.impact_days,
            ROUND(r.probability * r.severity_score, 2)
        FROM trusted.primavera_risk r
        JOIN curated.dim_project dp ON dp.project_id = r.project_id AND dp.is_current = TRUE
        JOIN curated.dim_risk dr ON dr.risk_id = r.risk_id
        WHERE NOT EXISTS (
            SELECT 1 FROM curated.fact_risk fr
            WHERE fr.date_key = CAST(TO_CHAR(r.risk_date, 'YYYYMMDD') AS INTEGER)
              AND fr.project_key = dp.project_key
              AND fr.risk_key = dr.risk_key
              AND fr.impact_cost = r.impact_cost
        )
    """,
    # ---- OPERATIONAL v4 FACTS ----
    "fact_scada_readings": """
        INSERT INTO curated.fact_scada_readings (
            equipment_key, sensor_key, date_key, reading_timestamp,
            reading_value, quality_flag, batch_id
        )
        SELECT
            de.equipment_key, ds.sensor_key,
            CAST(TO_CHAR(t.reading_timestamp, 'YYYYMMDD') AS INTEGER),
            t.reading_timestamp, t.reading_value, t.quality_flag, t.batch_id
        FROM trusted.scada_readings t
        JOIN curated.dim_equipment de ON de.equipment_id = t.equipment_id AND de.is_current = TRUE
        JOIN curated.dim_sensor ds ON ds.sensor_type = t.sensor_type
        WHERE t.batch_id NOT IN (SELECT DISTINCT batch_id FROM curated.fact_scada_readings)
    """,
    "fact_primavera_activity": """
        INSERT INTO curated.fact_primavera_activity (
            project_key, activity_id, activity_name, wbs_code,
            duration_days, planned_start, planned_finish,
            actual_start, actual_finish, pct_complete, is_milestone, batch_id
        )
        SELECT
            dp.project_key, t.activity_id, t.activity_name, t.wbs_code,
            t.duration_days, t.planned_start, t.planned_finish,
            t.actual_start, t.actual_finish, t.pct_complete, t.is_milestone, t.batch_id
        FROM trusted.primavera_activity t
        JOIN curated.dim_project dp ON dp.project_id = t.project_id AND dp.is_current = TRUE
        ON CONFLICT (activity_id) DO UPDATE SET
            pct_complete = EXCLUDED.pct_complete,
            actual_start = EXCLUDED.actual_start,
            actual_finish = EXCLUDED.actual_finish
    """,
    "fact_erp_transaction": """
        INSERT INTO curated.fact_erp_transaction (
            transaction_id, transaction_type, project_key, vendor_key,
            planned_amount, amount, currency, transaction_date, cost_center, batch_id
        )
        SELECT
            t.transaction_id, t.transaction_type, dp.project_key, dv.vendor_key,
            t.planned_amount, t.amount, t.currency, t.transaction_date, t.cost_center, t.batch_id
        FROM trusted.erp_transaction t
        JOIN curated.dim_project dp ON dp.project_id = t.project_id AND dp.is_current = TRUE
        LEFT JOIN curated.dim_vendor dv ON dv.vendor_id = t.vendor_id
        ON CONFLICT (transaction_id) DO NOTHING
    """,
    "fact_maintenance_order": """
        INSERT INTO curated.fact_maintenance_order (
            equipment_key, work_order_id, order_type, priority,
            status, created_date, completed_date, downtime_hours, cost, batch_id
        )
        SELECT
            de.equipment_key, t.work_order_id, t.order_type, t.priority,
            t.status, t.created_date, t.completed_date, t.downtime_hours, t.cost, t.batch_id
        FROM trusted.maint_work_order t
        JOIN curated.dim_equipment de ON de.equipment_id = t.equipment_id AND de.is_current = TRUE
        ON CONFLICT (work_order_id) DO UPDATE SET
            status = EXCLUDED.status,
            completed_date = EXCLUDED.completed_date
    """,
    "fact_hr_payroll": """
        INSERT INTO curated.fact_hr_payroll (
            payroll_id, employee_key, pay_period, base_salary,
            overtime_hours, overtime_pay, bonus, deductions, net_pay, payment_date, batch_id
        )
        SELECT
            t.payroll_id, de.employee_key, t.pay_period, t.base_salary,
            t.overtime_hours, t.overtime_pay, t.bonus, t.deductions, t.net_pay,
            t.payment_date, t.batch_id
        FROM trusted.hr_payroll t
        JOIN curated.dim_employee de ON de.employee_id = t.employee_id AND de.is_current = TRUE
        ON CONFLICT (payroll_id) DO NOTHING
    """,
    "fact_hr_attendance": """
        INSERT INTO curated.fact_hr_attendance (
            attendance_id, employee_key, project_key, date_key, attendance_date,
            hours_worked, overtime_hours, status, location, batch_id
        )
        SELECT
            t.attendance_id, de.employee_key, dp.project_key,
            CAST(TO_CHAR(t.attendance_date, 'YYYYMMDD') AS INTEGER),
            t.attendance_date, t.hours_worked, t.overtime_hours, t.status, t.location, t.batch_id
        FROM trusted.hr_attendance t
        JOIN curated.dim_employee de ON de.employee_id = t.employee_id AND de.is_current = TRUE
        LEFT JOIN curated.dim_project dp ON dp.project_id = t.project_id AND dp.is_current = TRUE
        ON CONFLICT (attendance_id) DO NOTHING
    """,
    "fact_procurement_delivery": """
        INSERT INTO curated.fact_procurement_delivery (
            delivery_id, contract_id, vendor_key, project_key, material,
            quantity, unit, order_date, expected_date, actual_date, delivery_status, batch_id
        )
        SELECT
            t.delivery_id, t.contract_id, dv.vendor_key, dp.project_key,
            t.material, t.quantity, t.unit, t.order_date, t.expected_date,
            t.actual_date, t.status, t.batch_id
        FROM trusted.proc_delivery t
        JOIN curated.dim_vendor dv ON dv.vendor_id = t.vendor_id
        JOIN curated.dim_project dp ON dp.project_id = t.project_id AND dp.is_current = TRUE
        ON CONFLICT (delivery_id) DO NOTHING
    """,
}


def run(execution_id: uuid.UUID | None = None) -> dict:
    """Paso 5: Trusted → Curated (modelo dimensional Kimball + hechos operacionales)."""
    log.info("=" * 50)
    log.info("STEP 05: TRUSTED → CURATED")
    log.info("=" * 50)
    started = time.time()
    exec_id = execution_id or uuid.uuid4()
    log_stage_start(exec_id, "engineering_platform", "trusted_to_curated")

    import psycopg2
    from etl.config.database import config

    counts: dict[str, int] = {}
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
                    raise
        conn.commit()
        elapsed = time.time() - started
        total = sum(counts.values())
        log_stage_end(exec_id, "SUCCESS", elapsed, records_processed=total, records_inserted=total)
        log.info("Step 05 completed: %d total records in %.2fs", total, elapsed)
        return counts
    except Exception as e:
        conn.rollback()
        elapsed = time.time() - started
        log_stage_end(exec_id, "FAILED", elapsed, error_message=str(e))
        raise
    finally:
        conn.close()
