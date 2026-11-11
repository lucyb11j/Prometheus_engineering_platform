from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator

from connectors.factory import CONNECTOR_REGISTRY

_SENSITIVE_KEYS = {"password", "token", "api_key", "secret", "connection_url"}


def mask_sensitive_config(config: dict[str, Any]) -> dict[str, Any]:
    """Oculta credenciales sensibles antes de exponer configuraciones vía REST."""
    masked: dict[str, Any] = {}
    for key, val in (config or {}).items():
        if key.lower() in _SENSITIVE_KEYS and val:
            masked[key] = "***"
        elif isinstance(val, dict):
            masked[key] = mask_sensitive_config(val)
        else:
            masked[key] = val
    return masked


class DataSourceCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    source_type: str
    description: str | None = None
    connection_config: dict[str, Any] = Field(default_factory=dict)

    @field_validator("source_type")
    @classmethod
    def validate_source_type(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in CONNECTOR_REGISTRY:
            raise ValueError(f"Unsupported source_type '{value}'")
        return normalized


class DataSourceUpdate(BaseModel):
    description: str | None = None
    connection_config: dict[str, Any] | None = None
    is_enabled: bool | None = None


class DataSourceOut(BaseModel):
    source_id: int
    name: str
    source_type: str
    description: str | None = None
    connection_config: dict[str, Any]
    is_enabled: bool
    last_status: str | None = None
    last_checked_at: datetime | None = None
    last_error: str | None = None
    created_by: str
    created_at: datetime


class ConnectionTestResult(BaseModel):
    source_id: int
    source_name: str
    source_type: str
    ok: bool
    latency_ms: float
    detail: str


class SourcePreviewResult(BaseModel):
    source_id: int
    source_name: str
    row_count: int
    records: list[dict[str, Any]]

