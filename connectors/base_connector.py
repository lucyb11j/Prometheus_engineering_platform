from abc import ABC, abstractmethod
import logging
import os
import time
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from requests.auth import HTTPBasicAuth
from urllib3.util.retry import Retry

log = logging.getLogger("connectors")


class SourceConnector(ABC):
    """
    Interfaz común para todos los conectores de fuentes de datos (simuladas o reales).

    Responsabilidad ÚNICA: probar conectividad y extraer registros normalizados
    como `list[dict[str, Any]]`. La persistencia en el Data Warehouse la maneja
    exclusivamente IngestionService.
    """

    source_type: str = "generic"

    @abstractmethod
    def test_connection(self) -> dict[str, Any]:
        """Verifica conectividad y devuelve {"ok": bool, "latency_ms": float, "detail": str}."""

    @abstractmethod
    def extract(self, **kwargs: Any) -> list[dict[str, Any]]:
        """Extrae registros de la fuente origen y retorna una lista de diccionarios."""

    def preview(self, limit: int = 10, **kwargs: Any) -> list[dict[str, Any]]:
        """Retorna una muestra acotada de registros para inspección/validación."""
        records = self.extract(**kwargs)
        return records[:limit]


class BaseConnector(SourceConnector):
    """
    Clase base para conectores REST/HTTP (tanto simuladores internos como APIs externas reales).

    Soporta:
    - Reintentos con backoff exponencial (429, 5xx)
    - Autenticación configurable: none, bearer, api_key, basic
    - Paginación y health check estándar
    """

    source_type: str = "rest_api"

    def __init__(
        self,
        base_url: str | None = None,
        verify_ssl: bool = True,
        timeout: int = 30,
        auth_type: str | None = None,
        auth_config: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        health_endpoint: str = "/health",
    ):
        self.base_url = (base_url or os.getenv("SOURCE_API_URL", "http://localhost:8000")).rstrip("/")
        self.verify_ssl = verify_ssl
        self.timeout = timeout
        self.auth_type = auth_type.lower() if auth_type else None
        self.auth_config = auth_config or {}
        self.default_headers = dict(headers or {})
        self.health_endpoint = health_endpoint
        self.session = self._create_session()

    def _create_session(self) -> requests.Session:
        session = requests.Session()
        session.verify = self.verify_ssl
        if self.default_headers:
            session.headers.update(self.default_headers)

        self._apply_auth(session)

        retry_strategy = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        return session

    def _apply_auth(self, session: requests.Session) -> None:
        if not self.auth_type or self.auth_type == "none":
            return

        if self.auth_type == "bearer":
            token = self.auth_config.get("token", "")
            if token:
                session.headers["Authorization"] = f"Bearer {token}"
        elif self.auth_type == "api_key":
            key = self.auth_config.get("api_key", "")
            location = self.auth_config.get("in", "header").lower()
            name = self.auth_config.get("name", "X-API-Key")
            if key and location == "header":
                session.headers[name] = key
        elif self.auth_type == "basic":
            username = self.auth_config.get("username", "")
            password = self.auth_config.get("password", "")
            session.auth = HTTPBasicAuth(username, password)
        else:
            raise ValueError(f"Unsupported auth_type: {self.auth_type}")

    def _request(self, method: str, endpoint: str, params: dict | None = None) -> dict[str, Any] | list[Any]:
        url = f"{self.base_url}{endpoint}" if endpoint.startswith("/") else f"{self.base_url}/{endpoint}"
        request_params = dict(params) if params else {}
        if self.auth_type == "api_key" and self.auth_config.get("in", "header").lower() == "query":
            param_name = self.auth_config.get("name", "api_key")
            request_params.setdefault(param_name, self.auth_config.get("api_key", ""))

        try:
            response = self.session.request(
                method=method,
                url=url,
                params=request_params or None,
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
        if isinstance(data, list):
            return data
        return data.get("data", [])

    def fetch_paginated(
        self,
        endpoint: str,
        page: int = 1,
        page_size: int = 100,
        params: dict | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        """Obtiene datos con paginación. Retorna (datos, total_disponible)."""
        request_params = dict(params) if params else {}
        request_params.update({"page": page, "page_size": page_size})
        data = self._request("GET", endpoint, request_params)
        if isinstance(data, list):
            return data, len(data)
        total = data.get("total_available", data.get("count", 0))
        return data.get("data", []), total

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

    def extract(self, endpoint: str = "/", params: dict | None = None, paginated: bool = False, **kwargs: Any) -> list[dict[str, Any]]:
        """Implementación estándar de extract() para fuentes REST."""
        if paginated:
            return self.fetch_all_paginated(endpoint, params=params, **kwargs)
        return self.fetch(endpoint, params=params)

    def test_connection(self) -> dict[str, Any]:
        """Verifica conectividad con latencia y detalle diagnóstico."""
        started = time.perf_counter()
        try:
            self._request("GET", self.health_endpoint)
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            return {
                "ok": True,
                "latency_ms": elapsed_ms,
                "detail": f"Connected to {self.base_url}{self.health_endpoint}",
            }
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            return {
                "ok": False,
                "latency_ms": elapsed_ms,
                "detail": str(exc),
            }

    def health_check(self) -> bool:
        """Verifica si el sistema origen está disponible."""
        return bool(self.test_connection()["ok"])
