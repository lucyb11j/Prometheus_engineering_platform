import logging
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from etl.audit import log_stage_end, log_stage_start

log = logging.getLogger("etl.steps.02_staging_to_raw")

NUM_RE = r"^-?\d+(\.\d+)?$"
POS_NUM_RE = r"^\d+(\.\d+)?$"
INT_RE = r"^-?\d+$"
DATE_RE = r"^\d{4}-\d{2}-\d{2}"

SQL_STATEMENTS = {
    "scada_readings": f"""
        INSERT INTO raw.scada_readings (
            equipment_id, sensor_type, reading_value, unit,
            reading_timestamp, quality_flag, location,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            equipment_id, sensor_type,
            CASE WHEN reading_value ~ '{NUM_RE}' THEN reading_value::NUMERIC END,
            unit,
            CASE WHEN reading_timestamp ~ '{DATE_RE}' THEN reading_timestamp::TIMESTAMP END,
            CASE WHEN UPPER(COALESCE(quality_flag, '')) IN ('GOOD', 'TRUE', '1') THEN TRUE ELSE FALSE END,
            location,
            batch_id::UUID, source_system, source_endpoint, NOW(), record_hash
        FROM staging.scada_readings
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.scada_readings)
    """,
    "scada_equipment": f"""
        INSERT INTO raw.scada_equipment (
            equipment_id, equipment_name, equipment_type, location,
            manufacturer, install_date, status,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            equipment_id, equipment_name, equipment_type, location,
            manufacturer,
            CASE WHEN install_date ~ '{DATE_RE}' THEN install_date::DATE END,
            status,
            batch_id::UUID, source_system, source_endpoint, NOW(), record_hash
        FROM staging.scada_equipment
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.scada_equipment)
    """,
    "scada_alerts": f"""
        INSERT INTO raw.scada_alerts (
            alert_id, equipment_id, sensor_type, alert_type,
            threshold, current_value, unit, alert_timestamp, severity,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            alert_id, equipment_id, sensor_type, alert_type,
            CASE WHEN threshold ~ '{NUM_RE}' THEN threshold::NUMERIC END,
            CASE WHEN current_value ~ '{NUM_RE}' THEN current_value::NUMERIC END,
            unit,
            CASE WHEN timestamp ~ '{DATE_RE}' THEN timestamp::TIMESTAMP END,
            severity,
            batch_id::UUID, source_system, source_endpoint, NOW(), record_hash
        FROM staging.scada_alerts
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.scada_alerts)
    """,
    "primavera_locations": """
        INSERT INTO raw.primavera_locations (
            location_id, country, region, city, site_name,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            location_id, country, region, city, site_name,
            batch_id::UUID, source_system, source_endpoint, NOW(), record_hash
        FROM staging.primavera_locations
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.primavera_locations)
    """,
    "primavera_projects": f"""
        INSERT INTO raw.primavera_projects (
            project_id, project_name, project_type, location_id,
            start_date, end_date, baseline_budget, status, percent_complete,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            project_id, project_name, project_type, location_id,
            CASE WHEN start_date ~ '{DATE_RE}' THEN start_date::DATE END,
            CASE WHEN end_date ~ '{DATE_RE}' THEN end_date::DATE END,
            CASE WHEN baseline_budget ~ '{NUM_RE}' THEN baseline_budget::NUMERIC END,
            status,
            CASE WHEN percent_complete ~ '{POS_NUM_RE}' THEN percent_complete::NUMERIC END,
            batch_id::UUID, source_system, source_endpoint, NOW(), record_hash
        FROM staging.primavera_projects
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.primavera_projects)
    """,
    "primavera_activities": f"""
        INSERT INTO raw.primavera_activities (
            project_id, activity_id, activity_name, wbs_code,
            duration_days, planned_start, planned_finish,
            actual_start, actual_finish, pct_complete,
            predecessor_ids, is_milestone,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            project_id, activity_id, activity_name, wbs_code,
            CASE WHEN duration_days ~ '{POS_NUM_RE}' THEN duration_days::NUMERIC END,
            CASE WHEN planned_start ~ '{DATE_RE}' THEN planned_start::DATE END,
            CASE WHEN planned_finish ~ '{DATE_RE}' THEN planned_finish::DATE END,
            CASE WHEN actual_start ~ '{DATE_RE}' THEN actual_start::DATE END,
            CASE WHEN actual_finish ~ '{DATE_RE}' THEN actual_finish::DATE END,
            CASE WHEN pct_complete ~ '{POS_NUM_RE}' THEN pct_complete::NUMERIC END,
            predecessor_ids,
            CASE WHEN UPPER(COALESCE(is_milestone, '')) IN ('TRUE', '1') THEN TRUE ELSE FALSE END,
            batch_id::UUID, source_system, source_endpoint, NOW(), record_hash
        FROM staging.primavera_activities
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.primavera_activities)
    """,
    "primavera_risks": f"""
        INSERT INTO raw.primavera_risks (
            risk_event_id, risk_id, risk_name, risk_category, risk_description,
            project_id, probability, severity_score, impact_cost, impact_days, risk_date,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            risk_event_id, risk_id, risk_name, risk_category, risk_description,
            project_id,
            CASE WHEN probability ~ '{NUM_RE}' THEN probability::NUMERIC END,
            CASE WHEN severity_score ~ '{INT_RE}' THEN severity_score::INTEGER END,
            CASE WHEN impact_cost ~ '{NUM_RE}' THEN impact_cost::NUMERIC END,
            CASE WHEN impact_days ~ '{INT_RE}' THEN impact_days::INTEGER END,
            CASE WHEN risk_date ~ '{DATE_RE}' THEN risk_date::DATE END,
            batch_id::UUID, source_system, source_endpoint, NOW(), record_hash
        FROM staging.primavera_risks
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.primavera_risks)
    """,
    "erp_transactions": f"""
        INSERT INTO raw.erp_transactions (
            transaction_id, transaction_type, project_id, vendor_id,
            planned_amount, amount, currency, transaction_date, cost_center, description, status,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            transaction_id, transaction_type, project_id, vendor_id,
            CASE WHEN planned_amount ~ '{NUM_RE}' THEN planned_amount::NUMERIC END,
            CASE WHEN amount ~ '{NUM_RE}' THEN amount::NUMERIC END,
            currency,
            CASE WHEN transaction_date ~ '{DATE_RE}' THEN transaction_date::DATE END,
            cost_center, description, status,
            batch_id::UUID, source_system, source_endpoint, NOW(), record_hash
        FROM staging.erp_transactions
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.erp_transactions)
    """,
    "erp_purchase_orders": f"""
        INSERT INTO raw.erp_purchase_orders (
            po_id, vendor_id, project_id, order_date, expected_delivery, actual_delivery,
            total_amount, currency, status, items_count,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            po_id, vendor_id, project_id,
            CASE WHEN order_date ~ '{DATE_RE}' THEN order_date::DATE END,
            CASE WHEN expected_delivery ~ '{DATE_RE}' THEN expected_delivery::DATE END,
            CASE WHEN actual_delivery ~ '{DATE_RE}' THEN actual_delivery::DATE END,
            CASE WHEN total_amount ~ '{NUM_RE}' THEN total_amount::NUMERIC END,
            currency, status,
            CASE WHEN items_count ~ '{INT_RE}' THEN items_count::INTEGER END,
            batch_id::UUID, source_system, source_endpoint, NOW(), record_hash
        FROM staging.erp_purchase_orders
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.erp_purchase_orders)
    """,
    "maintenance_orders": f"""
        INSERT INTO raw.maintenance_orders (
            equipment_id, work_order_id, order_type, priority,
            status, created_date, completed_date, downtime_hours,
            cost, description,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            equipment_id, work_order_id, order_type, priority, status,
            CASE WHEN created_date ~ '{DATE_RE}' THEN created_date::DATE END,
            CASE WHEN completed_date ~ '{DATE_RE}' THEN completed_date::DATE END,
            CASE WHEN downtime_hours ~ '{POS_NUM_RE}' THEN downtime_hours::NUMERIC END,
            CASE WHEN cost ~ '{NUM_RE}' THEN cost::NUMERIC END,
            description,
            batch_id::UUID, source_system, source_endpoint, NOW(), record_hash
        FROM staging.maintenance_orders
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.maintenance_orders)
    """,
    "maintenance_equipment": f"""
        INSERT INTO raw.maintenance_equipment (
            equipment_id, equipment_name, equipment_type, location, status,
            hours_operated, last_maintenance, next_scheduled,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            equipment_id, equipment_name, equipment_type, location, status,
            CASE WHEN hours_operated ~ '{POS_NUM_RE}' THEN hours_operated::NUMERIC END,
            CASE WHEN last_maintenance ~ '{DATE_RE}' THEN last_maintenance::DATE END,
            CASE WHEN next_scheduled ~ '{DATE_RE}' THEN next_scheduled::DATE END,
            batch_id::UUID, source_system, source_endpoint, NOW(), record_hash
        FROM staging.maintenance_equipment
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.maintenance_equipment)
    """,
    "hr_employees": f"""
        INSERT INTO raw.hr_employees (
            employee_id, full_name, department, position,
            hire_date, salary, employment_type, status, location,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            employee_id, full_name, department, position,
            CASE WHEN hire_date ~ '{DATE_RE}' THEN hire_date::DATE END,
            CASE WHEN salary ~ '{NUM_RE}' THEN salary::NUMERIC END,
            employment_type, status, location,
            batch_id::UUID, source_system, source_endpoint, NOW(), record_hash
        FROM staging.hr_employees
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.hr_employees)
    """,
    "hr_payroll": f"""
        INSERT INTO raw.hr_payroll (
            payroll_id, employee_id, pay_period, base_salary,
            overtime_hours, overtime_pay, bonus, deductions, net_pay, payment_date,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            payroll_id, employee_id, pay_period,
            CASE WHEN base_salary ~ '{NUM_RE}' THEN base_salary::NUMERIC END,
            CASE WHEN overtime_hours ~ '{POS_NUM_RE}' THEN overtime_hours::NUMERIC END,
            CASE WHEN overtime_pay ~ '{NUM_RE}' THEN overtime_pay::NUMERIC END,
            CASE WHEN bonus ~ '{NUM_RE}' THEN bonus::NUMERIC END,
            CASE WHEN deductions ~ '{NUM_RE}' THEN deductions::NUMERIC END,
            CASE WHEN net_pay ~ '{NUM_RE}' THEN net_pay::NUMERIC END,
            CASE WHEN payment_date ~ '{DATE_RE}' THEN payment_date::DATE END,
            batch_id::UUID, source_system, source_endpoint, NOW(), record_hash
        FROM staging.hr_payroll
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.hr_payroll)
    """,
    "hr_attendance": f"""
        INSERT INTO raw.hr_attendance (
            attendance_id, employee_id, project_id, attendance_date,
            hours_worked, overtime_hours, productivity_score, status,
            check_in, check_out, location,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            attendance_id, employee_id, project_id,
            CASE WHEN attendance_date ~ '{DATE_RE}' THEN attendance_date::DATE END,
            CASE WHEN hours_worked ~ '{POS_NUM_RE}' THEN hours_worked::NUMERIC END,
            CASE WHEN overtime_hours ~ '{POS_NUM_RE}' THEN overtime_hours::NUMERIC END,
            CASE WHEN productivity_score ~ '{POS_NUM_RE}' THEN productivity_score::NUMERIC END,
            status, check_in, check_out, location,
            batch_id::UUID, source_system, source_endpoint, NOW(), record_hash
        FROM staging.hr_attendance
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.hr_attendance)
    """,
    "procurement_vendors": """
        INSERT INTO raw.procurement_vendors (
            vendor_id, vendor_name, category, country,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            vendor_id, vendor_name, category, country,
            batch_id::UUID, source_system, source_endpoint, NOW(), record_hash
        FROM staging.procurement_vendors
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.procurement_vendors)
    """,
    "procurement_contracts": f"""
        INSERT INTO raw.procurement_contracts (
            contract_id, vendor_id, project_id, contract_type,
            total_amount, paid_amount, start_date, end_date, status, description, payment_terms,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            contract_id, vendor_id, project_id, contract_type,
            CASE WHEN total_amount ~ '{NUM_RE}' THEN total_amount::NUMERIC END,
            CASE WHEN paid_amount ~ '{NUM_RE}' THEN paid_amount::NUMERIC END,
            CASE WHEN start_date ~ '{DATE_RE}' THEN start_date::DATE END,
            CASE WHEN end_date ~ '{DATE_RE}' THEN end_date::DATE END,
            status, description, payment_terms,
            batch_id::UUID, source_system, source_endpoint, NOW(), record_hash
        FROM staging.procurement_contracts
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.procurement_contracts)
    """,
    "procurement_tenders": f"""
        INSERT INTO raw.procurement_tenders (
            tender_id, project_id, tender_name, open_date, close_date, award_date,
            status, estimated_value, bidders_count, awarded_vendor,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            tender_id, project_id, tender_name,
            CASE WHEN open_date ~ '{DATE_RE}' THEN open_date::DATE END,
            CASE WHEN close_date ~ '{DATE_RE}' THEN close_date::DATE END,
            CASE WHEN award_date ~ '{DATE_RE}' THEN award_date::DATE END,
            status,
            CASE WHEN estimated_value ~ '{NUM_RE}' THEN estimated_value::NUMERIC END,
            CASE WHEN bidders_count ~ '{INT_RE}' THEN bidders_count::INTEGER END,
            awarded_vendor,
            batch_id::UUID, source_system, source_endpoint, NOW(), record_hash
        FROM staging.procurement_tenders
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.procurement_tenders)
    """,
    "procurement_deliveries": f"""
        INSERT INTO raw.procurement_deliveries (
            delivery_id, contract_id, vendor_id, project_id,
            material, quantity, unit, order_date, expected_date,
            actual_date, status, inspection_status,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            delivery_id, contract_id, vendor_id, project_id,
            material,
            CASE WHEN quantity ~ '{POS_NUM_RE}' THEN quantity::NUMERIC END,
            unit,
            CASE WHEN order_date ~ '{DATE_RE}' THEN order_date::DATE END,
            CASE WHEN expected_date ~ '{DATE_RE}' THEN expected_date::DATE END,
            CASE WHEN actual_date ~ '{DATE_RE}' THEN actual_date::DATE END,
            status, inspection_status,
            batch_id::UUID, source_system, source_endpoint, NOW(), record_hash
        FROM staging.procurement_deliveries
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.procurement_deliveries)
    """,
}


def run(execution_id: uuid.UUID | None = None) -> dict:
    """Paso 2: Staging → Raw (conversión de tipos TEXT → tipado + metadata)."""
    log.info("=" * 50)
    log.info("STEP 02: STAGING → RAW")
    log.info("=" * 50)
    started = time.time()
    exec_id = execution_id or uuid.uuid4()
    log_stage_start(exec_id, "engineering_platform", "staging_to_raw")

    import psycopg2
    from etl.config.database import config

    counts: dict[str, int] = {}
    conn = psycopg2.connect(config.DB.dsn)
    try:
        with conn.cursor() as cur:
            for entity, sql in SQL_STATEMENTS.items():
                cur.execute(sql)
                count = cur.rowcount
                counts[entity] = count
                log.info("  %s → raw: %d records", entity, count)
        conn.commit()
        elapsed = time.time() - started
        total = sum(counts.values())
        log_stage_end(exec_id, "SUCCESS", elapsed, records_processed=total, records_inserted=total)
        log.info("Step 02 completed: %d total records in %.2fs", total, elapsed)
        return counts
    except Exception as e:
        conn.rollback()
        elapsed = time.time() - started
        log_stage_end(exec_id, "FAILED", elapsed, error_message=str(e))
        raise
    finally:
        conn.close()
