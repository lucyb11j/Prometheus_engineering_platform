import logging
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from etl.audit import log_data_quality, log_stage_end, log_stage_start

log = logging.getLogger("etl.steps.03_raw_validation")

VALIDATIONS = {
    "scada_readings": {
        "source": "scada",
        "table": "raw.scada_readings",
        "pk": "equipment_id",
        "critical_cols": ["equipment_id", "sensor_type", "reading_timestamp"],
        "numeric_col": "reading_value",
    },
    "scada_equipment": {
        "source": "scada",
        "table": "raw.scada_equipment",
        "pk": "equipment_id",
        "critical_cols": ["equipment_id", "equipment_name"],
        "numeric_col": None,
    },
    "primavera_projects": {
        "source": "primavera",
        "table": "raw.primavera_projects",
        "pk": "project_id",
        "critical_cols": ["project_id", "project_name"],
        "numeric_col": "baseline_budget",
    },
    "primavera_activities": {
        "source": "primavera",
        "table": "raw.primavera_activities",
        "pk": "activity_id",
        "critical_cols": ["project_id", "activity_id"],
        "numeric_col": "duration_days",
    },
    "primavera_risks": {
        "source": "primavera",
        "table": "raw.primavera_risks",
        "pk": "risk_event_id",
        "critical_cols": ["risk_event_id", "project_id", "risk_id"],
        "numeric_col": "probability",
    },
    "erp_transactions": {
        "source": "erp",
        "table": "raw.erp_transactions",
        "pk": "transaction_id",
        "critical_cols": ["transaction_id", "transaction_type", "project_id"],
        "numeric_col": "amount",
    },
    "maintenance_orders": {
        "source": "maintenance",
        "table": "raw.maintenance_orders",
        "pk": "work_order_id",
        "critical_cols": ["equipment_id", "work_order_id"],
        "numeric_col": "cost",
    },
    "maintenance_equipment": {
        "source": "maintenance",
        "table": "raw.maintenance_equipment",
        "pk": "equipment_id",
        "critical_cols": ["equipment_id", "equipment_name"],
        "numeric_col": None,
    },
    "hr_employees": {
        "source": "hr",
        "table": "raw.hr_employees",
        "pk": "employee_id",
        "critical_cols": ["employee_id", "full_name"],
        "numeric_col": "salary",
    },
    "hr_payroll": {
        "source": "hr",
        "table": "raw.hr_payroll",
        "pk": "payroll_id",
        "critical_cols": ["payroll_id", "employee_id"],
        "numeric_col": "net_pay",
    },
    "hr_attendance": {
        "source": "hr",
        "table": "raw.hr_attendance",
        "pk": "attendance_id",
        "critical_cols": ["attendance_id", "employee_id"],
        "numeric_col": "hours_worked",
    },
    "procurement_vendors": {
        "source": "procurement",
        "table": "raw.procurement_vendors",
        "pk": "vendor_id",
        "critical_cols": ["vendor_id", "vendor_name"],
        "numeric_col": None,
    },
    "procurement_contracts": {
        "source": "procurement",
        "table": "raw.procurement_contracts",
        "pk": "contract_id",
        "critical_cols": ["contract_id", "vendor_id", "project_id"],
        "numeric_col": "total_amount",
    },
    "procurement_deliveries": {
        "source": "procurement",
        "table": "raw.procurement_deliveries",
        "pk": "delivery_id",
        "critical_cols": ["delivery_id", "contract_id"],
        "numeric_col": "quantity",
    },
}


def run(execution_id: uuid.UUID | None = None) -> dict:
    """Paso 3: Raw Validation (verifica integridad del último batch sin corregir errores)."""
    log.info("=" * 50)
    log.info("STEP 03: RAW VALIDATION")
    log.info("=" * 50)
    started = time.time()
    exec_id = execution_id or uuid.uuid4()
    log_stage_start(exec_id, "engineering_platform", "raw_validation")

    import psycopg2
    from etl.config.database import config

    results = {}
    conn = psycopg2.connect(config.DB.dsn)
    total_checked = 0
    try:
        with conn.cursor() as cur:
            for entity, val in VALIDATIONS.items():
                table = val["table"]
                checks: dict = {}

                cur.execute(f"SELECT batch_id FROM {table} ORDER BY load_date DESC LIMIT 1")
                latest = cur.fetchone()
                if not latest:
                    results[entity] = {"total_records": 0}
                    log.info("  %s: empty", entity)
                    continue

                latest_batch = latest[0]
                cur.execute(f"SELECT COUNT(*) FROM {table} WHERE batch_id = %s", (latest_batch,))
                checks["total_records"] = cur.fetchone()[0]
                total_checked += checks["total_records"]

                null_conditions = " OR ".join(f"{c} IS NULL" for c in val["critical_cols"])
                cur.execute(f"SELECT COUNT(*) FROM {table} WHERE batch_id = %s AND ({null_conditions})", (latest_batch,))
                checks["null_pk_records"] = cur.fetchone()[0]

                if val["numeric_col"]:
                    cur.execute(f"SELECT COUNT(*) FROM {table} WHERE batch_id = %s AND {val['numeric_col']} IS NULL", (latest_batch,))
                    checks["null_numeric_records"] = cur.fetchone()[0]
                else:
                    checks["null_numeric_records"] = 0

                cur.execute(f"SELECT COUNT(DISTINCT {val['pk']}) FROM {table} WHERE batch_id = %s", (latest_batch,))
                checks["distinct_pks"] = cur.fetchone()[0]

                failed = checks["null_pk_records"] + checks["null_numeric_records"]
                passed = max(0, checks["total_records"] - failed)
                results[entity] = checks
                log.info("  %s: %s", entity, checks)

                log_data_quality(
                    execution_id=exec_id,
                    source_system=val["source"],
                    table_name=table,
                    check_name="raw_completeness",
                    check_type="null_check",
                    total_records=checks["total_records"],
                    passed_records=passed,
                    failed_records=failed,
                    details=checks,
                )

        elapsed = time.time() - started
        log_stage_end(exec_id, "SUCCESS", elapsed, records_processed=total_checked)
        log.info("Step 03 completed in %.2fs", elapsed)
        return results
    except Exception as e:
        elapsed = time.time() - started
        log_stage_end(exec_id, "FAILED", elapsed, error_message=str(e))
        raise
    finally:
        conn.close()
