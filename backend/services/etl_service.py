import os
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys
import threading
import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.core.database import SessionLocal
from backend.models.platform_models import EtlJobRecord
from backend.schemas.etl import DataQualityLogOut, EtlExecutionOut, EtlTriggerResponse

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
LOG_DIR = ROOT_DIR / "etl" / "logs"

# Caché en memoria de los procesos activos en esta instancia (complementa la tabla app.etl_jobs)
_LIVE_PROCESSES: dict[str, subprocess.Popen] = {}


def _watch_process(job_id: str, proc: subprocess.Popen) -> None:
    """Espera en segundo plano a que finalice el subproceso ETL y persiste su estado final en BD."""
    code = proc.wait()
    db = SessionLocal()
    try:
        record = db.query(EtlJobRecord).filter(EtlJobRecord.job_id == job_id).first()
        if record is not None and record.status == "RUNNING":
            record.exit_code = code
            record.status = "SUCCESS" if code == 0 else "FAILED"
            record.completed_at = datetime.now(timezone.utc)
            db.commit()
    finally:
        _LIVE_PROCESSES.pop(job_id, None)
        db.close()


def launch_etl_pipeline(
    db: Session,
    mode: str = "api",
    stages: list[str] | None = None,
    actor: str = "system",
) -> EtlTriggerResponse:
    """Lanza `etl/main.py` en segundo plano con log dedicado, persistencia en BD y watcher daemon."""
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

    threading.Thread(target=_watch_process, args=(job_id, proc), daemon=True).start()

    return EtlTriggerResponse(
        job_id=job_id,
        mode=mode,
        status="RUNNING",
        started_at=started_at,
    )


def _is_pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def reconcile_orphan_jobs(db: Session) -> int:
    """Marca como INTERRUPTED jobs que quedaron RUNNING tras un reinicio del servidor."""
    running_jobs = db.query(EtlJobRecord).filter(EtlJobRecord.status == "RUNNING").all()
    fixed = 0
    for job in running_jobs:
        if job.job_id not in _LIVE_PROCESSES and not _is_pid_alive(job.pid):
            job.status = "INTERRUPTED"
            job.completed_at = datetime.now(timezone.utc)
            fixed += 1
    if fixed:
        db.commit()
    return fixed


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
    elif proc is None and record.status == "RUNNING" and not _is_pid_alive(record.pid):
        record.status = "INTERRUPTED"
        record.completed_at = datetime.now(timezone.utc)
        db.commit()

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
