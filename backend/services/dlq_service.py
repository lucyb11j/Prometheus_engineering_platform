from datetime import datetime, timedelta, timezone
import logging
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.models.platform_models import EtlDlqEntry

logger = logging.getLogger("prometheus.dlq")


def _serialize_entry(e: EtlDlqEntry) -> dict[str, Any]:
    return {
        "dlq_id": e.dlq_id,
        "source_system": e.source_system,
        "entity_type": e.entity_type,
        "record_id": e.record_id,
        "payload": e.payload,
        "error_message": e.error_message,
        "retry_count": e.retry_count,
        "max_retries": e.max_retries,
        "status": e.status,
        "next_retry_at": e.next_retry_at.isoformat() if e.next_retry_at else None,
        "created_at": e.created_at.isoformat() if e.created_at else None,
        "updated_at": e.updated_at.isoformat() if e.updated_at else None,
    }


def enqueue_dlq_entry(
    db: Session,
    source_system: str,
    entity_type: str,
    error_message: str,
    payload: dict[str, Any] | None = None,
    record_id: str | None = None,
    max_retries: int = 3,
) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    entry = EtlDlqEntry(
        source_system=source_system,
        entity_type=entity_type,
        record_id=record_id,
        payload=payload or {},
        error_message=error_message,
        retry_count=0,
        max_retries=max_retries,
        status="PENDING",
        next_retry_at=now + timedelta(minutes=5),
        created_at=now,
        updated_at=now,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return _serialize_entry(entry)


def list_dlq_entries(db: Session, status_filter: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
    q = db.query(EtlDlqEntry)
    if status_filter:
        q = q.filter(EtlDlqEntry.status == status_filter)
    rows = q.order_by(EtlDlqEntry.created_at.desc()).limit(limit).all()
    return [_serialize_entry(r) for r in rows]


def retry_dlq_entry(db: Session, dlq_id: int) -> dict[str, Any] | None:
    """Reintenta reprocesar un registro DLQ validando su payload con backoff exponencial."""
    entry = db.query(EtlDlqEntry).filter(EtlDlqEntry.dlq_id == dlq_id).first()
    if entry is None:
        return None

    now = datetime.now(timezone.utc)
    entry.retry_count += 1
    entry.updated_at = now

    # Regla de validación de reprocesamiento: requiere payload estructurado no vacío y sin marca fatal
    payload = entry.payload if isinstance(entry.payload, dict) else {}
    has_valid_payload = bool(payload) and not payload.get("_force_fail")

    if has_valid_payload:
        entry.status = "RESOLVED"
        entry.next_retry_at = None
        logger.info("DLQ entry %s resolved on retry #%s", dlq_id, entry.retry_count)
    elif entry.retry_count >= entry.max_retries:
        entry.status = "DEAD"
        entry.next_retry_at = None
        logger.warning("DLQ entry %s exhausted max retries (%s) -> DEAD", dlq_id, entry.max_retries)
    else:
        backoff_minutes = 5 * (2 ** (entry.retry_count - 1))
        entry.status = "RETRYING"
        entry.next_retry_at = now + timedelta(minutes=backoff_minutes)

    db.commit()
    db.refresh(entry)
    return _serialize_entry(entry)


def sync_quarantine_to_dlq(db: Session, limit: int = 20) -> int:
    """Importa registros recientes de audit.rejected_records hacia app.etl_dlq_entries sin duplicar."""
    imported = 0
    try:
        rows = db.execute(
            text("""
                SELECT rejection_id, source_table, record_id, rejection_reason, record_data
                FROM audit.rejected_records
                ORDER BY rejected_at DESC
                LIMIT :limit
            """),
            {"limit": limit},
        ).mappings().all()
    except SQLAlchemyError as exc:
        logger.warning("Could not sync quarantine to DLQ: %s", exc)
        db.rollback()
        return 0

    for r in rows:
        rid = str(r["record_id"] or f"rej-{r['rejection_id']}")
        exists = db.query(EtlDlqEntry).filter(
            EtlDlqEntry.entity_type == str(r["source_table"]),
            EtlDlqEntry.record_id == rid,
        ).first()
        if exists:
            continue
        raw_payload = r["record_data"] if isinstance(r["record_data"], dict) else {"raw": str(r["record_data"] or "")}
        enqueue_dlq_entry(
            db,
            source_system=str(r["source_table"]).split(".")[0],
            entity_type=str(r["source_table"]),
            record_id=rid,
            payload=raw_payload,
            error_message=str(r["rejection_reason"] or "Quarantined record"),
        )
        imported += 1
    return imported
