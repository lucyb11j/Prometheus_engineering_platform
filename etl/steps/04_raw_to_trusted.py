import logging
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from etl.audit import log_stage_end, log_stage_start

log = logging.getLogger("etl.steps.04_raw_to_trusted")

REJECT_SQL_STATEMENTS = {
    "primavera_project": """
        INSERT INTO audit.rejected_records (execution_id, source_table, record_id, rejection_reason, record_data)
        SELECT %s, 'raw.primavera_projects', project_id,
               'Invalid budget, dates, or null key',
               to_jsonb(r)
        FROM raw.primavera_projects r
        WHERE project_id IS NULL OR project_name IS NULL
           OR baseline_budget IS NULL OR baseline_budget <= 0
           OR start_date IS NULL OR end_date IS NULL OR end_date < start_date
    """,
    "erp_transaction": """
        INSERT INTO audit.rejected_records (execution_id, source_table, record_id, rejection_reason, record_data)
        SELECT %s, 'raw.erp_transactions', transaction_id,
               'Invalid amount or null key',
               to_jsonb(r)
        FROM raw.erp_transactions r
        WHERE transaction_id IS NULL OR project_id IS NULL
           OR amount IS NULL OR amount <= 0
           OR planned_amount IS NULL OR planned_amount <= 0
    """,
    "maint_work_order": """
        INSERT INTO audit.rejected_records (execution_id, source_table, record_id, rejection_reason, record_data)
        SELECT %s, 'raw.maintenance_orders', work_order_id,
               'Non-positive downtime/cost or null key',
               to_jsonb(r)
        FROM raw.maintenance_orders r
        WHERE work_order_id IS NULL OR equipment_id IS NULL
           OR downtime_hours IS NULL OR downtime_hours <= 0
           OR cost IS NULL OR cost <= 0
    """,
    "primavera_risk": """
        INSERT INTO audit.rejected_records (execution_id, source_table, record_id, rejection_reason, record_data)
        SELECT %s, 'raw.primavera_risks', risk_event_id,
               'Invalid probability/severity or null key',
               to_jsonb(r)
        FROM raw.primavera_risks r
        WHERE risk_event_id IS NULL OR project_id IS NULL OR risk_id IS NULL
           OR probability IS NULL OR probability < 0 OR probability > 1
           OR severity_score IS NULL OR severity_score < 1 OR severity_score > 10
    """,
}

SQL_STATEMENTS = {
    "scada_equipment": """
        INSERT INTO trusted.scada_equipment (
            equipment_id, equipment_name, equipment_type, location,
            manufacturer, install_date, status, batch_id
        )
        SELECT DISTINCT ON (equipment_id)
            equipment_id,
            COALESCE(equipment_name, equipment_id),
            COALESCE(equipment_type, 'SENSOR'),
            location,
            COALESCE(manufacturer, 'Unknown'),
            install_date,
            COALESCE(status, 'ONLINE'),
            batch_id
        FROM raw.scada_equipment
        WHERE equipment_id IS NOT NULL
        ORDER BY equipment_id, load_date DESC
        ON CONFLICT (equipment_id) DO UPDATE SET
            equipment_name = EXCLUDED.equipment_name,
            equipment_type = EXCLUDED.equipment_type,
            location = EXCLUDED.location,
            manufacturer = EXCLUDED.manufacturer,
            status = EXCLUDED.status,
            batch_id = EXCLUDED.batch_id,
            updated_at = NOW()
    """,
    "scada_readings": """
        INSERT INTO trusted.scada_readings (
            equipment_id, sensor_type, reading_value, unit,
            reading_timestamp, quality_flag, location, batch_id
        )
        SELECT DISTINCT ON (r.equipment_id, r.sensor_type, r.reading_timestamp)
            r.equipment_id,
            r.sensor_type,
            r.reading_value,
            r.unit,
            r.reading_timestamp,
            COALESCE(r.quality_flag, FALSE),
            r.location,
            r.batch_id
        FROM raw.scada_readings r
        JOIN trusted.scada_equipment se ON se.equipment_id = r.equipment_id
        WHERE r.reading_value IS NOT NULL
          AND r.sensor_type IS NOT NULL
          AND r.reading_timestamp IS NOT NULL
          AND r.batch_id NOT IN (SELECT DISTINCT batch_id FROM trusted.scada_readings)
        ORDER BY r.equipment_id, r.sensor_type, r.reading_timestamp, r.load_date DESC
        ON CONFLICT (equipment_id, sensor_type, reading_timestamp) DO NOTHING
    """,
    "scada_alerts": """
        INSERT INTO trusted.scada_alerts (
            alert_id, equipment_id, sensor_type, alert_type,
            threshold, current_value, unit, alert_timestamp, severity, batch_id
        )
        SELECT DISTINCT ON (alert_id)
            alert_id, equipment_id, COALESCE(sensor_type, 'unknown'),
            COALESCE(alert_type, 'ALERT'), threshold, current_value, unit,
            alert_timestamp, COALESCE(severity, 'MEDIUM'), batch_id
        FROM raw.scada_alerts
        WHERE alert_id IS NOT NULL AND equipment_id IS NOT NULL
        ORDER BY alert_id, load_date DESC
        ON CONFLICT (alert_id) DO UPDATE SET
            severity = EXCLUDED.severity,
            current_value = EXCLUDED.current_value,
            batch_id = EXCLUDED.batch_id
    """,
    "primavera_location": """
        INSERT INTO trusted.primavera_location (
            location_id, country, region, city, site_name, batch_id
        )
        SELECT DISTINCT ON (location_id)
            location_id, country, region, city, site_name, batch_id
        FROM raw.primavera_locations
        WHERE location_id IS NOT NULL AND country IS NOT NULL
        ORDER BY location_id, load_date DESC
        ON CONFLICT (location_id) DO UPDATE SET
            country = EXCLUDED.country,
            region = EXCLUDED.region,
            city = EXCLUDED.city,
            site_name = EXCLUDED.site_name,
            batch_id = EXCLUDED.batch_id
    """,
    "primavera_project": """
        INSERT INTO trusted.primavera_project (
            project_id, project_name, project_type, location_id, start_date,
            end_date, baseline_budget, status, percent_complete, batch_id
        )
        SELECT DISTINCT ON (project_id)
            project_id,
            project_name,
            COALESCE(project_type, 'Infrastructure'),
            location_id,
            start_date,
            end_date,
            baseline_budget,
            COALESCE(status, 'Active'),
            LEAST(100, GREATEST(0, COALESCE(percent_complete, 0))),
            batch_id
        FROM raw.primavera_projects
        WHERE project_id IS NOT NULL
          AND project_name IS NOT NULL
          AND baseline_budget > 0
          AND start_date IS NOT NULL
          AND end_date IS NOT NULL
          AND end_date >= start_date
        ORDER BY project_id, load_date DESC
        ON CONFLICT (project_id) DO UPDATE SET
            project_name = EXCLUDED.project_name,
            project_type = EXCLUDED.project_type,
            location_id = EXCLUDED.location_id,
            start_date = EXCLUDED.start_date,
            end_date = EXCLUDED.end_date,
            baseline_budget = EXCLUDED.baseline_budget,
            status = EXCLUDED.status,
            percent_complete = EXCLUDED.percent_complete,
            batch_id = EXCLUDED.batch_id
    """,
    "primavera_activity": """
        INSERT INTO trusted.primavera_activity (
            activity_id, project_id, activity_name, wbs_code,
            duration_days, planned_start, planned_finish,
            actual_start, actual_finish, pct_complete,
            predecessor_ids, is_milestone, batch_id
        )
        SELECT DISTINCT ON (a.activity_id)
            a.activity_id, a.project_id, COALESCE(a.activity_name, a.activity_id),
            a.wbs_code, GREATEST(0, COALESCE(a.duration_days, 0)),
            a.planned_start, a.planned_finish, a.actual_start, a.actual_finish,
            LEAST(100, GREATEST(0, COALESCE(a.pct_complete, 0))),
            a.predecessor_ids, COALESCE(a.is_milestone, FALSE), a.batch_id
        FROM raw.primavera_activities a
        JOIN trusted.primavera_project p ON p.project_id = a.project_id
        WHERE a.activity_id IS NOT NULL
        ORDER BY a.activity_id, a.load_date DESC
        ON CONFLICT (activity_id) DO UPDATE SET
            pct_complete = EXCLUDED.pct_complete,
            actual_start = EXCLUDED.actual_start,
            actual_finish = EXCLUDED.actual_finish,
            batch_id = EXCLUDED.batch_id
    """,
    "primavera_risk": """
        INSERT INTO trusted.primavera_risk (
            risk_event_id, risk_id, risk_name, risk_category, risk_description,
            project_id, probability, severity_score, impact_cost, impact_days,
            risk_date, batch_id
        )
        SELECT DISTINCT ON (r.risk_event_id)
            r.risk_event_id, r.risk_id, COALESCE(r.risk_name, r.risk_id),
            COALESCE(r.risk_category, 'Operational'), r.risk_description,
            r.project_id, r.probability, r.severity_score,
            GREATEST(0, COALESCE(r.impact_cost, 0)),
            GREATEST(0, COALESCE(r.impact_days, 0)),
            r.risk_date, r.batch_id
        FROM raw.primavera_risks r
        JOIN trusted.primavera_project p ON p.project_id = r.project_id
        WHERE r.risk_event_id IS NOT NULL
          AND r.risk_id IS NOT NULL
          AND r.probability BETWEEN 0 AND 1
          AND r.severity_score BETWEEN 1 AND 10
          AND r.risk_date IS NOT NULL
        ORDER BY r.risk_event_id, r.load_date DESC
        ON CONFLICT (risk_event_id) DO NOTHING
    """,
    "proc_vendor": """
        INSERT INTO trusted.proc_vendor (
            vendor_id, vendor_name, category, country, batch_id
        )
        SELECT DISTINCT ON (vendor_id)
            vendor_id, vendor_name, category, country, batch_id
        FROM raw.procurement_vendors
        WHERE vendor_id IS NOT NULL
          AND vendor_name IS NOT NULL
          AND category IS NOT NULL
          AND country IS NOT NULL
        ORDER BY vendor_id, load_date DESC
        ON CONFLICT (vendor_id) DO UPDATE SET
            vendor_name = EXCLUDED.vendor_name,
            category = EXCLUDED.category,
            country = EXCLUDED.country,
            batch_id = EXCLUDED.batch_id
    """,
    "erp_transaction": """
        INSERT INTO trusted.erp_transaction (
            transaction_id, transaction_type, project_id, vendor_id,
            planned_amount, amount, currency, transaction_date,
            cost_center, description, status, batch_id
        )
        SELECT DISTINCT ON (transaction_id)
            transaction_id, transaction_type, project_id, vendor_id,
            planned_amount, amount, COALESCE(currency, 'USD'),
            transaction_date, cost_center, description, status, batch_id
        FROM raw.erp_transactions
        WHERE transaction_id IS NOT NULL
          AND project_id IS NOT NULL
          AND amount > 0
          AND planned_amount > 0
          AND transaction_date IS NOT NULL
        ORDER BY transaction_id, load_date DESC
        ON CONFLICT (transaction_id) DO NOTHING
    """,
    "erp_purchase_order": """
        INSERT INTO trusted.erp_purchase_order (
            po_id, vendor_id, project_id, order_date, expected_delivery,
            actual_delivery, total_amount, currency, status, items_count, batch_id
        )
        SELECT DISTINCT ON (po_id)
            po_id, vendor_id, project_id, order_date, expected_delivery,
            actual_delivery, total_amount, COALESCE(currency, 'USD'),
            COALESCE(status, 'OPEN'), items_count, batch_id
        FROM raw.erp_purchase_orders
        WHERE po_id IS NOT NULL AND total_amount > 0 AND order_date IS NOT NULL
        ORDER BY po_id, load_date DESC
        ON CONFLICT (po_id) DO NOTHING
    """,
    "maint_equipment": """
        INSERT INTO trusted.maint_equipment (
            equipment_id, equipment_name, equipment_type, location,
            status, hours_operated, last_maintenance, next_scheduled, batch_id
        )
        SELECT DISTINCT ON (equipment_id)
            equipment_id, equipment_name, equipment_type, location,
            COALESCE(status, 'OPERATIONAL'), hours_operated,
            last_maintenance, next_scheduled, batch_id
        FROM raw.maintenance_equipment
        WHERE equipment_id IS NOT NULL AND equipment_name IS NOT NULL
        ORDER BY equipment_id, load_date DESC
        ON CONFLICT (equipment_id) DO UPDATE SET
            status = EXCLUDED.status,
            hours_operated = EXCLUDED.hours_operated,
            last_maintenance = EXCLUDED.last_maintenance,
            next_scheduled = EXCLUDED.next_scheduled,
            batch_id = EXCLUDED.batch_id
    """,
    "maint_work_order": """
        INSERT INTO trusted.maint_work_order (
            work_order_id, equipment_id, order_type, priority,
            status, created_date, completed_date, downtime_hours,
            cost, description, batch_id
        )
        SELECT DISTINCT ON (w.work_order_id)
            w.work_order_id, w.equipment_id, INITCAP(COALESCE(w.order_type, 'Corrective')),
            COALESCE(w.priority, 'MEDIUM'), COALESCE(w.status, 'OPEN'),
            w.created_date, w.completed_date, w.downtime_hours,
            w.cost, w.description, w.batch_id
        FROM raw.maintenance_orders w
        JOIN trusted.maint_equipment me ON me.equipment_id = w.equipment_id
        WHERE w.work_order_id IS NOT NULL
          AND w.created_date IS NOT NULL
          AND w.downtime_hours > 0
          AND w.cost > 0
        ORDER BY w.work_order_id, w.load_date DESC
        ON CONFLICT (work_order_id) DO UPDATE SET
            status = EXCLUDED.status,
            completed_date = EXCLUDED.completed_date,
            batch_id = EXCLUDED.batch_id
    """,
    "hr_employee": """
        INSERT INTO trusted.hr_employee (
            employee_id, full_name, department, position,
            hire_date, salary, employment_type, status, location, batch_id
        )
        SELECT DISTINCT ON (employee_id)
            employee_id, full_name, COALESCE(department, 'General'),
            COALESCE(position, 'Staff'), hire_date,
            GREATEST(0, COALESCE(salary, 0)),
            COALESCE(employment_type, 'FULL_TIME'),
            COALESCE(status, 'ACTIVE'), location, batch_id
        FROM raw.hr_employees
        WHERE employee_id IS NOT NULL AND full_name IS NOT NULL
        ORDER BY employee_id, load_date DESC
        ON CONFLICT (employee_id) DO UPDATE SET
            department = EXCLUDED.department,
            position = EXCLUDED.position,
            salary = EXCLUDED.salary,
            status = EXCLUDED.status,
            batch_id = EXCLUDED.batch_id
    """,
    "hr_payroll": """
        INSERT INTO trusted.hr_payroll (
            payroll_id, employee_id, pay_period, base_salary,
            overtime_hours, overtime_pay, bonus, deductions, net_pay,
            payment_date, batch_id
        )
        SELECT DISTINCT ON (p.payroll_id)
            p.payroll_id, p.employee_id, p.pay_period,
            GREATEST(0, COALESCE(p.base_salary, 0)),
            GREATEST(0, COALESCE(p.overtime_hours, 0)),
            GREATEST(0, COALESCE(p.overtime_pay, 0)),
            GREATEST(0, COALESCE(p.bonus, 0)),
            GREATEST(0, COALESCE(p.deductions, 0)),
            GREATEST(0, COALESCE(p.net_pay, 0)),
            p.payment_date, p.batch_id
        FROM raw.hr_payroll p
        JOIN trusted.hr_employee e ON e.employee_id = p.employee_id
        WHERE p.payroll_id IS NOT NULL AND p.payment_date IS NOT NULL
        ORDER BY p.payroll_id, p.load_date DESC
        ON CONFLICT (payroll_id) DO NOTHING
    """,
    "hr_attendance": """
        INSERT INTO trusted.hr_attendance (
            attendance_id, employee_id, project_id, attendance_date,
            hours_worked, overtime_hours, productivity_score, status,
            check_in, check_out, location, batch_id
        )
        SELECT DISTINCT ON (a.attendance_id)
            a.attendance_id, a.employee_id, a.project_id, a.attendance_date,
            LEAST(24, GREATEST(0, COALESCE(a.hours_worked, 0))),
            GREATEST(0, COALESCE(a.overtime_hours, 0)),
            LEAST(1, GREATEST(0, COALESCE(a.productivity_score, 0.85))),
            COALESCE(a.status, 'PRESENT'), a.check_in, a.check_out,
            a.location, a.batch_id
        FROM raw.hr_attendance a
        JOIN trusted.hr_employee e ON e.employee_id = a.employee_id
        WHERE a.attendance_id IS NOT NULL AND a.attendance_date IS NOT NULL
        ORDER BY a.attendance_id, a.load_date DESC
        ON CONFLICT (attendance_id) DO NOTHING
    """,
    "proc_contract": """
        INSERT INTO trusted.proc_contract (
            contract_id, vendor_id, project_id, contract_type,
            total_amount, paid_amount, start_date, end_date,
            status, description, payment_terms, batch_id
        )
        SELECT DISTINCT ON (contract_id)
            contract_id, vendor_id, project_id, COALESCE(contract_type, 'FIXED_PRICE'),
            total_amount, GREATEST(0, COALESCE(paid_amount, 0)),
            start_date, end_date, COALESCE(status, 'ACTIVE'),
            description, payment_terms, batch_id
        FROM raw.procurement_contracts
        WHERE contract_id IS NOT NULL
          AND total_amount > 0
          AND start_date IS NOT NULL
          AND end_date IS NOT NULL
        ORDER BY contract_id, load_date DESC
        ON CONFLICT (contract_id) DO NOTHING
    """,
    "proc_delivery": """
        INSERT INTO trusted.proc_delivery (
            delivery_id, contract_id, vendor_id, project_id,
            material, quantity, unit, order_date, expected_date,
            actual_date, status, inspection_status, batch_id
        )
        SELECT DISTINCT ON (d.delivery_id)
            d.delivery_id, d.contract_id, d.vendor_id, d.project_id,
            COALESCE(d.material, 'Material'), d.quantity, COALESCE(d.unit, 'units'),
            d.order_date, d.expected_date, d.actual_date,
            COALESCE(d.status, 'PENDING'), d.inspection_status, d.batch_id
        FROM raw.procurement_deliveries d
        JOIN trusted.proc_contract c ON c.contract_id = d.contract_id
        WHERE d.delivery_id IS NOT NULL AND d.quantity > 0 AND d.order_date IS NOT NULL
        ORDER BY d.delivery_id, d.load_date DESC
        ON CONFLICT (delivery_id) DO NOTHING
    """,
}


def run(execution_id: uuid.UUID | None = None) -> dict:
    """Paso 4: Raw → Trusted (validación de negocio, deduplicación, integridad y rechazos)."""
    log.info("=" * 50)
    log.info("STEP 04: RAW → TRUSTED")
    log.info("=" * 50)
    started = time.time()
    exec_id = execution_id or uuid.uuid4()
    log_stage_start(exec_id, "engineering_platform", "raw_to_trusted")

    import psycopg2
    from etl.config.database import config

    counts: dict[str, int] = {}
    rejected_count = 0
    conn = psycopg2.connect(config.DB.dsn)
    try:
        with conn.cursor() as cur:
            # Registrar registros rechazados en audit.rejected_records
            for name, rsql in REJECT_SQL_STATEMENTS.items():
                cur.execute(rsql, (str(exec_id),))
                if cur.rowcount > 0:
                    rejected_count += cur.rowcount
                    log.info("  rejected (%s): %d rows", name, cur.rowcount)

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
        log_stage_end(
            exec_id, "SUCCESS", elapsed,
            records_processed=total + rejected_count,
            records_inserted=total,
            records_rejected=rejected_count,
        )
        log.info("Step 04 completed: %d total records (%d rejected) in %.2fs", total, rejected_count, elapsed)
        return counts
    except Exception as e:
        conn.rollback()
        elapsed = time.time() - started
        log_stage_end(exec_id, "FAILED", elapsed, error_message=str(e))
        raise
    finally:
        conn.close()
