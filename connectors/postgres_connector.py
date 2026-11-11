import re
import time
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from connectors.base_connector import SourceConnector
from connectors.utils import clean_scalar

_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)?$")
_FORBIDDEN_SQL_RE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE)\b",
    re.IGNORECASE,
)


class PostgresSourceConnector(SourceConnector):
    """
    Conector real de solo lectura hacia bases de datos PostgreSQL externas
    (ERP, CMMS, SCADA historian u otras instancias operacionales).
    """

    source_type: str = "postgres"

    def __init__(
        self,
        connection_url: str | None = None,
        host: str = "localhost",
        port: int = 5432,
        dbname: str = "postgres",
        user: str = "postgres",
        password: str = "",
        connect_timeout: int = 10,
    ):
        if connection_url:
            self.connection_url = connection_url
        else:
            self.connection_url = f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{dbname}"
        self.connect_timeout = connect_timeout
        self._engine: Engine | None = None

    def _get_engine(self) -> Engine:
        if self._engine is None:
            self._engine = create_engine(
                self.connection_url,
                pool_pre_ping=True,
                connect_args={"connect_timeout": self.connect_timeout},
            )
        return self._engine

    @staticmethod
    def _validate_identifier(identifier: str) -> str:
        if not _IDENTIFIER_RE.match(identifier):
            raise ValueError(f"Unsafe SQL identifier: {identifier}")
        return identifier

    @staticmethod
    def _validate_readonly_query(query: str) -> str:
        stripped = query.strip().rstrip(";")
        upper = stripped.upper()
        if not (upper.startswith("SELECT") or upper.startswith("WITH")):
            raise ValueError("Custom query must be a read-only SELECT or WITH statement")
        if _FORBIDDEN_SQL_RE.search(stripped):
            raise ValueError("Custom query contains forbidden write/DDL keywords")
        return stripped

    def test_connection(self) -> dict[str, Any]:
        started = time.perf_counter()
        try:
            with self._get_engine().connect() as conn:
                conn.execute(text("SELECT 1"))
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            return {
                "ok": True,
                "latency_ms": elapsed_ms,
                "detail": "PostgreSQL external source reachable",
            }
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            return {"ok": False, "latency_ms": elapsed_ms, "detail": str(exc)}

    def extract(
        self,
        table: str | None = None,
        query: str | None = None,
        watermark_column: str | None = None,
        last_watermark: Any = None,
        limit: int | None = None,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        if not table and not query:
            raise ValueError("Either 'table' or 'query' must be provided")

        params: dict[str, Any] = {}
        if query:
            sql_str = self._validate_readonly_query(query)
        else:
            safe_table = self._validate_identifier(str(table))
            sql_str = f"SELECT * FROM {safe_table}"
            if watermark_column and last_watermark is not None:
                safe_col = self._validate_identifier(watermark_column)
                sql_str += f" WHERE {safe_col} > :last_watermark ORDER BY {safe_col} ASC"
                params["last_watermark"] = last_watermark
            elif watermark_column:
                safe_col = self._validate_identifier(watermark_column)
                sql_str += f" ORDER BY {safe_col} ASC"

        if limit is not None:
            sql_str = f"SELECT * FROM ({sql_str}) AS sub LIMIT :limit"
            params["limit"] = int(limit)

        with self._get_engine().connect() as conn:
            result = conn.execute(text(sql_str), params)
            columns = list(result.keys())
            rows = result.fetchall()

        return [
            {col: clean_scalar(val) for col, val in zip(columns, row)}
            for row in rows
        ]

    def close(self) -> None:
        if self._engine is not None:
            self._engine.dispose()
            self._engine = None

