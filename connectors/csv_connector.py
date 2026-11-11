from pathlib import Path
import time
from typing import Any, Iterator

import pandas as pd

from connectors.base_connector import SourceConnector
from connectors.utils import normalize_dataframe


class CsvConnector(SourceConnector):
    """Conector real para archivos CSV locales (partes diarios, exportaciones ERP/P6)."""

    source_type: str = "csv"

    def __init__(
        self,
        file_path: str | Path,
        delimiter: str = ",",
        encoding: str = "utf-8",
        column_mapping: dict[str, str] | None = None,
        required_columns: list[str] | None = None,
    ):
        self.file_path = Path(file_path)
        self.delimiter = delimiter
        self.encoding = encoding
        self.column_mapping = column_mapping
        self.required_columns = required_columns

    def test_connection(self) -> dict[str, Any]:
        started = time.perf_counter()
        try:
            if not self.file_path.exists() or not self.file_path.is_file():
                raise FileNotFoundError(f"CSV file not found: {self.file_path}")
            header_df = pd.read_csv(
                self.file_path,
                sep=self.delimiter,
                encoding=self.encoding,
                nrows=1,
            )
            normalize_dataframe(
                header_df,
                column_mapping=self.column_mapping,
                required_columns=self.required_columns,
            )
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            return {
                "ok": True,
                "latency_ms": elapsed_ms,
                "detail": f"CSV readable ({len(header_df.columns)} columns): {self.file_path.name}",
            }
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            return {"ok": False, "latency_ms": elapsed_ms, "detail": str(exc)}

    def iter_chunks(self, chunk_size: int = 1000) -> Iterator[list[dict[str, Any]]]:
        """Lee el CSV por bloques para archivos grandes sin saturar memoria."""
        reader = pd.read_csv(
            self.file_path,
            sep=self.delimiter,
            encoding=self.encoding,
            chunksize=chunk_size,
        )
        for chunk in reader:
            yield normalize_dataframe(
                chunk,
                column_mapping=self.column_mapping,
                required_columns=self.required_columns,
            )

    def extract(self, limit: int | None = None, **kwargs: Any) -> list[dict[str, Any]]:
        df = pd.read_csv(
            self.file_path,
            sep=self.delimiter,
            encoding=self.encoding,
            nrows=limit,
        )
        return normalize_dataframe(
            df,
            column_mapping=self.column_mapping,
            required_columns=self.required_columns,
        )

