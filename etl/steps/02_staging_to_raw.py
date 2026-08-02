import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

log = logging.getLogger("etl.steps.02_staging_to_raw")

SQL_STATEMENTS = {
    "scada": """
        INSERT INTO raw.scada_readings (
            equipment_id, sensor_type, reading_value, unit,
            reading_timestamp, quality_flag, location,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            equipment_id,
            sensor_type,
            CASE WHEN reading_value ~ '^-?\\d+\\.?\\d*$' THEN reading_value::NUMERIC END,
            unit,
            CASE WHEN reading_timestamp ~ '^\\d{4}-\\d{2}-\\d{2}' THEN reading_timestamp::TIMESTAMP END,
            CASE WHEN quality_flag IN ('GOOD', 'TRUE', '1') THEN TRUE ELSE FALSE END,
            location,
            batch_id::UUID,
            source_system,
            source_endpoint,
            NOW(),
            record_hash
        FROM staging.scada_readings
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.scada_readings)
    """,
    "primavera": """
        INSERT INTO raw.primavera_activities (
            project_id, activity_id, activity_name, wbs_code,
            duration_days, planned_start, planned_finish,
            actual_start, actual_finish, pct_complete,
            predecessor_ids, is_milestone,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            project_id,
            activity_id,
            activity_name,
            wbs_code,
            CASE WHEN duration_days ~ '^\\d+\\.?\\d*$' THEN duration_days::NUMERIC END,
            CASE WHEN planned_start ~ '^\\d{4}-\\d{2}-\\d{2}' THEN planned_start::DATE END,
            CASE WHEN planned_finish ~ '^\\d{4}-\\d{2}-\\d{2}' THEN planned_finish::DATE END,
            CASE WHEN actual_start ~ '^\\d{4}-\\d{2}-\\d{2}' THEN actual_start::DATE END,
            CASE WHEN actual_finish ~ '^\\d{4}-\\d{2}-\\d{2}' THEN actual_finish::DATE END,
            CASE WHEN pct_complete ~ '^\\d+\\.?\\d*$' THEN pct_complete::NUMERIC END,
            predecessor_ids,
            CASE WHEN is_milestone IN ('TRUE', '1') THEN TRUE ELSE FALSE END,
            batch_id::UUID,
            source_system,
            source_endpoint,
            NOW(),
            record_hash
        FROM staging.primavera_activities
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.primavera_activities)
    """,
    "erp": """
        INSERT INTO raw.erp_transactions (
            transaction_id, transaction_type, project_id, vendor_id,
            amount, currency, transaction_date, cost_center, description,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            transaction_id,
            transaction_type,
            project_id,
            vendor_id,
            CASE WHEN amount ~ '^-?\\d+\\.?\\d*$' THEN amount::NUMERIC END,
            currency,
            CASE WHEN transaction_date ~ '^\\d{4}-\\d{2}-\\d{2}' THEN transaction_date::DATE END,
            cost_center,
            description,
            batch_id::UUID,
            source_system,
            source_endpoint,
            NOW(),
            record_hash
        FROM staging.erp_transactions
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.erp_transactions)
    """,
    "maintenance": """
        INSERT INTO raw.maintenance_orders (
            equipment_id, work_order_id, order_type, priority,
            status, created_date, completed_date, downtime_hours,
            cost, description,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            equipment_id,
            work_order_id,
            order_type,
            priority,
            status,
            CASE WHEN created_date ~ '^\\d{4}-\\d{2}-\\d{2}' THEN created_date::DATE END,
            CASE WHEN completed_date ~ '^\\d{4}-\\d{2}-\\d{2}' THEN completed_date::DATE END,
            CASE WHEN downtime_hours ~ '^\\d+\\.?\\d*$' THEN downtime_hours::NUMERIC END,
            CASE WHEN cost ~ '^-?\\d+\\.?\\d*$' THEN cost::NUMERIC END,
            description,
            batch_id::UUID,
            source_system,
            source_endpoint,
            NOW(),
            record_hash
        FROM staging.maintenance_orders
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.maintenance_orders)
    """,
    "hr": """
        INSERT INTO raw.hr_records (
            employee_id, full_name, department, position,
            hire_date, salary, hours_worked, overtime_hours,
            attendance_date,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            employee_id,
            full_name,
            department,
            position,
            CASE WHEN hire_date ~ '^\\d{4}-\\d{2}-\\d{2}' THEN hire_date::DATE END,
            CASE WHEN salary ~ '^-?\\d+\\.?\\d*$' THEN salary::NUMERIC END,
            CASE WHEN hours_worked ~ '^\\d+\\.?\\d*$' THEN hours_worked::NUMERIC END,
            CASE WHEN overtime_hours ~ '^\\d+\\.?\\d*$' THEN overtime_hours::NUMERIC END,
            CASE WHEN attendance_date ~ '^\\d{4}-\\d{2}-\\d{2}' THEN attendance_date::DATE END,
            batch_id::UUID,
            source_system,
            source_endpoint,
            NOW(),
            record_hash
        FROM staging.hr_records
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.hr_records)
    """,
    "procurement": """
        INSERT INTO raw.procurement_contracts (
            contract_id, vendor_id, project_id, contract_type,
            total_amount, start_date, end_date, status, delivery_date,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            contract_id,
            vendor_id,
            project_id,
            contract_type,
            CASE WHEN total_amount ~ '^-?\\d+\\.?\\d*$' THEN total_amount::NUMERIC END,
            CASE WHEN start_date ~ '^\\d{4}-\\d{2}-\\d{2}' THEN start_date::DATE END,
            CASE WHEN end_date ~ '^\\d{4}-\\d{2}-\\d{2}' THEN end_date::DATE END,
            status,
            CASE WHEN delivery_date ~ '^\\d{4}-\\d{2}-\\d{2}' THEN delivery_date::DATE END,
            batch_id::UUID,
            source_system,
            source_endpoint,
            NOW(),
            record_hash
        FROM staging.procurement_contracts
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.procurement_contracts)
    """,
    "procurement_deliveries": """
        INSERT INTO raw.procurement_deliveries (
            delivery_id, contract_id, vendor_id, project_id,
            material, quantity, unit, order_date, expected_date,
            actual_date, status, inspection_status,
            batch_id, source_system, source_endpoint, load_date, record_hash
        )
        SELECT
            delivery_id,
            contract_id,
            vendor_id,
            project_id,
            material,
            CASE WHEN quantity ~ '^\\d+\\.?\\d*$' THEN quantity::NUMERIC END,
            unit,
            CASE WHEN order_date ~ '^\\d{4}-\\d{2}-\\d{2}' THEN order_date::DATE END,
            CASE WHEN expected_date ~ '^\\d{4}-\\d{2}-\\d{2}' THEN expected_date::DATE END,
            CASE WHEN actual_date ~ '^\\d{4}-\\d{2}-\\d{2}' THEN actual_date::DATE END,
            status,
            inspection_status,
            batch_id::UUID,
            source_system,
            source_endpoint,
            NOW(),
            record_hash
        FROM staging.procurement_deliveries
        WHERE batch_id NOT IN (SELECT DISTINCT batch_id FROM raw.procurement_deliveries)
    """,
}


def run() -> dict:
    """
    Paso 2: Staging → Raw

    Transición: Copia exacta → Tipos normalizados

    Responsabilidad:
    - Leer datos de staging
    - Convertir tipos (TEXT → NUMERIC, DATE, BOOLEAN)
    - Agregar metadata (batch_id, load_date, source_system)
    - Insertar en raw
    """
    log.info("=" * 50)
    log.info("STEP 02: STAGING → RAW")
    log.info("=" * 50)
    started = time.time()

    import psycopg2
    from etl.config.database import config

    counts = {}
    conn = psycopg2.connect(config.DB.dsn)
    try:
        with conn.cursor() as cur:
            for source, sql in SQL_STATEMENTS.items():
                cur.execute(sql)
                count = cur.rowcount
                counts[source] = count
                log.info("  %s → raw: %d records", source, count)
        conn.commit()
    finally:
        conn.close()

    elapsed = time.time() - started
    total = sum(counts.values())
    log.info("Step 02 completed: %d total records in %.2fs", total, elapsed)
    return counts
