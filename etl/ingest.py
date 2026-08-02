import logging
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from connectors.scada_connector import ScadaConnector
from connectors.primavera_connector import PrimaveraConnector
from connectors.erp_connector import ErpConnector
from connectors.maintenance_connector import MaintenanceConnector
from connectors.hr_connector import HrConnector
from connectors.procurement_connector import ProcurementConnector
from ingestion.service import ingestion_service

log = logging.getLogger("ingest")


# ============================================================
# Definición de fuentes y sus configuraciones de staging
# ============================================================
SOURCES = {
    "scada": {
        "connector_class": ScadaConnector,
        "staging_table": "staging.scada_readings",
        "staging_columns": [
            "equipment_id", "sensor_type", "reading_value", "unit",
            "reading_timestamp", "quality_flag", "location",
            "batch_id", "source_system", "source_endpoint",
            "ingestion_timestamp", "record_hash", "etl_execution_id",
            "file_name", "file_row_number",
        ],
        "fetch_methods": {
            "readings": "fetch_readings",
            "equipment": "fetch_equipment",
            "alerts": "fetch_alerts",
        },
    },
    "primavera": {
        "connector_class": PrimaveraConnector,
        "staging_table": "staging.primavera_activities",
        "staging_columns": [
            "project_id", "activity_id", "activity_name", "wbs_code",
            "duration_days", "planned_start", "planned_finish",
            "actual_start", "actual_finish", "pct_complete",
            "predecessor_ids", "is_milestone",
            "batch_id", "source_system", "source_endpoint",
            "ingestion_timestamp", "record_hash", "etl_execution_id",
            "file_name", "file_row_number",
        ],
        "fetch_methods": {
            "activities": "fetch_activities",
            "projects": "fetch_projects",
        },
    },
    "erp": {
        "connector_class": ErpConnector,
        "staging_table": "staging.erp_transactions",
        "staging_columns": [
            "transaction_id", "transaction_type", "project_id", "vendor_id",
            "amount", "currency", "transaction_date", "cost_center", "description",
            "batch_id", "source_system", "source_endpoint",
            "ingestion_timestamp", "record_hash", "etl_execution_id",
            "file_name", "file_row_number",
        ],
        "fetch_methods": {
            "transactions": "fetch_transactions",
            "purchase_orders": "fetch_purchase_orders",
        },
    },
    "maintenance": {
        "connector_class": MaintenanceConnector,
        "staging_table": "staging.maintenance_orders",
        "staging_columns": [
            "equipment_id", "work_order_id", "order_type", "priority",
            "status", "created_date", "completed_date", "downtime_hours",
            "cost", "description",
            "batch_id", "source_system", "source_endpoint",
            "ingestion_timestamp", "record_hash", "etl_execution_id",
            "file_name", "file_row_number",
        ],
        "fetch_methods": {
            "work_orders": "fetch_work_orders",
            "equipment": "fetch_equipment",
        },
    },
    "hr": {
        "connector_class": HrConnector,
        "staging_table": "staging.hr_records",
        "staging_columns": [
            "employee_id", "full_name", "department", "position",
            "hire_date", "salary", "hours_worked", "overtime_hours",
            "attendance_date",
            "batch_id", "source_system", "source_endpoint",
            "ingestion_timestamp", "record_hash", "etl_execution_id",
            "file_name", "file_row_number",
        ],
        "fetch_methods": {
            "combined": "fetch_hr_combined",
            "attendance": "fetch_attendance",
        },
    },
    "procurement": {
        "connector_class": ProcurementConnector,
        "staging_table": "staging.procurement_contracts",
        "staging_columns": [
            "contract_id", "vendor_id", "project_id", "contract_type",
            "total_amount", "start_date", "end_date", "status", "delivery_date",
            "batch_id", "source_system", "source_endpoint",
            "ingestion_timestamp", "record_hash", "etl_execution_id",
            "file_name", "file_row_number",
        ],
        "fetch_methods": {
            "contracts": "fetch_contracts",
            "tenders": "fetch_tenders",
        },
    },
    "procurement_deliveries": {
        "connector_class": ProcurementConnector,
        "staging_table": "staging.procurement_deliveries",
        "staging_columns": [
            "delivery_id", "contract_id", "vendor_id", "project_id",
            "material", "quantity", "unit", "order_date", "expected_date",
            "actual_date", "status", "inspection_status",
            "batch_id", "source_system", "source_endpoint",
            "ingestion_timestamp", "record_hash", "etl_execution_id",
            "file_name", "file_row_number",
        ],
        "fetch_methods": {
            "deliveries": "fetch_deliveries",
        },
    },
}


def ingest_source(source_name: str, execution_id: uuid.UUID | None = None) -> dict[str, int]:
    """
    Ingesta datos de una fuente específica a staging.
    
    Flujo:
    1. Conector obtiene datos de la API
    2. IngestionService persiste en staging
    """
    if source_name not in SOURCES:
        log.error("Unknown source: %s", source_name)
        return {}

    source_config = SOURCES[source_name]
    connector = source_config["connector_class"]()
    batch_id = uuid.uuid4()
    counts = {}

    log.info("  Ingesting %s (batch: %s)", source_name, batch_id)
    started = time.time()

    for endpoint_name, fetch_method_name in source_config["fetch_methods"].items():
        try:
            fetch_method = getattr(connector, fetch_method_name)
            records = fetch_method()

            if records:
                count = ingestion_service.insert_records(
                    table_name=source_config["staging_table"],
                    columns=source_config["staging_columns"],
                    records=records,
                    source_system=source_name,
                    source_endpoint=endpoint_name,
                    batch_id=batch_id,
                    etl_execution_id=execution_id,
                )
                counts[endpoint_name] = count
                log.info("    %s: %d records", endpoint_name, count)
            else:
                counts[endpoint_name] = 0
                log.warning("    %s: no records returned", endpoint_name)

        except Exception as e:
            log.error("    Error ingesting %s/%s: %s", source_name, endpoint_name, e)
            counts[endpoint_name] = 0

    total = sum(counts.values())
    elapsed = time.time() - started
    log.info("  %s completed: %d records (%.2fs)", source_name, total, elapsed)
    return counts


def ingest_all(sources: list[str] | None = None) -> dict[str, dict[str, int]]:
    """Ingesta datos de todas las fuentes habilitadas a staging."""
    log.info("=" * 50)
    log.info("INGEST phase - Fetching data from source system APIs")
    log.info("=" * 50)

    sources = sources or list(SOURCES.keys())
    all_counts = {}

    try:
        for source in sources:
            all_counts[source] = ingest_source(source)

        total_records = sum(sum(c.values()) for c in all_counts.values())
        log.info("=" * 50)
        log.info("INGEST phase completed")
        log.info("  Total records: %d", total_records)
        log.info("=" * 50)
    except Exception as e:
        log.error("INGEST phase failed: %s", e)
        raise

    return all_counts
