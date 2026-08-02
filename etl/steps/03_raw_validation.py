import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

log = logging.getLogger("etl.steps.03_raw_validation")

VALIDATIONS = {
    "scada": {
        "table": "raw.scada_readings",
        "pk": "equipment_id",
        "critical_cols": ["equipment_id", "sensor_type"],
        "numeric_col": "reading_value",
    },
    "primavera": {
        "table": "raw.primavera_activities",
        "pk": "activity_id",
        "critical_cols": ["project_id", "activity_id"],
        "numeric_col": "duration_days",
    },
    "erp": {
        "table": "raw.erp_transactions",
        "pk": "transaction_id",
        "critical_cols": ["transaction_id", "transaction_type"],
        "numeric_col": "amount",
    },
    "maintenance": {
        "table": "raw.maintenance_orders",
        "pk": "work_order_id",
        "critical_cols": ["equipment_id", "work_order_id"],
        "numeric_col": "cost",
    },
    "hr": {
        "table": "raw.hr_records",
        "pk": "employee_id",
        "critical_cols": ["employee_id", "full_name"],
        "numeric_col": "salary",
    },
    "procurement": {
        "table": "raw.procurement_contracts",
        "pk": "contract_id",
        "critical_cols": ["contract_id"],
        "numeric_col": "total_amount",
    },
}


def run() -> dict:
    """
    Paso 3: Raw Validation

    Transición: Verificación de integridad en Raw

    Responsabilidad:
    - Verificar tipos de datos
    - Detectar registros incompletos
    - Registrar problemas en audit
    - NO corrige errores (eso es trabajo de Trusted)
    """
    log.info("=" * 50)
    log.info("STEP 03: RAW VALIDATION")
    log.info("=" * 50)
    started = time.time()

    import psycopg2
    from etl.config.database import config

    results = {}
    conn = psycopg2.connect(config.DB.dsn)
    try:
        with conn.cursor() as cur:
            for source, val in VALIDATIONS.items():
                table = val["table"]
                checks = {}

                cur.execute(f"SELECT COUNT(*) FROM {table}")
                checks["total_records"] = cur.fetchone()[0]

                null_conditions = " OR ".join(f"{c} IS NULL" for c in val["critical_cols"])
                cur.execute(f"SELECT COUNT(*) FROM {table} WHERE {null_conditions}")
                checks["null_pk_records"] = cur.fetchone()[0]

                cur.execute(f"SELECT COUNT(*) FROM {table} WHERE {val['numeric_col']} IS NULL")
                checks["null_numeric_records"] = cur.fetchone()[0]

                cur.execute(f"SELECT COUNT(DISTINCT {val['pk']}) FROM {table}")
                checks["distinct_pks"] = cur.fetchone()[0]

                dupes = checks["total_records"] - checks["distinct_pks"]
                checks["duplicate_pks"] = dupes if dupes > 0 else 0

                results[source] = checks
                log.info("  %s: %s", source, checks)

        elapsed = time.time() - started
        log.info("Step 03 completed in %.2fs", elapsed)
        return results
    finally:
        conn.close()
