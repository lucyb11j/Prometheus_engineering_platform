import base64
from datetime import datetime, timezone
import logging
from pathlib import Path
import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.core.security import require_roles
from backend.models.platform_models import (
    AlertAcknowledgement,
    DataSourceRegistry,
    EtlDlqEntry,
    EtlJobRecord,
    EtlSchedule,
    PlatformUser,
    UserActivityAudit,
)
from backend.schemas.common import ApiResponse
from backend.services.auth_service import record_user_audit
from ml.digital_twin import build_digital_twin_snapshot
from ml.features import load_project_features
from ml.models import compute_model_drift
from ml.registry import list_model_run_history, list_registered_models
from pipelines.ml_training_pipeline import run_ml_training_pipeline

logger = logging.getLogger("prometheus.superadmin")
router = APIRouter(prefix="/superadmin", tags=["SuperAdmin Platform Operations"])

_UPLOAD_DIR = Path(__file__).resolve().parents[3] / "data" / "uploads"
_ALLOWED_EXTS = {".csv", ".xlsx", ".xls", ".xer", ".json"}


class FileUploadIngestIn(BaseModel):
    name: str = Field(..., min_length=3, max_length=120)
    filename: str = Field(..., min_length=3, max_length=200)
    source_type: str = Field(default="csv", max_length=32)
    target_table: str | None = Field(default=None, max_length=120)
    content_base64: str = Field(..., min_length=4)


@router.get("/overview", response_model=ApiResponse[dict])
def superadmin_platform_overview(
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles("SuperAdmin")),
):
    """
    Consola Exclusiva de SuperAdmin:
    1. Verificación de data, fechas de subidas y modificaciones (sync_state + data_sources + tablas curated).
    2. Fallos de plataforma (ETL jobs/logs fallidos, cuarentena, DLQ, fallos auth/MFA).
    3. Tiempos de ejecución y estado técnico de ETL, Machine Learning (runs/drift) y Gemelo Digital SCADA.
    4. Jerarquía Multi-Admin por organización y distribución de tipos de usuario.
    """
    now_utc = datetime.now(timezone.utc)

    # 1. Verificación de Data, Fechas de Subidas y Modificaciones
    sync_rows = db.execute(
        text("""
            SELECT
                source_system,
                last_sync_status,
                COALESCE(records_synced, 0)::int AS records_synced,
                last_sync_timestamp,
                updated_at
            FROM audit.sync_state
            ORDER BY updated_at DESC NULLS LAST, last_sync_timestamp DESC NULLS LAST
        """)
    ).mappings().all()

    data_verification = []
    for s in sync_rows:
        ts = s["last_sync_timestamp"]
        if ts is not None and ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        upd = s["updated_at"]
        if upd is not None and upd.tzinfo is None:
            upd = upd.replace(tzinfo=timezone.utc)
        age_h = round(max((now_utc - ts).total_seconds() / 3600.0, 0.0), 1) if ts else None
        data_verification.append(
            {
                "source_system": s["source_system"],
                "status": s["last_sync_status"],
                "records_synced": s["records_synced"],
                "last_upload_at": ts.isoformat() if ts else None,
                "last_modified_at": upd.isoformat() if upd else (ts.isoformat() if ts else None),
                "age_hours": age_h,
            }
        )

    sources = db.query(DataSourceRegistry).order_by(DataSourceRegistry.updated_at.desc()).all()
    sources_audit = [
        {
            "source_id": src.source_id,
            "name": src.name,
            "source_type": src.source_type,
            "is_enabled": src.is_enabled,
            "last_status": src.last_status,
            "last_error": src.last_error,
            "created_by": src.created_by,
            "created_at": src.created_at.isoformat() if src.created_at else None,
            "updated_at": src.updated_at.isoformat() if src.updated_at else None,
            "last_checked_at": src.last_checked_at.isoformat() if src.last_checked_at else None,
        }
        for src in sources
    ]

    # 2. Tiempos de ejecución y fallos ETL
    etl_exec_rows = db.execute(
        text("""
            SELECT
                execution_id::text,
                pipeline_name,
                stage_name,
                source_system,
                status,
                started_at::text,
                completed_at::text,
                COALESCE(duration_seconds, 0)::float AS duration_seconds,
                COALESCE(records_processed, 0)::int AS records_processed,
                COALESCE(records_rejected, 0)::int AS records_rejected,
                error_message
            FROM audit.etl_execution_log
            ORDER BY started_at DESC
            LIMIT 25
        """)
    ).mappings().all()
    etl_timings = [dict(r) for r in etl_exec_rows]
    etl_failures = [r for r in etl_timings if str(r.get("status", "")).upper() not in ("SUCCESS", "OK", "COMPLETED")]

    failed_jobs = (
        db.query(EtlJobRecord)
        .filter(EtlJobRecord.status.in_(["FAILED", "INTERRUPTED", "ERROR"]))
        .order_by(EtlJobRecord.started_at.desc())
        .limit(15)
        .all()
    )
    dlq_pending = db.query(EtlDlqEntry).filter(EtlDlqEntry.status.in_(["PENDING", "RETRYING", "DEAD"])).count()
    quarantine_count = 0
    try:
        quarantine_count = int(db.execute(text("SELECT COUNT(*) FROM audit.rejected_records")).scalar() or 0)
    except SQLAlchemyError:
        db.rollback()

    auth_failures = (
        db.query(UserActivityAudit)
        .filter(UserActivityAudit.action.in_(["LOGIN_FAILED", "MFA_FAILED", "LOGIN_BLOCKED"]))
        .order_by(UserActivityAudit.created_at.desc())
        .limit(15)
        .all()
    )

    platform_failures = {
        "failed_etl_stages": len(etl_failures),
        "failed_or_interrupted_jobs": len(failed_jobs),
        "dlq_unresolved": dlq_pending,
        "quarantined_records": quarantine_count,
        "recent_auth_failures": len(auth_failures),
        "etl_errors": etl_failures[:10],
        "job_errors": [
            {
                "job_id": j.job_id,
                "mode": j.mode,
                "status": j.status,
                "triggered_by": j.triggered_by,
                "started_at": j.started_at.isoformat() if j.started_at else None,
                "error_message": j.error_message,
            }
            for j in failed_jobs
        ],
        "auth_errors": [
            {
                "audit_id": a.audit_id,
                "username": a.username,
                "action": a.action,
                "details": a.details,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in auth_failures
        ],
    }

    # 3. Tiempos y salud técnica de Machine Learning (exclusivo SuperAdmin)
    t_ml_start = time.perf_counter()
    projects_df = load_project_features(db)
    drift_report = compute_model_drift(projects_df)
    ml_models = list_registered_models()
    ml_runs = list_model_run_history(limit=15)
    ml_check_ms = round((time.perf_counter() - t_ml_start) * 1000.0, 1)

    ml_monitoring = {
        "models_count": len(ml_models),
        "inference_check_ms": ml_check_ms,
        "drift_status": drift_report.get("overall_status", "HEALTHY"),
        "avg_drift_score": drift_report.get("avg_drift_score", 0.0),
        "models": ml_models,
        "run_history": ml_runs,
    }

    # 4. Estado técnico y tiempos del Gemelo Digital SCADA (exclusivo SuperAdmin)
    t_dt_start = time.perf_counter()
    dt_snapshot = build_digital_twin_snapshot(db)
    dt_compute_ms = round((time.perf_counter() - t_dt_start) * 1000.0, 1)
    ack_count = db.query(AlertAcknowledgement).count()
    schedules_active = db.query(EtlSchedule).filter(EtlSchedule.is_enabled.is_(True)).count()

    digital_twin_monitoring = {
        "snapshot_compute_ms": dt_compute_ms,
        "total_assets": dt_snapshot["summary"]["total_assets"],
        "critical_assets": dt_snapshot["summary"]["critical_assets"],
        "online_sensors": dt_snapshot["summary"].get("online_sensors", 0),
        "avg_latency_ms": dt_snapshot["summary"].get("avg_latency_ms", 0.0),
        "active_scada_alerts": dt_snapshot["summary"]["active_scada_alerts"],
        "acknowledged_alerts": ack_count,
        "connected_sites": dt_snapshot["summary"]["connected_sites"],
        "avg_twin_health": dt_snapshot["summary"]["avg_twin_health"],
    }

    # 5. Jerarquía Multi-Admin por Organización
    all_users = db.query(PlatformUser).order_by(PlatformUser.organization.asc(), PlatformUser.role.asc()).all()
    org_map: dict[str, dict[str, Any]] = {}
    for u in all_users:
        org = u.organization or "Prometheus Corporate"
        bucket = org_map.setdefault(
            org,
            {
                "organization": org,
                "admins": [],
                "total_users": 0,
                "active_users": 0,
                "mfa_enabled_users": 0,
                "by_role": {"SuperAdmin": 0, "Admin": 0, "Executive": 0, "Director": 0, "Analyst": 0, "Engineer": 0},
            },
        )
        bucket["total_users"] += 1
        if u.is_active:
            bucket["active_users"] += 1
        if u.mfa_enabled:
            bucket["mfa_enabled_users"] += 1
        if u.role in bucket["by_role"]:
            bucket["by_role"][u.role] += 1
        if u.role in ("Admin", "SuperAdmin"):
            bucket["admins"].append(u.username)

    avg_etl_sec = (
        round(sum(float(r["duration_seconds"]) for r in etl_timings) / len(etl_timings), 2)
        if etl_timings
        else 0.0
    )

    return ApiResponse(
        data={
            "summary": {
                "total_users": len(all_users),
                "total_organizations": len(org_map),
                "total_admins": sum(1 for u in all_users if u.role == "Admin"),
                "active_cron_schedules": schedules_active,
                "avg_etl_duration_sec": avg_etl_sec,
                "ml_check_ms": ml_check_ms,
                "dt_compute_ms": dt_compute_ms,
                "total_platform_issues": (
                    platform_failures["failed_etl_stages"]
                    + platform_failures["failed_or_interrupted_jobs"]
                    + platform_failures["dlq_unresolved"]
                ),
            },
            "data_verification": data_verification,
            "sources_audit": sources_audit,
            "etl_timings": etl_timings,
            "platform_failures": platform_failures,
            "ml_monitoring": ml_monitoring,
            "digital_twin_monitoring": digital_twin_monitoring,
            "organizations_hierarchy": list(org_map.values()),
        },
        message="SuperAdmin platform telemetry loaded",
    )


@router.post("/upload-ingest", response_model=ApiResponse[dict], status_code=status.HTTP_201_CREATED)
def superadmin_upload_and_register_file(
    payload: FileUploadIngestIn,
    db: Session = Depends(get_db),
    current_user: PlatformUser = Depends(require_roles("SuperAdmin")),
):
    """SuperAdmin: Subida directa de archivo CSV/Excel/XER desde navegador + registro automático como fuente."""
    safe_name = Path(payload.filename).name
    ext = Path(safe_name).suffix.lower()
    if ext not in _ALLOWED_EXTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Extensión no permitida '{ext}'. Permitidas: {', '.join(sorted(_ALLOWED_EXTS))}",
        )

    try:
        raw_bytes = base64.b64decode(payload.content_base64, validate=True)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Archivo base64 inválido") from exc

    if len(raw_bytes) > 15 * 1024 * 1024:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Archivo excede el límite de 15 MB")

    _UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    ts_prefix = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest_path = _UPLOAD_DIR / f"{ts_prefix}_{safe_name}"
    dest_path.write_bytes(raw_bytes)

    line_count = raw_bytes.count(b"\n") if ext in (".csv", ".xer", ".json") else 0
    cfg: dict[str, Any] = {"file_path": str(dest_path)}
    if payload.target_table:
        cfg["target_table"] = payload.target_table

    source_name = payload.name.strip()
    existing = db.query(DataSourceRegistry).filter(DataSourceRegistry.name == source_name).first()
    now = datetime.now(timezone.utc)
    if existing:
        existing.source_type = payload.source_type
        existing.connection_config = cfg
        existing.last_status = "UPLOADED"
        existing.last_checked_at = now
        existing.updated_at = now
        db.commit()
        db.refresh(existing)
        src = existing
    else:
        src = DataSourceRegistry(
            name=source_name,
            source_type=payload.source_type,
            description=f"Subido por SuperAdmin ({current_user.username}) el {now.strftime('%Y-%m-%d %H:%M UTC')}",
            connection_config=cfg,
            is_enabled=True,
            last_status="UPLOADED",
            last_checked_at=now,
            created_by=current_user.username,
        )
        db.add(src)
        db.commit()
        db.refresh(src)

    record_user_audit(
        db,
        current_user.username,
        "SUPERADMIN_FILE_UPLOAD",
        f"Uploaded file={safe_name} bytes={len(raw_bytes)} source_id={src.source_id}",
    )
    return ApiResponse(
        data={
            "source_id": src.source_id,
            "name": src.name,
            "saved_path": str(dest_path),
            "size_bytes": len(raw_bytes),
            "estimated_rows": max(line_count - 1, 0) if ext == ".csv" else line_count,
            "uploaded_at": now.isoformat(),
        },
        message=f"Archivo '{safe_name}' subido y registrado correctamente",
    )


@router.post("/ml/retrain", response_model=ApiResponse[dict])
def superadmin_retrain_ml(
    db: Session = Depends(get_db),
    current_user: PlatformUser = Depends(require_roles("SuperAdmin")),
):
    """SuperAdmin: Reentrena todos los modelos ML midiendo tiempo exacto de ejecución."""
    t0 = time.perf_counter()
    res = run_ml_training_pipeline(db=db)
    elapsed_sec = round(time.perf_counter() - t0, 3)
    record_user_audit(
        db,
        current_user.username,
        "SUPERADMIN_ML_RETRAIN",
        f"Retrained ML models in {elapsed_sec}s",
    )
    return ApiResponse(
        data={"execution_seconds": elapsed_sec, "result": res},
        message=f"Modelos ML reentrenados en {elapsed_sec}s",
    )
