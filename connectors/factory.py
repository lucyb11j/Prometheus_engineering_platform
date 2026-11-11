from typing import Any

from connectors.base_connector import SourceConnector
from connectors.csv_connector import CsvConnector
from connectors.erp_connector import ErpConnector
from connectors.excel_connector import ExcelConnector
from connectors.hr_connector import HrConnector
from connectors.maintenance_connector import MaintenanceConnector
from connectors.postgres_connector import PostgresSourceConnector
from connectors.primavera_connector import PrimaveraConnector
from connectors.primavera_xer_connector import PrimaveraXerConnector
from connectors.procurement_connector import ProcurementConnector
from connectors.rest_connector import ExternalRestConnector
from connectors.scada_connector import ScadaConnector

CONNECTOR_REGISTRY: dict[str, type[SourceConnector]] = {
    "csv": CsvConnector,
    "excel": ExcelConnector,
    "postgres": PostgresSourceConnector,
    "rest_api": ExternalRestConnector,
    "primavera_xer": PrimaveraXerConnector,
    "erp": ErpConnector,
    "hr": HrConnector,
    "maintenance": MaintenanceConnector,
    "primavera": PrimaveraConnector,
    "procurement": ProcurementConnector,
    "scada": ScadaConnector,
}

_PIPELINE_META_KEYS = {"target_table", "extract_params"}


def create_connector(source_type: str, config: dict[str, Any]) -> SourceConnector:
    """
    Instancia dinámicamente un conector real o simulado a partir de `source_type` y `config`.
    """
    key = source_type.strip().lower()
    connector_cls = CONNECTOR_REGISTRY.get(key)
    if connector_cls is None:
        supported = ", ".join(sorted(CONNECTOR_REGISTRY.keys()))
        raise ValueError(f"Unsupported source_type '{source_type}'. Supported: {supported}")
    clean_config = {k: v for k, v in (config or {}).items() if k not in _PIPELINE_META_KEYS}
    return connector_cls(**clean_config)
