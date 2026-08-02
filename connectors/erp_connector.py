from typing import Any

from connectors.base_connector import BaseConnector


class ErpConnector(BaseConnector):
    """
    Conector para el sistema ERP.
    
    Responsabilidad ÚNICA: obtener transacciones financieras.
    NO persiste datos - eso lo hace IngestionService.
    """

    def __init__(self, base_url: str | None = None, verify_ssl: bool = True):
        super().__init__(base_url, verify_ssl)
        self.prefix = "/api/v1/erp"

    def fetch_transactions(
        self,
        project_id: str | None = None,
        transaction_type: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        last_id: str | None = None,
        page_size: int = 500,
    ) -> list[dict[str, Any]]:
        params = {"page_size": page_size}
        if project_id:
            params["project_id"] = project_id
        if transaction_type:
            params["transaction_type"] = transaction_type
        if date_from:
            params["date_from"] = date_from
        if date_to:
            params["date_to"] = date_to
        if last_id:
            params["last_id"] = last_id
        return self.fetch_all_paginated(f"{self.prefix}/transactions", page_size, params)

    def fetch_purchase_orders(
        self,
        project_id: str | None = None,
        vendor_id: str | None = None,
    ) -> list[dict[str, Any]]:
        params = {}
        if project_id:
            params["project_id"] = project_id
        if vendor_id:
            params["vendor_id"] = vendor_id
        return self.fetch(f"{self.prefix}/purchase_orders", params)

    def fetch_invoices(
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
        return self.fetch(f"{self.prefix}/invoices", params)
