import math
from datetime import date, datetime
from typing import Any

import pandas as pd


def clean_scalar(value: Any) -> Any:
    """Convierte NaN/NaT/pandas timestamps a valores Python serializables en JSON/SQL."""
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    if pd.isna(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime().isoformat()
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def normalize_dataframe(
    df: pd.DataFrame,
    column_mapping: dict[str, str] | None = None,
    required_columns: list[str] | None = None,
) -> list[dict[str, Any]]:
    """
    Aplica mapeo de columnas, valida columnas obligatorias y normaliza filas a dicts.
    """
    working = df.copy()
    working.columns = [str(col).strip() for col in working.columns]

    if column_mapping:
        working = working.rename(columns=column_mapping)

    if required_columns:
        missing = [col for col in required_columns if col not in working.columns]
        if missing:
            raise ValueError(f"Missing required columns: {missing}")

    records = working.to_dict(orient="records")
    return [{k: clean_scalar(v) for k, v in row.items()} for row in records]

