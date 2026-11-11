from typing import Any

from connectors.base_connector import BaseConnector


def _extract_by_path(payload: Any, data_path: str) -> Any:
    """Navega diccionarios anidados usando notación con puntos (ej. 'd.results')."""
    if not data_path:
        return payload
    current = payload
    for key in data_path.split("."):
        if isinstance(current, dict) and key in current:
            current = current[key]
        else:
            return []
    return current


class ExternalRestConnector(BaseConnector):
    """
    Conector genérico para APIs REST reales (SAP OData, Primavera P6 Cloud, Procore, CMMS).

    Soporta rutas anidadas en el JSON de respuesta (`data_path`) y múltiples
    esquemas de paginación: `page` (page/page_size), `offset` (offset/limit) o `none`.
    """

    source_type: str = "rest_api"

    def __init__(
        self,
        base_url: str,
        auth_type: str | None = None,
        auth_config: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        health_endpoint: str = "/health",
        data_path: str = "data",
        pagination_style: str = "page",
        verify_ssl: bool = True,
        timeout: int = 30,
    ):
        super().__init__(
            base_url=base_url,
            verify_ssl=verify_ssl,
            timeout=timeout,
            auth_type=auth_type,
            auth_config=auth_config,
            headers=headers,
            health_endpoint=health_endpoint,
        )
        self.data_path = data_path
        self.pagination_style = pagination_style.lower()

    def extract(
        self,
        endpoint: str = "/",
        params: dict[str, Any] | None = None,
        page_size: int = 200,
        max_records: int | None = None,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        if self.pagination_style == "none":
            payload = self._request("GET", endpoint, params)
            rows = _extract_by_path(payload, self.data_path)
            records = rows if isinstance(rows, list) else [rows] if isinstance(rows, dict) else []
            return records[:max_records] if max_records else records

        all_records: list[dict[str, Any]] = []
        cursor = 1 if self.pagination_style == "page" else 0

        while True:
            req_params = dict(params or {})
            if self.pagination_style == "page":
                req_params.update({"page": cursor, "page_size": page_size})
            elif self.pagination_style == "offset":
                req_params.update({"offset": cursor, "limit": page_size})
            else:
                raise ValueError(f"Unsupported pagination_style: {self.pagination_style}")

            payload = self._request("GET", endpoint, req_params)
            batch = _extract_by_path(payload, self.data_path)
            if not isinstance(batch, list) or not batch:
                break

            all_records.extend(batch)
            if max_records and len(all_records) >= max_records:
                return all_records[:max_records]
            if len(batch) < page_size:
                break

            cursor += 1 if self.pagination_style == "page" else len(batch)

        return all_records

