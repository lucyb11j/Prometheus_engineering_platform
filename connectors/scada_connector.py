from datetime import datetime, timedelta
from typing import Any

from connectors.base_connector import BaseConnector


class ScadaConnector(BaseConnector):
    """
    Conector para el sistema SCADA.
    
    Responsabilidad ÚNICA: obtener datos de sensores IoT.
    NO persiste datos - eso lo hace IngestionService.
    """

    def __init__(self, base_url: str | None = None, verify_ssl: bool = True):
        super().__init__(base_url, verify_ssl)
        self.prefix = "/api/v1/scada"

    def fetch_readings(
        self,
        equipment_id: str | None = None,
        sensor_type: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        page: int = 1,
        page_size: int = 500,
    ) -> list[dict[str, Any]]:
        params = {"page": page, "page_size": page_size}
        if equipment_id:
            params["equipment_id"] = equipment_id
        if sensor_type:
            params["sensor_type"] = sensor_type
        if date_from:
            params["date_from"] = date_from
        if date_to:
            params["date_to"] = date_to
        data, _ = self.fetch_paginated(f"{self.prefix}/readings", page, page_size, params)
        return data

    def fetch_readings_incremental(
        self,
        last_sync_timestamp: str | None = None,
        last_id: str | None = None,
        page_size: int = 500,
    ) -> list[dict[str, Any]]:
        """Obtiene lecturas de forma incremental desde la última sincronización."""
        params = {"page_size": page_size}
        if last_sync_timestamp:
            params["date_from"] = last_sync_timestamp
        if last_id:
            params["last_id"] = last_id
        return self.fetch_all_paginated(f"{self.prefix}/readings", page_size, params)

    def fetch_equipment(self) -> list[dict[str, Any]]:
        return self.fetch(f"{self.prefix}/equipment")

    def fetch_alerts(self, severity: str | None = None) -> list[dict[str, Any]]:
        params = {}
        if severity:
            params["severity"] = severity
        return self.fetch(f"{self.prefix}/alerts", params)
