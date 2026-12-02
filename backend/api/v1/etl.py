from datetime import datetime, timezone
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.core.security import require_roles
from backend.models.platform_models import EtlSchedule, PlatformUser
from backend.schemas.common import ApiResponse
from backend.schemas.etl import (
    DataQualityLogOut,
    EtlExecutionOut,
    EtlTriggerRequest,
    EtlTriggerResponse,
)
from backend.services.dlq_service import (
    enqueue_dlq_entry,
    list_dlq_entries,
    retry_dlq_entry,
    sync_quarantine_to_dlq,
)
from backend.services.etl_service import (
    get_job_status,
    launch_etl_pipeline,
    list_data_quality_logs,
    list_etl_history,
)

logger = logging.getLogger("prometheus.api.etl")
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


class ScheduleCreateIn(BaseModel):
    name: str = Field(..., min_length=3, max_length=120)
    cron_expression: str = Field(default="0 5 * * *", min_length=5, max_length=64)
    mode: str = Field(default="api", max_length=32)
    sla_deadline: str = Field(default="06:00", max_length=16)


@router.get("/observability", response_model=ApiResponse[dict])
def etl_observability(
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles("Admin", "Engineer", "Director", "Analyst")),
):
    """Observabilidad ETL completa: Tasa de rechazo (<1.5% SLA), frescura vs 06:00 AM, cuarentena, linaje y cron."""
    # 1. Tasa de rechazo global
    exec_agg = db.execute(
        text("""
            SELECT
                COALESCE(SUM(records_processed), 0)::bigint AS total_processed,
                COALESCE(SUM(records_rejected), 0)::bigint AS total_rejected
            FROM audit.etl_execution_log
        """)
    ).mappings().first()
    total_proc = int(exec_agg["total_processed"]) if exec_agg else 0
    total_rej = int(exec_agg["total_rejected"]) if exec_agg else 0

    quarantined_rows = []
    quarantine_count = 0
    try:
        quarantine_count = int(db.execute(text("SELECT COUNT(*) FROM audit.rejected_records")).scalar() or 0)
        q_rows = db.execute(
            text("""
                SELECT rejection_id, execution_id::text, source_table, record_id, rejection_reason, rejected_at::text
                FROM audit.rejected_records
                ORDER BY rejected_at DESC
                LIMIT 30
            """)
        ).mappings().all()
        quarantined_rows = [dict(r) for r in q_rows]
    except SQLAlchemyError as exc:
        logger.warning("Could not query audit.rejected_records: %s", exc)
        db.rollback()

    effective_rejected = max(total_rej, quarantine_count)
    denom = max(total_proc + effective_rejected, 1)
    rejection_rate_pct = round((effective_rejected / denom) * 100.0, 3)

    # 2. Frescura de datos por sistema origen vs SLA 06:00 AM
    now_utc = datetime.now(timezone.utc)
    sync_rows = db.execute(
        text("""
            SELECT
                source_system,
                last_sync_status,
                COALESCE(records_synced, 0)::int AS records_synced,
                last_sync_timestamp
            FROM audit.sync_state
            ORDER BY last_sync_timestamp DESC NULLS LAST
        """)
    ).mappings().all()

    freshness = []
    for s in sync_rows:
        ts = s["last_sync_timestamp"]
        if ts is not None:
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            age_hours = round(max((now_utc - ts).total_seconds() / 3600.0, 0.0), 1)
            sla_ok = age_hours <= 24.0
        else:
            age_hours = None
            sla_ok = False
        freshness.append(
            {
                "source_system": s["source_system"],
                "last_sync_status": s["last_sync_status"],
                "records_synced": s["records_synced"],
                "last_sync_timestamp": ts.isoformat() if ts else None,
                "age_hours": age_hours,
                "sla_target": "06:00 AM (<24h)",
                "within_sla": sla_ok,
            }
        )

    # 3. Linaje Medallion (conteo de tablas por capa)
    lineage_counts = db.execute(
        text("""
            SELECT table_schema AS layer, COUNT(*)::int AS objects_count
            FROM information_schema.tables
            WHERE table_schema IN ('raw', 'trusted', 'curated', 'audit')
            GROUP BY table_schema
        """)
    ).mappings().all()
    layer_map = {r["layer"]: r["objects_count"] for r in lineage_counts}
    lineage_layers = [
        {"layer": "raw", "label": "1. Bronze (Raw)", "objects": layer_map.get("raw", 0), "description": "Ingesta cruda ERP, Primavera P6, SCADA, HR"},
        {"layer": "trusted", "label": "2. Silver (Trusted)", "objects": layer_map.get("trusted", 0), "description": "Limpieza, deduplicación y reglas de calidad"},
        {"layer": "curated", "label": "3. Gold (Curated / Star)", "objects": layer_map.get("curated", 0), "description": "Dimensiones SCD2, Hechos y Marts EVM (dbt)"},
        {"layer": "audit", "label": "4. Governance (Audit)", "objects": layer_map.get("audit", 0), "description": "Linaje, SLA, cuarentena y logs de ejecución"},
    ]

    # 4. Programación de Schedules (Cron)
    schedules = db.query(EtlSchedule).order_by(EtlSchedule.schedule_id.asc()).all()
    if not schedules:
        defaults = [
            EtlSchedule(name="Ingesta Diaria Medallion (SLA 06:00)", cron_expression="0 5 * * *", mode="api", is_enabled=True, sla_deadline="06:00", created_by="system"),
            EtlSchedule(name="Reentrenamiento Semanal ML + Drift", cron_expression="0 3 * * 1", mode="ml_train", is_enabled=True, sla_deadline="06:00", created_by="system"),
        ]
        db.add_all(defaults)
        db.commit()
        schedules = db.query(EtlSchedule).order_by(EtlSchedule.schedule_id.asc()).all()

    schedule_list = [
        {
            "schedule_id": sc.schedule_id,
            "name": sc.name,
            "cron_expression": sc.cron_expression,
            "mode": sc.mode,
            "is_enabled": sc.is_enabled,
            "sla_deadline": sc.sla_deadline,
            "created_by": sc.created_by,
        }
        for sc in schedules
    ]

    return ApiResponse(
        data={
            "rejection_summary": {
                "total_processed": total_proc,
                "total_rejected": effective_rejected,
                "rejection_rate_pct": rejection_rate_pct,
                "sla_threshold_pct": 1.5,
                "within_sla": rejection_rate_pct <= 1.5,
            },
            "freshness": freshness,
            "quarantined_records": quarantined_rows,
            "quarantine_count": quarantine_count,
            "lineage_layers": lineage_layers,
            "dbt_docs_command": "cd dbt_project && dbt docs generate && dbt docs serve --port 8081",
            "schedules": schedule_list,
        },
        message="ETL observability loaded",
    )


@router.post("/schedules", response_model=ApiResponse[dict], status_code=status.HTTP_201_CREATED)
def create_etl_schedule(
    payload: ScheduleCreateIn,
    db: Session = Depends(get_db),
    current_user: PlatformUser = Depends(require_roles("Admin", "Engineer")),
):
    """Crea una nueva programación Cron para el orquestador ETL."""
    if db.query(EtlSchedule).filter(EtlSchedule.name == payload.name).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Schedule name already exists")
    sc = EtlSchedule(
        name=payload.name,
        cron_expression=payload.cron_expression,
        mode=payload.mode,
        sla_deadline=payload.sla_deadline,
        is_enabled=True,
        created_by=current_user.username,
    )
    db.add(sc)
    db.commit()
    db.refresh(sc)
    return ApiResponse(
        data={
            "schedule_id": sc.schedule_id,
            "name": sc.name,
            "cron_expression": sc.cron_expression,
            "mode": sc.mode,
            "is_enabled": sc.is_enabled,
            "sla_deadline": sc.sla_deadline,
        },
        message="ETL schedule created",
    )


@router.patch("/schedules/{schedule_id}/toggle", response_model=ApiResponse[dict])
def toggle_etl_schedule(
    schedule_id: int,
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles("Admin", "Engineer")),
):
    """Activa o pausa una programación Cron de ETL."""
    sc = db.query(EtlSchedule).filter(EtlSchedule.schedule_id == schedule_id).first()
    if not sc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found")
    sc.is_enabled = not sc.is_enabled
    db.commit()
    return ApiResponse(
        data={"schedule_id": sc.schedule_id, "is_enabled": sc.is_enabled},
        message="ETL schedule toggled",
    )


class DlqCreateIn(BaseModel):
    source_system: str = Field(..., min_length=2, max_length=64)
    entity_type: str = Field(..., min_length=2, max_length=64)
    record_id: str | None = None
    payload: dict = Field(default_factory=dict)
    error_message: str = Field(..., min_length=3)


@router.get("/dlq", response_model=ApiResponse[list[dict]])
def get_dlq_entries(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles("Admin", "Engineer", "Director", "Analyst")),
):
    """R1: Lista registros en la Dead-Letter Queue (DLQ) con contador de reintentos y backoff."""
    items = list_dlq_entries(db, status_filter=status_filter, limit=limit)
    return ApiResponse(data=items, message=f"{len(items)} DLQ entries returned")


@router.post("/dlq", response_model=ApiResponse[dict], status_code=status.HTTP_201_CREATED)
def create_dlq_entry(
    payload: DlqCreateIn,
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles("Admin", "Engineer")),
):
    """R1: Encola un registro fallido en la Dead-Letter Queue para reprocesamiento."""
    entry = enqueue_dlq_entry(
        db,
        source_system=payload.source_system,
        entity_type=payload.entity_type,
        record_id=payload.record_id,
        payload=payload.payload,
        error_message=payload.error_message,
    )
    return ApiResponse(data=entry, message="Record enqueued to DLQ")


@router.post("/dlq/{dlq_id}/retry", response_model=ApiResponse[dict])
def retry_dlq(
    dlq_id: int,
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles("Admin", "Engineer")),
):
    """R1: Reintenta reprocesar un registro DLQ con backoff exponencial."""
    res = retry_dlq_entry(db, dlq_id)
    if res is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="DLQ entry not found")
    return ApiResponse(data=res, message=f"DLQ entry {dlq_id} status: {res['status']}")


@router.post("/dlq/sync-quarantine", response_model=ApiResponse[dict])
def sync_dlq_from_quarantine(
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles("Admin", "Engineer")),
):
    """R1: Importa registros en cuarentena (audit.rejected_records) hacia la DLQ."""
    imported = sync_quarantine_to_dlq(db)
    return ApiResponse(data={"imported_count": imported}, message=f"{imported} records imported to DLQ")

