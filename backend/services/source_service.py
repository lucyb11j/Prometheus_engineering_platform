from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.models.platform_models import DataSourceRegistry
from backend.schemas.sources import (
    ConnectionTestResult,
    DataSourceCreate,
    DataSourceOut,
    DataSourceUpdate,
    SourcePreviewResult,
    mask_sensitive_config,
)
from connectors.factory import create_connector


def to_source_out(row: DataSourceRegistry) -> DataSourceOut:
    return DataSourceOut(
        source_id=row.source_id,
        name=row.name,
        source_type=row.source_type,
        description=row.description,
        connection_config=mask_sensitive_config(row.connection_config),
        is_enabled=row.is_enabled,
        last_status=row.last_status,
        last_checked_at=row.last_checked_at,
        last_error=row.last_error,
        created_by=row.created_by,
        created_at=row.created_at,
    )


def _get_source_or_404(db: Session, source_id: int) -> DataSourceRegistry:
    row = db.query(DataSourceRegistry).filter(DataSourceRegistry.source_id == source_id).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Data source not found")
    return row


def register_source(db: Session, payload: DataSourceCreate, actor: str) -> DataSourceOut:
    existing = db.query(DataSourceRegistry).filter(DataSourceRegistry.name == payload.name).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Data source '{payload.name}' already exists",
        )

    row = DataSourceRegistry(
        name=payload.name,
        source_type=payload.source_type,
        description=payload.description,
        connection_config=payload.connection_config,
        is_enabled=True,
        last_status="REGISTERED",
        created_by=actor,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return to_source_out(row)


def list_sources(db: Session, include_disabled: bool = True) -> list[DataSourceOut]:
    query = db.query(DataSourceRegistry)
    if not include_disabled:
        query = query.filter(DataSourceRegistry.is_enabled.is_(True))
    rows = query.order_by(DataSourceRegistry.source_id.asc()).all()
    return [to_source_out(r) for r in rows]


def update_source(db: Session, source_id: int, payload: DataSourceUpdate) -> DataSourceOut:
    row = _get_source_or_404(db, source_id)
    if payload.description is not None:
        row.description = payload.description
    if payload.connection_config is not None:
        row.connection_config = payload.connection_config
    if payload.is_enabled is not None:
        row.is_enabled = payload.is_enabled
    db.commit()
    db.refresh(row)
    return to_source_out(row)


def disable_source(db: Session, source_id: int) -> DataSourceOut:
    row = _get_source_or_404(db, source_id)
    row.is_enabled = False
    row.last_status = "DISABLED"
    db.commit()
    db.refresh(row)
    return to_source_out(row)


def test_source_connection(db: Session, source_id: int) -> ConnectionTestResult:
    row = _get_source_or_404(db, source_id)
    try:
        connector = create_connector(row.source_type, row.connection_config)
        result = connector.test_connection()
    except Exception as exc:
        result = {"ok": False, "latency_ms": 0.0, "detail": str(exc)}

    row.last_checked_at = datetime.now(timezone.utc)
    row.last_status = "ONLINE" if result["ok"] else "ERROR"
    row.last_error = None if result["ok"] else result["detail"]
    db.commit()

    return ConnectionTestResult(
        source_id=row.source_id,
        source_name=row.name,
        source_type=row.source_type,
        ok=bool(result["ok"]),
        latency_ms=float(result["latency_ms"]),
        detail=str(result["detail"]),
    )


def preview_source(
    db: Session,
    source_id: int,
    limit: int = 10,
    extract_params: dict[str, Any] | None = None,
) -> SourcePreviewResult:
    row = _get_source_or_404(db, source_id)
    if not row.is_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot preview a disabled data source",
        )
    try:
        connector = create_connector(row.source_type, row.connection_config)
        records = connector.preview(limit=limit, **(extract_params or {}))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Source preview failed: {exc}",
        ) from exc

    return SourcePreviewResult(
        source_id=row.source_id,
        source_name=row.name,
        row_count=len(records),
        records=records,
    )

