import hashlib
import logging
import os
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

log = logging.getLogger("connectors")


class BaseConnector:
    """
    Clase base para conectores de sistemas de origen.
    
    Responsabilidad ÚNICA: obtener datos de APIs.
    NO conoce PostgreSQL, NO inserta en base de datos.
    La persistencia la maneja IngestionService.
    """

    def __init__(self, base_url: str | None = None, verify_ssl: bool = True, timeout: int = 30):
        self.base_url = (base_url or os.getenv("SOURCE_API_URL", "http://localhost:8000")).rstrip("/")
        self.verify_ssl = verify_ssl
        self.timeout = timeout
        self.session = self._create_session()

    def _create_session(self) -> requests.Session:
        session = requests.Session()
        session.verify = self.verify_ssl
        retry_strategy = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        return session

    def _request(self, method: str, endpoint: str, params: dict | None = None) -> dict:
        url = f"{self.base_url}{endpoint}"
        try:
            response = self.session.request(
                method=method,
                url=url,
                params=params,
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.ConnectionError as e:
            log.error("Connection error to %s: %s", url, e)
            raise ConnectionError(f"Cannot connect to {url}. Is the API running?") from e
        except requests.exceptions.Timeout as e:
            log.error("Timeout connecting to %s: %s", url, e)
            raise TimeoutError(f"Request timed out: {url}") from e
        except requests.exceptions.HTTPError as e:
            log.error("HTTP error from %s: %s", url, e)
            raise

    def fetch(self, endpoint: str, params: dict | None = None) -> list[dict[str, Any]]:
        """Obtiene datos de un endpoint. Solo retorna JSON, NO persiste."""
        data = self._request("GET", endpoint, params)
        return data.get("data", [])

    def fetch_paginated(
        self,
        endpoint: str,
        page: int = 1,
        page_size: int = 100,
        params: dict | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        """Obtiene datos con paginación. Retorna (datos, total_disponible)."""
        request_params = params or {}
        request_params.update({"page": page, "page_size": page_size})
        data = self._request("GET", endpoint, request_params)
        return data.get("data", []), data.get("count", 0)

    def fetch_all_paginated(
        self,
        endpoint: str,
        page_size: int = 500,
        params: dict | None = None,
        max_records: int | None = None,
    ) -> list[dict[str, Any]]:
        """Obtiene todos los datos usando paginación automática."""
        all_records = []
        page = 1
        while True:
            records, total = self.fetch_paginated(endpoint, page, page_size, params)
            all_records.extend(records)
            if max_records and len(all_records) >= max_records:
                all_records = all_records[:max_records]
                break
            if not records or len(all_records) >= total:
                break
            page += 1
        return all_records

    def health_check(self) -> bool:
        """Verifica si el sistema origen está disponible."""
        try:
            self._request("GET", "/health")
            return True
        except Exception:
            return False
