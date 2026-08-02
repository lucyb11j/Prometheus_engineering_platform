from typing import Any

from connectors.base_connector import BaseConnector


class MaintenanceConnector(BaseConnector):
    """
    Conector para el sistema de Mantenimiento.
    
    Responsabilidad ÚNICA: obtener órdenes de trabajo y datos de equipos.
    NO persiste datos - eso lo hace IngestionService.
    """

    def __init__(self, base_url: str | None = None, verify_ssl: bool = True):
        super().__init__(base_url, verify_ssl)
        self.prefix = "/api/v1/maintenance"

    def fetch_work_orders(
        self,
        equipment_id: str | None = None,
        order_type: str | None = None,
        status: str | None = None,
        priority: str | None = None,
    ) -> list[dict[str, Any]]:
        params = {}
        if equipment_id:
            params["equipment_id"] = equipment_id
        if order_type:
            params["order_type"] = order_type
        if status:
            params["status"] = status
        if priority:
            params["priority"] = priority
        return self.fetch(f"{self.prefix}/work_orders", params)

    def fetch_equipment(self) -> list[dict[str, Any]]:
        return self.fetch(f"{self.prefix}/equipment")

    def fetch_spares(self, equipment_id: str | None = None) -> list[dict[str, Any]]:
        params = {}
        if equipment_id:
            params["equipment_id"] = equipment_id
        return self.fetch(f"{self.prefix}/spares", params)
