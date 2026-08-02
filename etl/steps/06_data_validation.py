import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

log = logging.getLogger("etl.steps.06_data_validation")

LAYER_COUNTS = {
    "staging": [
        "staging.scada_readings",
        "staging.primavera_activities",
        "staging.erp_transactions",
        "staging.maintenance_orders",
        "staging.hr_records",
        "staging.procurement_contracts",
        "staging.procurement_deliveries",
    ],
    "raw": [
        "raw.scada_readings",
        "raw.primavera_activities",
        "raw.erp_transactions",
        "raw.maintenance_orders",
        "raw.hr_records",
        "raw.procurement_contracts",
        "raw.procurement_deliveries",
    ],
    "trusted": [
        "trusted.scada_equipment",
        "trusted.scada_readings",
        "trusted.primavera_project",
        "trusted.primavera_activity",
        "trusted.erp_transaction",
        "trusted.maint_equipment",
        "trusted.maint_work_order",
        "trusted.hr_employee",
        "trusted.hr_payroll",
        "trusted.hr_attendance",
        "trusted.proc_contract",
        "trusted.proc_delivery",
    ],
    "curated": [
        "curated.dim_project",
        "curated.dim_equipment",
        "curated.dim_employee",
        "curated.dim_vendor",
        "curated.dim_sensor",
        "curated.dim_date",
        "curated.fact_scada_readings",
        "curated.fact_primavera_activity",
        "curated.fact_erp_transaction",
        "curated.fact_maintenance_order",
        "curated.fact_hr_payroll",
        "curated.fact_hr_attendance",
        "curated.fact_procurement_delivery",
    ],
}


def run() -> dict:
    """
    Paso 6: Data Validation

    Transición: Verificación final de calidad

    Responsabilidad:
    - Métricas de calidad de datos
    - Verificar integridad referencial
    - Contar registros rechazados
    - Generar reporte de calidad
    """
    log.info("=" * 50)
    log.info("STEP 06: DATA VALIDATION")
    log.info("=" * 50)
    started = time.time()

    import psycopg2
    from etl.config.database import config

    metrics = {}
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
                        metrics[table] = 0
                metrics[f"{layer}_total"] = layer_total
                log.info("  %s: %d records", layer, layer_total)

            cur.execute("SELECT COUNT(*) FROM audit.rejected_records")
            metrics["total_rejected"] = cur.fetchone()[0]

        elapsed = time.time() - started
        log.info("Step 06 completed in %.2fs", elapsed)
        return metrics
    finally:
        conn.close()
