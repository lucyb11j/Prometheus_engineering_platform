from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys
import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.models.platform_models import EtlJobRecord
from backend.schemas.etl import DataQualityLogOut, EtlExecutionOut, EtlTriggerResponse

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
LOG_DIR = ROOT_DIR / "etl" / "logs"

# Caché en memoria de los procesos activos en esta instancia (complementa la tabla app.etl_jobs)
_LIVE_PROCESSES: dict[str, subprocess.Popen] = {}


def launch_etl_pipeline(
    db: Session,
    mode: str = "api",
    stages: list[str] | None = None,
    actor: str = "system",
) -> EtlTriggerResponse:
    """Lanza `etl/main.py` en segundo plano con log dedicado y persistencia en BD."""
    job_id = str(uuid.uuid4())
    started_at = datetime.now(timezone.utc)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_path = LOG_DIR / f"job_{job_id}.log"

    cmd = [sys.executable, str(ROOT_DIR / "etl" / "main.py"), "--mode", mode]
    if stages:
        cmd.extend(["--stages", *stages])

    log_file = log_path.open("w", encoding="utf-8")
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=str(ROOT_DIR),
            stdout=log_file,
            stderr=subprocess.STDOUT,
        )
    finally:
        # El proceso hijo heredó el descriptor; el padre puede cerrarlo de inmediato.
        log_file.close()

    _LIVE_PROCESSES[job_id] = proc
    record = EtlJobRecord(
        job_id=job_id,
        mode=mode,
        pid=proc.pid,
        status="RUNNING",
        triggered_by=actor,
        log_path=str(log_path),
        started_at=started_at,
    )
    db.add(record)
    db.commit()

    return EtlTriggerResponse(
        job_id=job_id,
        mode=mode,
        status="RUNNING",
        started_at=started_at,
    )


def get_job_status(db: Session, job_id: str) -> dict | None:
    record = db.query(EtlJobRecord).filter(EtlJobRecord.job_id == job_id).first()
    if record is None:
        return None

    proc = _LIVE_PROCESSES.get(job_id)
    if proc is not None and record.status == "RUNNING":
        code = proc.poll()
        if code is not None:
            record.exit_code = code
            record.status = "SUCCESS" if code == 0 else "FAILED"
            record.completed_at = datetime.now(timezone.utc)
            db.commit()
            _LIVE_PROCESSES.pop(job_id, None)

    return {
        "job_id": record.job_id,
        "mode": record.mode,
        "pid": record.pid,
        "status": record.status,
        "exit_code": record.exit_code,
        "triggered_by": record.triggered_by,
        "started_at": record.started_at,
        "completed_at": record.completed_at,
    }


def list_etl_history(db: Session, limit: int = 30) -> list[EtlExecutionOut]:
    query = text("""
        SELECT
            execution_id::text,
            pipeline_name,
            stage_name,
            source_system,
            status,
            started_at,
            completed_at,
            duration_seconds,
            COALESCE(records_processed, 0) AS records_processed,
            COALESCE(records_rejected, 0) AS records_rejected,
            error_message
        FROM audit.etl_execution_log
        ORDER BY started_at DESC
        LIMIT :limit
    """)
    rows = db.execute(query, {"limit": limit}).mappings().all()
    return [EtlExecutionOut(**dict(r)) for r in rows]


def list_data_quality_logs(db: Session, limit: int = 50) -> list[DataQualityLogOut]:
    query = text("""
        SELECT
            check_id,
            source_system,
            table_name,
            check_name,
            check_type,
            COALESCE(total_records, 0) AS total_records,
            COALESCE(passed_records, 0) AS passed_records,
            COALESCE(failed_records, 0) AS failed_records,
            pass_rate,
            status,
            checked_at,
            details
        FROM audit.data_quality_log
        ORDER BY checked_at DESC
        LIMIT :limit
    """)
    rows = db.execute(query, {"limit": limit}).mappings().all()
    return [DataQualityLogOut(**dict(r)) for r in rows]
