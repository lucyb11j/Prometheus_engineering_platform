from pathlib import Path
import time
from typing import Any

from connectors.base_connector import SourceConnector


class PrimaveraXerConnector(SourceConnector):
    """
    Parser nativo de archivos reales Oracle Primavera P6 (.XER).

    El formato XER usa registros delimitados por tabulación:
    - `%T <TABLE_NAME>`: inicio de tabla (PROJECT, PROJWBS, TASK, TASKPRED, RISK)
    - `%F <col1>\\t<col2>...`: definición de columnas
    - `%R <val1>\\t<val2>...`: filas de datos
    """

    source_type: str = "primavera_xer"

    def __init__(self, file_path: str | Path, encoding: str = "latin-1"):
        self.file_path = Path(file_path)
        self.encoding = encoding

    def _parse_tables(self, target_table: str | None = None) -> dict[str, list[dict[str, Any]]]:
        tables: dict[str, list[dict[str, Any]]] = {}
        current_table: str | None = None
        current_fields: list[str] = []

        with self.file_path.open("r", encoding=self.encoding, errors="replace") as fh:
            for raw_line in fh:
                line = raw_line.rstrip("\r\n")
                if not line:
                    continue
                parts = line.split("\t")
                tag = parts[0]

                if tag == "%T" and len(parts) > 1:
                    current_table = parts[1].strip()
                    current_fields = []
                    if target_table is None or current_table == target_table:
                        tables.setdefault(current_table, [])
                elif tag == "%F" and current_table:
                    if target_table is None or current_table == target_table:
                        current_fields = [f.strip() for f in parts[1:]]
                elif tag == "%R" and current_table and current_fields:
                    if target_table is None or current_table == target_table:
                        values = parts[1:]
                        row = {
                            col: (values[i] if i < len(values) and values[i] != "" else None)
                            for i, col in enumerate(current_fields)
                        }
                        tables[current_table].append(row)
                elif tag == "%E":
                    break

        return tables

    def list_tables(self) -> list[str]:
        """Retorna las tablas contenidas en el archivo .XER."""
        return list(self._parse_tables().keys())

    def test_connection(self) -> dict[str, Any]:
        started = time.perf_counter()
        try:
            if not self.file_path.exists() or not self.file_path.is_file():
                raise FileNotFoundError(f"XER file not found: {self.file_path}")
            with self.file_path.open("r", encoding=self.encoding, errors="replace") as fh:
                first_line = fh.readline()
            if not first_line.startswith("ERMHDR"):
                raise ValueError("Invalid Primavera XER header (missing ERMHDR)")
            tables = self.list_tables()
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            return {
                "ok": True,
                "latency_ms": elapsed_ms,
                "detail": f"Valid Primavera XER ({len(tables)} tables): {self.file_path.name}",
            }
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            return {"ok": False, "latency_ms": elapsed_ms, "detail": str(exc)}

    def extract(self, table_name: str = "TASK", limit: int | None = None, **kwargs: Any) -> list[dict[str, Any]]:
        parsed = self._parse_tables(target_table=table_name)
        rows = parsed.get(table_name, [])
        return rows[:limit] if limit is not None else rows
