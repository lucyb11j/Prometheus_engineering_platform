from pathlib import Path
import time
from typing import Any

import openpyxl
import pandas as pd

from connectors.base_connector import SourceConnector
from connectors.utils import normalize_dataframe


class ExcelConnector(SourceConnector):
    """Conector real para libros Excel (.xlsx/.xlsm) de ingeniería, costos y presupuestos."""

    source_type: str = "excel"

    def __init__(
        self,
        file_path: str | Path,
        sheet_name: str | int = 0,
        header_row: int = 0,
        column_mapping: dict[str, str] | None = None,
        required_columns: list[str] | None = None,
    ):
        self.file_path = Path(file_path)
        self.sheet_name = sheet_name
        self.header_row = header_row
        self.column_mapping = column_mapping
        self.required_columns = required_columns

    def list_sheets(self) -> list[str]:
        """Lista los nombres de las hojas disponibles en el archivo Excel."""
        wb = openpyxl.load_workbook(self.file_path, read_only=True, data_only=True)
        try:
            return list(wb.sheetnames)
        finally:
            wb.close()

    def test_connection(self) -> dict[str, Any]:
        started = time.perf_counter()
        try:
            if not self.file_path.exists() or not self.file_path.is_file():
                raise FileNotFoundError(f"Excel file not found: {self.file_path}")
            sheets = self.list_sheets()
            if isinstance(self.sheet_name, str) and self.sheet_name not in sheets:
                raise ValueError(f"Sheet '{self.sheet_name}' not found. Available: {sheets}")
            header_df = pd.read_excel(
                self.file_path,
                sheet_name=self.sheet_name,
                header=self.header_row,
                nrows=1,
                engine="openpyxl",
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
                "detail": f"Excel readable (sheets={len(sheets)}): {self.file_path.name}",
            }
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            return {"ok": False, "latency_ms": elapsed_ms, "detail": str(exc)}

    def extract(self, limit: int | None = None, **kwargs: Any) -> list[dict[str, Any]]:
        df = pd.read_excel(
            self.file_path,
            sheet_name=self.sheet_name,
            header=self.header_row,
            nrows=limit,
            engine="openpyxl",
        )
        return normalize_dataframe(
            df,
            column_mapping=self.column_mapping,
            required_columns=self.required_columns,
        )

