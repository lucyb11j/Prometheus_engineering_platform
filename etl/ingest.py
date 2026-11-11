import logging
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.loader import config_loader
from connectors.factory import create_connector
from connectors.scada_connector import ScadaConnector
from connectors.primavera_connector import PrimaveraConnector
from connectors.erp_connector import ErpConnector
from connectors.maintenance_connector import MaintenanceConnector
from connectors.hr_connector import HrConnector
from connectors.procurement_connector import ProcurementConnector
from etl.audit import log_api_call, update_sync_state
from ingestion.service import ingestion_service

log = logging.getLogger("ingest")

AUDIT_COLS = [
    "batch_id", "source_system", "source_endpoint",
    "ingestion_timestamp", "record_hash", "etl_execution_id",
    "file_name", "file_row_number",
]

# ============================================================
# Definición de fuentes y sus configuraciones de staging (1 tabla por entidad)
# ============================================================
SOURCES = {
    "scada": {
        "connector_class": ScadaConnector,
        "endpoints": {
            "readings": {
                "fetch_method": "fetch_readings",
                "staging_table": "staging.scada_readings",
                "business_columns": [
                    "equipment_id", "sensor_type", "reading_value", "unit",
                    "reading_timestamp", "quality_flag", "location",
                ],
            },
            "equipment": {
                "fetch_method": "fetch_equipment",
                "staging_table": "staging.scada_equipment",
                "business_columns": [
                    "equipment_id", "equipment_name", "equipment_type",
                    "location", "manufacturer", "install_date", "status",
                ],
            },
            "alerts": {
                "fetch_method": "fetch_alerts",
                "staging_table": "staging.scada_alerts",
                "business_columns": [
                    "alert_id", "equipment_id", "sensor_type", "alert_type",
                    "threshold", "current_value", "unit", "timestamp", "severity",
                ],
            },
        },
    },
    "primavera": {
        "connector_class": PrimaveraConnector,
        "endpoints": {
            "locations": {
                "fetch_method": "fetch_locations",
                "staging_table": "staging.primavera_locations",
                "business_columns": [
                    "location_id", "country", "region", "city", "site_name",
                ],
            },
            "projects": {
                "fetch_method": "fetch_projects",
                "staging_table": "staging.primavera_projects",
                "business_columns": [
                    "project_id", "project_name", "project_type", "location_id",
                    "start_date", "end_date", "baseline_budget", "status", "percent_complete",
                ],
            },
            "activities": {
                "fetch_method": "fetch_activities",
                "staging_table": "staging.primavera_activities",
                "business_columns": [
                    "project_id", "activity_id", "activity_name", "wbs_code",
                    "duration_days", "planned_start", "planned_finish",
                    "actual_start", "actual_finish", "pct_complete",
                    "predecessor_ids", "is_milestone",
                ],
            },
            "risks": {
                "fetch_method": "fetch_risks",
                "staging_table": "staging.primavera_risks",
                "business_columns": [
                    "risk_event_id", "risk_id", "risk_name", "risk_category",
                    "risk_description", "project_id", "probability", "severity_score",
                    "impact_cost", "impact_days", "risk_date",
                ],
            },
        },
    },
    "erp": {
        "connector_class": ErpConnector,
        "endpoints": {
            "transactions": {
                "fetch_method": "fetch_transactions",
                "staging_table": "staging.erp_transactions",
                "business_columns": [
                    "transaction_id", "transaction_type", "project_id", "vendor_id",
                    "planned_amount", "amount", "currency", "transaction_date",
                    "cost_center", "description", "status",
                ],
            },
            "purchase_orders": {
                "fetch_method": "fetch_purchase_orders",
                "staging_table": "staging.erp_purchase_orders",
                "business_columns": [
                    "po_id", "vendor_id", "project_id", "order_date",
                    "expected_delivery", "actual_delivery", "total_amount",
                    "currency", "status", "items_count",
                ],
            },
        },
    },
    "maintenance": {
        "connector_class": MaintenanceConnector,
        "endpoints": {
            "equipment": {
                "fetch_method": "fetch_equipment",
                "staging_table": "staging.maintenance_equipment",
                "business_columns": [
                    "equipment_id", "equipment_name", "equipment_type", "location",
                    "status", "hours_operated", "last_maintenance", "next_scheduled",
                ],
            },
            "work_orders": {
                "fetch_method": "fetch_work_orders",
                "staging_table": "staging.maintenance_orders",
                "business_columns": [
                    "equipment_id", "work_order_id", "order_type", "priority",
                    "status", "created_date", "completed_date", "downtime_hours",
                    "cost", "description",
                ],
            },
        },
    },
    "hr": {
        "connector_class": HrConnector,
        "endpoints": {
            "employees": {
                "fetch_method": "fetch_employees",
                "staging_table": "staging.hr_employees",
                "business_columns": [
                    "employee_id", "full_name", "department", "position",
                    "hire_date", "salary", "employment_type", "status", "location",
                ],
            },
            "payroll": {
                "fetch_method": "fetch_payroll",
                "staging_table": "staging.hr_payroll",
                "business_columns": [
                    "payroll_id", "employee_id", "pay_period", "base_salary",
                    "overtime_hours", "overtime_pay", "bonus", "deductions",
                    "net_pay", "payment_date",
                ],
            },
            "attendance": {
                "fetch_method": "fetch_attendance",
                "staging_table": "staging.hr_attendance",
                "business_columns": [
                    "attendance_id", "employee_id", "project_id", "attendance_date",
                    "hours_worked", "overtime_hours", "productivity_score",
                    "status", "check_in", "check_out", "location",
                ],
            },
        },
    },
    "procurement": {
        "connector_class": ProcurementConnector,
        "endpoints": {
            "vendors": {
                "fetch_method": "fetch_vendors",
                "staging_table": "staging.procurement_vendors",
                "business_columns": [
                    "vendor_id", "vendor_name", "category", "country",
                ],
            },
            "contracts": {
                "fetch_method": "fetch_contracts",
                "staging_table": "staging.procurement_contracts",
                "business_columns": [
                    "contract_id", "vendor_id", "project_id", "contract_type",
                    "total_amount", "paid_amount", "start_date", "end_date",
                    "status", "description", "payment_terms",
                ],
            },
            "tenders": {
                "fetch_method": "fetch_tenders",
                "staging_table": "staging.procurement_tenders",
                "business_columns": [
                    "tender_id", "project_id", "tender_name", "open_date",
                    "close_date", "award_date", "status", "estimated_value",
                    "bidders_count", "awarded_vendor",
                ],
            },
            "deliveries": {
                "fetch_method": "fetch_deliveries",
                "staging_table": "staging.procurement_deliveries",
                "business_columns": [
                    "delivery_id", "contract_id", "vendor_id", "project_id",
                    "material", "quantity", "unit", "order_date", "expected_date",
                    "actual_date", "status", "inspection_status",
                ],
            },
        },
    },
}


STAGING_TABLE_COLUMNS: dict[str, list[str]] = {
    ep_cfg["staging_table"]: ep_cfg["business_columns"]
    for src_cfg in SOURCES.values()
    for ep_cfg in src_cfg["endpoints"].values()
}


def _resolve_base_url(source_name: str) -> str | None:
    cfg_key = "primavera_p6" if source_name == "primavera" else source_name
    try:
        src = config_loader.get_source(cfg_key)
        if src and src.get("base_url"):
            return src["base_url"]
    except Exception:
        pass
    return None


def ingest_source(source_name: str, execution_id: uuid.UUID | None = None) -> dict[str, int]:
    """
    Ingesta datos de una fuente específica a staging (1 tabla limpia por endpoint).
    Limpia staging por source_system antes de insertar.
    """
    if source_name == "procurement_deliveries":
        source_name = "procurement"

    if source_name not in SOURCES:
        log.error("Unknown source: %s", source_name)
        return {}

    source_config = SOURCES[source_name]
    base_url = _resolve_base_url(source_name)
    connector = source_config["connector_class"](base_url=base_url)
    batch_id = uuid.uuid4()
    exec_id = execution_id or uuid.uuid4()
    counts: dict[str, int] = {}
    had_error = False

    log.info("  Ingesting %s (batch: %s)", source_name, batch_id)
    started = time.time()

    for endpoint_name, ep_cfg in source_config["endpoints"].items():
        ep_started = time.time()
        staging_table = ep_cfg["staging_table"]
        columns = ep_cfg["business_columns"] + AUDIT_COLS
        try:
            ingestion_service.cleanup_staging(staging_table, source_system=source_name)

            fetch_method = getattr(connector, ep_cfg["fetch_method"])
            records = fetch_method()

            if records:
                count = ingestion_service.insert_records(
                    table_name=staging_table,
                    columns=columns,
                    records=records,
                    source_system=source_name,
                    source_endpoint=endpoint_name,
                    batch_id=batch_id,
                    etl_execution_id=exec_id,
                    business_fields=ep_cfg["business_columns"],
                )
                counts[endpoint_name] = count
                log.info("    %s -> %s: %d records", endpoint_name, staging_table, count)
            else:
                count = 0
                counts[endpoint_name] = 0
                log.warning("    %s: no records returned", endpoint_name)

            elapsed_ms = int((time.time() - ep_started) * 1000)
            log_api_call(
                execution_id=exec_id,
                source_system=source_name,
                endpoint=endpoint_name,
                records_fetched=len(records) if records else 0,
                records_inserted=count,
                response_time_ms=elapsed_ms,
                status="SUCCESS",
                batch_id=batch_id,
            )
        except Exception as e:
            had_error = True
            elapsed_ms = int((time.time() - ep_started) * 1000)
            log.error("    Error ingesting %s/%s: %s", source_name, endpoint_name, e)
            counts[endpoint_name] = 0
            log_api_call(
                execution_id=exec_id,
                source_system=source_name,
                endpoint=endpoint_name,
                records_fetched=0,
                records_inserted=0,
                response_time_ms=elapsed_ms,
                status="FAILED",
                batch_id=batch_id,
                error_message=str(e),
            )

    total = sum(counts.values())
    elapsed = time.time() - started
    update_sync_state(
        source_system=source_name,
        status="PARTIAL_ERROR" if had_error else "SUCCESS",
        batch_id=batch_id,
        records_synced=total,
    )
    log.info("  %s completed: %d records (%.2fs)", source_name, total, elapsed)
    return counts


def ingest_registered_sources(execution_id: uuid.UUID | None = None) -> dict[str, int]:
    """
    Ingesta fuentes reales habilitadas en `app.data_sources` que definan `target_table`
    en su `connection_config` hacia la tabla `staging.*` correspondiente.
    """
    try:
        registered = ingestion_service.execute_query(
            """
            SELECT source_id, name, source_type, connection_config
            FROM app.data_sources
            WHERE is_enabled = TRUE
            ORDER BY source_id ASC
            """
        )
    except Exception:
        return {}

    exec_id = execution_id or uuid.uuid4()
    counts: dict[str, int] = {}

    for row in registered:
        cfg = row.get("connection_config") or {}
        if isinstance(cfg, str):
            import json
            cfg = json.loads(cfg)

        target_table = cfg.get("target_table")
        if not target_table or target_table not in STAGING_TABLE_COLUMNS:
            continue

        business_cols = STAGING_TABLE_COLUMNS[target_table]
        extract_params = cfg.get("extract_params") or {}
        src_label = f"registered:{row['name']}"
        batch_id = uuid.uuid4()
        started = time.time()

        try:
            connector = create_connector(row["source_type"], cfg)
            records = connector.extract(**extract_params)
            if records:
                inserted = ingestion_service.insert_records(
                    table_name=target_table,
                    columns=business_cols + AUDIT_COLS,
                    records=records,
                    source_system=src_label,
                    source_endpoint=row["source_type"],
                    batch_id=batch_id,
                    etl_execution_id=exec_id,
                    business_fields=business_cols,
                )
            else:
                inserted = 0

            counts[src_label] = inserted
            elapsed_ms = int((time.time() - started) * 1000)
            log_api_call(
                execution_id=exec_id,
                source_system=src_label,
                endpoint=target_table,
                records_fetched=len(records),
                records_inserted=inserted,
                response_time_ms=elapsed_ms,
                status="SUCCESS",
                batch_id=batch_id,
            )
            log.info("  Registered source '%s' -> %s: %d records", row["name"], target_table, inserted)
        except Exception as exc:
            elapsed_ms = int((time.time() - started) * 1000)
            counts[src_label] = 0
            log.error("  Error ingesting registered source '%s': %s", row["name"], exc)
            log_api_call(
                execution_id=exec_id,
                source_system=src_label,
                endpoint=target_table,
                records_fetched=0,
                records_inserted=0,
                response_time_ms=elapsed_ms,
                status="FAILED",
                batch_id=batch_id,
                error_message=str(exc),
            )

    return counts


def ingest_all(
    sources: list[str] | None = None,
    execution_id: uuid.UUID | None = None,
) -> dict[str, dict[str, int]]:
    """Ingesta datos de todas las fuentes habilitadas (simuladas y reales registradas)."""
    log.info("=" * 50)
    log.info("INGEST phase - Fetching data from source systems")
    log.info("=" * 50)

    sources = sources or list(SOURCES.keys())
    all_counts: dict[str, dict[str, int]] = {}
    exec_id = execution_id or uuid.uuid4()

    for source in sources:
        all_counts[source] = ingest_source(source, execution_id=exec_id)

    registered_counts = ingest_registered_sources(execution_id=exec_id)
    if registered_counts:
        all_counts["registered_sources"] = registered_counts

    total_records = sum(sum(c.values()) for c in all_counts.values())
    log.info("=" * 50)
    log.info("INGEST phase completed")
    log.info("  Total records: %d", total_records)
    log.info("=" * 50)
    return all_counts
