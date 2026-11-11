from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.core.security import require_roles
from backend.models.platform_models import PlatformUser
from backend.schemas.common import ApiResponse
from backend.schemas.etl import (
    DataQualityLogOut,
    EtlExecutionOut,
    EtlTriggerRequest,
    EtlTriggerResponse,
)
from backend.services.etl_service import (
    get_job_status,
    launch_etl_pipeline,
    list_data_quality_logs,
    list_etl_history,
)

router = APIRouter(prefix="/etl", tags=["ETL Management (E04)"])


@router.post("/run", response_model=ApiResponse[EtlTriggerResponse], status_code=status.HTTP_202_ACCEPTED)
def run_etl(
    payload: EtlTriggerRequest,
    db: Session = Depends(get_db),
    current_user: PlatformUser = Depends(require_roles("Admin", "Engineer")),
):
    """US-015: Ejecuta el pipeline ETL Medallion en segundo plano."""
    job = launch_etl_pipeline(db, mode=payload.mode, stages=payload.stages, actor=current_user.username)
    return ApiResponse(data=job, message="ETL pipeline launched")


@router.get("/jobs/{job_id}", response_model=ApiResponse[dict])
def etl_job_status(
    job_id: str,
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles("Admin", "Engineer", "Director")),
):
    """US-017: Consulta el estado en vivo de un job lanzado por la API."""
    info = get_job_status(db, job_id)
    if info is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ETL job not found")
    return ApiResponse(data=info, message="ETL job status")


@router.get("/history", response_model=ApiResponse[list[EtlExecutionOut]])
def etl_history(
    limit: int = Query(default=30, ge=1, le=200),
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles("Admin", "Engineer", "Director", "Analyst")),
):
    """US-017 / US-019: Historial de ejecuciones desde audit.etl_execution_log."""
    rows = list_etl_history(db, limit=limit)
    return ApiResponse(data=rows, message=f"{len(rows)} execution records")


@router.get("/quality", response_model=ApiResponse[list[DataQualityLogOut]])
def etl_quality(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles("Admin", "Engineer", "Director", "Analyst")),
):
    """US-020: Métricas recientes de reglas de calidad de datos."""
    rows = list_data_quality_logs(db, limit=limit)
    return ApiResponse(data=rows, message=f"{len(rows)} quality checks")


@router.get("/sync-state", response_model=ApiResponse[list[dict]])
def etl_sync_state(
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles("Admin", "Engineer", "Director", "Analyst")),
):
    """Retorna el volumen sincronizado por sistema origen desde audit.sync_state."""
    rows = db.execute(
        text("""
            SELECT
                source_system,
                last_sync_status,
                COALESCE(records_synced, 0)::int AS records_synced,
                last_sync_timestamp::text AS last_sync_timestamp
            FROM audit.sync_state
            ORDER BY records_synced DESC
        """)
    ).mappings().all()
    return ApiResponse(data=[dict(r) for r in rows], message="Sync state loaded")

