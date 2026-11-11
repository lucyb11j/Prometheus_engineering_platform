from typing import Any

from fastapi import APIRouter, Body, Depends, Query, status
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.core.security import require_roles
from backend.models.platform_models import PlatformUser
from backend.schemas.common import ApiResponse
from backend.schemas.sources import (
    ConnectionTestResult,
    DataSourceCreate,
    DataSourceOut,
    DataSourceUpdate,
    SourcePreviewResult,
)
from backend.services.source_service import (
    disable_source,
    list_sources,
    preview_source,
    register_source,
    test_source_connection,
    update_source,
)

router = APIRouter(prefix="/sources", tags=["Data Source Management (E03)"])


@router.get("", response_model=ApiResponse[list[DataSourceOut]])
def get_sources(
    include_disabled: bool = Query(default=True),
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles("Admin", "Engineer", "Director", "Analyst")),
):
    """US-012: Lista fuentes de datos registradas y su último estado."""
    items = list_sources(db, include_disabled=include_disabled)
    return ApiResponse(data=items, message=f"{len(items)} data sources")


@router.post("", response_model=ApiResponse[DataSourceOut], status_code=status.HTTP_201_CREATED)
def post_source(
    payload: DataSourceCreate,
    db: Session = Depends(get_db),
    current_user: PlatformUser = Depends(require_roles("Admin", "Engineer")),
):
    """US-010: Registra una fuente de datos real o simulada."""
    created = register_source(db, payload, actor=current_user.username)
    return ApiResponse(data=created, message="Data source registered")


@router.put("/{source_id}", response_model=ApiResponse[DataSourceOut])
def put_source(
    source_id: int,
    payload: DataSourceUpdate,
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles("Admin", "Engineer")),
):
    """US-013: Modifica parámetros de conexión o estado de una fuente."""
    updated = update_source(db, source_id, payload)
    return ApiResponse(data=updated, message="Data source updated")


@router.delete("/{source_id}", response_model=ApiResponse[DataSourceOut])
def delete_source(
    source_id: int,
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles("Admin", "Engineer")),
):
    """US-014: Deshabilita una fuente de datos."""
    disabled = disable_source(db, source_id)
    return ApiResponse(data=disabled, message="Data source disabled")


@router.post("/{source_id}/test-connection", response_model=ApiResponse[ConnectionTestResult])
def post_test_connection(
    source_id: int,
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles("Admin", "Engineer")),
):
    """US-011: Prueba conectividad real contra la fuente registrada usando su conector."""
    result = test_source_connection(db, source_id)
    msg = "Connection successful" if result.ok else "Connection failed"
    return ApiResponse(success=result.ok, data=result, message=msg)


@router.post("/{source_id}/preview", response_model=ApiResponse[SourcePreviewResult])
def post_preview_source(
    source_id: int,
    limit: int = Query(default=10, ge=1, le=100),
    extract_params: dict[str, Any] | None = Body(default=None),
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles("Admin", "Engineer")),
):
    """Extrae una muestra acotada de registros sin persistir en staging."""
    preview = preview_source(db, source_id, limit=limit, extract_params=extract_params)
    return ApiResponse(data=preview, message=f"Previewed {preview.row_count} records")

