from typing import Any

from connectors.base_connector import BaseConnector


class ProcurementConnector(BaseConnector):
    """
    Conector para el sistema de Adquisiciones.
    
    Responsabilidad ÚNICA: obtener contratos y licitaciones.
    NO persiste datos - eso lo hace IngestionService.
    """

    def __init__(self, base_url: str | None = None, verify_ssl: bool = True):
        super().__init__(base_url, verify_ssl)
        self.prefix = "/api/v1/procurement"

    def fetch_contracts(
        self,
        project_id: str | None = None,
        vendor_id: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        params = {}
        if project_id:
            params["project_id"] = project_id
        if vendor_id:
            params["vendor_id"] = vendor_id
        if status:
            params["status"] = status
        return self.fetch(f"{self.prefix}/contracts", params)

    def fetch_tenders(
        self,
        project_id: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        params = {}
        if project_id:
            params["project_id"] = project_id
        if status:
            params["status"] = status
        return self.fetch(f"{self.prefix}/tenders", params)

    def fetch_deliveries(
        self,
        contract_id: str | None = None,
        project_id: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        params = {}
        if contract_id:
            params["contract_id"] = contract_id
        if project_id:
            params["project_id"] = project_id
        if status:
            params["status"] = status
        return self.fetch(f"{self.prefix}/deliveries", params)

    def fetch_vendors(self) -> list[dict[str, Any]]:
        return self.fetch(f"{self.prefix}/vendors")
