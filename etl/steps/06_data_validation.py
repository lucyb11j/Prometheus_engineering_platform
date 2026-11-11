import logging
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from etl.audit import log_data_quality, log_pipeline_metric, log_stage_end, log_stage_start

log = logging.getLogger("etl.steps.06_data_validation")

LAYER_COUNTS = {
    "staging": [
        "staging.scada_readings", "staging.scada_equipment", "staging.scada_alerts",
        "staging.primavera_projects", "staging.primavera_activities",
        "staging.primavera_locations", "staging.primavera_risks",
        "staging.erp_transactions", "staging.erp_purchase_orders",
        "staging.maintenance_orders", "staging.maintenance_equipment",
        "staging.hr_employees", "staging.hr_payroll", "staging.hr_attendance",
        "staging.procurement_vendors", "staging.procurement_contracts",
        "staging.procurement_tenders", "staging.procurement_deliveries",
    ],
    "raw": [
        "raw.scada_readings", "raw.scada_equipment", "raw.scada_alerts",
        "raw.primavera_projects", "raw.primavera_activities",
        "raw.primavera_locations", "raw.primavera_risks",
        "raw.erp_transactions", "raw.erp_purchase_orders",
        "raw.maintenance_orders", "raw.maintenance_equipment",
        "raw.hr_employees", "raw.hr_payroll", "raw.hr_attendance",
        "raw.procurement_vendors", "raw.procurement_contracts",
        "raw.procurement_tenders", "raw.procurement_deliveries",
    ],
    "trusted": [
        "trusted.scada_equipment", "trusted.scada_readings", "trusted.scada_alerts",
        "trusted.primavera_location", "trusted.primavera_project",
        "trusted.primavera_activity", "trusted.primavera_risk",
        "trusted.proc_vendor", "trusted.erp_transaction", "trusted.erp_purchase_order",
        "trusted.maint_equipment", "trusted.maint_work_order",
        "trusted.hr_employee", "trusted.hr_payroll", "trusted.hr_attendance",
        "trusted.proc_contract", "trusted.proc_delivery",
    ],
    "curated": [
        "curated.dim_date", "curated.dim_location", "curated.dim_project",
        "curated.dim_equipment", "curated.dim_employee", "curated.dim_vendor",
        "curated.dim_risk", "curated.dim_sensor",
        "curated.fact_cost", "curated.fact_schedule", "curated.fact_maintenance",
        "curated.fact_workforce", "curated.fact_risk",
        "curated.fact_scada_readings", "curated.fact_primavera_activity",
        "curated.fact_erp_transaction", "curated.fact_maintenance_order",
        "curated.fact_hr_payroll", "curated.fact_hr_attendance",
        "curated.fact_procurement_delivery",
    ],
}

REFERENTIAL_CHECKS = [
    ("curated.fact_cost", "SELECT COUNT(*) FROM curated.fact_cost fc LEFT JOIN curated.dim_project dp ON fc.project_key = dp.project_key WHERE dp.project_key IS NULL"),
    ("curated.fact_schedule", "SELECT COUNT(*) FROM curated.fact_schedule fs LEFT JOIN curated.dim_project dp ON fs.project_key = dp.project_key WHERE dp.project_key IS NULL"),
    ("curated.fact_maintenance", "SELECT COUNT(*) FROM curated.fact_maintenance fm LEFT JOIN curated.dim_equipment de ON fm.equipment_key = de.equipment_key WHERE de.equipment_key IS NULL"),
    ("curated.fact_workforce", "SELECT COUNT(*) FROM curated.fact_workforce fw LEFT JOIN curated.dim_employee de ON fw.employee_key = de.employee_key WHERE de.employee_key IS NULL"),
    ("curated.fact_risk", "SELECT COUNT(*) FROM curated.fact_risk fr LEFT JOIN curated.dim_risk dr ON fr.risk_key = dr.risk_key WHERE dr.risk_key IS NULL"),
]


def run(execution_id: uuid.UUID | None = None) -> dict:
    """Paso 6: Data Validation (conteos por capa, integridad referencial y métricas en audit)."""
    log.info("=" * 50)
    log.info("STEP 06: DATA VALIDATION")
    log.info("=" * 50)
    started = time.time()
    exec_id = execution_id or uuid.uuid4()
    log_stage_start(exec_id, "engineering_platform", "data_validation")

    import psycopg2
    from etl.config.database import config

    metrics: dict[str, int] = {}
    conn = psycopg2.connect(config.DB.dsn)
    try:
        with conn.cursor() as cur:
            for layer, tables in LAYER_COUNTS.items():
                layer_total = 0
                for table in tables:
                    try:
                        cur.execute(f"SELECT COUNT(*) FROM {table}")
                        count = cur.fetchone()[0]
                        metrics[table] = count
                        layer_total += count
                    except Exception:
                        conn.rollback()
                        metrics[table] = 0
                metrics[f"{layer}_total"] = layer_total
                log.info("  %s: %d records", layer, layer_total)
                log_pipeline_metric(exec_id, f"layer_row_count_{layer}", float(layer_total), "records", {"layer": layer})

            cur.execute("SELECT COUNT(*) FROM audit.rejected_records")
            metrics["total_rejected"] = cur.fetchone()[0]
            log.info("  rejected_records: %d", metrics["total_rejected"])

            orphan_total = 0
            for tbl, sql in REFERENTIAL_CHECKS:
                cur.execute(sql)
                orphans = cur.fetchone()[0]
                total_rows = metrics.get(tbl, 0)
                orphan_total += orphans
                log_data_quality(
                    execution_id=exec_id,
                    source_system="curated",
                    table_name=tbl,
                    check_name="referential_integrity",
                    check_type="foreign_key",
                    total_records=total_rows,
                    passed_records=max(0, total_rows - orphans),
                    failed_records=orphans,
                )
            metrics["orphan_records"] = orphan_total

        elapsed = time.time() - started
        log_stage_end(
            exec_id, "SUCCESS", elapsed,
            records_processed=metrics.get("curated_total", 0),
            records_rejected=metrics["total_rejected"],
        )
        log.info("Step 06 completed in %.2fs", elapsed)
        return metrics
    except Exception as e:
        elapsed = time.time() - started
        log_stage_end(exec_id, "FAILED", elapsed, error_message=str(e))
        raise
    finally:
        conn.close()
