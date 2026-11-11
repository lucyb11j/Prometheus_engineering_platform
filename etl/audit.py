"""
Helper centralizado de auditoría para el pipeline ETL.
Registra ejecuciones, llamadas a APIs, calidad de datos, rechazos y estado de sincronización.
"""
import json
import logging
import uuid
from datetime import datetime
from typing import Any

import psycopg2
from psycopg2.extras import execute_values

from etl.config.database import config

log = logging.getLogger("etl.audit")


def _get_conn():
    return psycopg2.connect(config.DB.dsn)


def log_stage_start(
    execution_id: uuid.UUID,
    pipeline_name: str,
    stage_name: str,
    source_system: str | None = None,
) -> None:
    try:
        conn = _get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO audit.etl_execution_log (
                        execution_id, pipeline_name, stage_name, source_system, status, started_at
                    ) VALUES (%s, %s, %s, %s, 'RUNNING', NOW())
                    ON CONFLICT (execution_id) DO NOTHING
                    """,
                    (str(execution_id), pipeline_name, stage_name, source_system),
                )
            conn.commit()
        finally:
            conn.close()
    except Exception as e:
        log.warning("Could not write audit.etl_execution_log start: %s", e)


def log_stage_end(
    execution_id: uuid.UUID,
    status: str,
    duration_seconds: float,
    records_processed: int = 0,
    records_inserted: int = 0,
    records_rejected: int = 0,
    error_message: str | None = None,
) -> None:
    try:
        conn = _get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE audit.etl_execution_log
                    SET status = %s,
                        completed_at = NOW(),
                        duration_seconds = %s,
                        records_processed = %s,
                        records_inserted = %s,
                        records_rejected = %s,
                        error_message = %s
                    WHERE execution_id = %s
                    """,
                    (
                        status,
                        round(duration_seconds, 2),
                        records_processed,
                        records_inserted,
                        records_rejected,
                        error_message,
                        str(execution_id),
                    ),
                )
            conn.commit()
        finally:
            conn.close()
    except Exception as e:
        log.warning("Could not update audit.etl_execution_log end: %s", e)


def log_api_call(
    execution_id: uuid.UUID | None,
    source_system: str,
    endpoint: str,
    records_fetched: int,
    records_inserted: int,
    response_time_ms: int,
    status: str = "SUCCESS",
    batch_id: uuid.UUID | None = None,
    error_message: str | None = None,
) -> None:
    try:
        conn = _get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO audit.api_execution_log (
                        execution_id, source_system, endpoint, http_method,
                        response_status, response_time_ms, records_fetched,
                        records_inserted, status, error_message, batch_id,
                        started_at, completed_at
                    ) VALUES (%s, %s, %s, 'GET', %s, %s, %s, %s, %s, %s, %s, NOW(), NOW())
                    """,
                    (
                        str(execution_id or uuid.uuid4()),
                        source_system,
                        endpoint,
                        200 if status == "SUCCESS" else 500,
                        response_time_ms,
                        records_fetched,
                        records_inserted,
                        status,
                        error_message,
                        str(batch_id) if batch_id else None,
                    ),
                )
            conn.commit()
        finally:
            conn.close()
    except Exception as e:
        log.warning("Could not write audit.api_execution_log: %s", e)


def update_sync_state(
    source_system: str,
    status: str,
    batch_id: uuid.UUID | None,
    records_synced: int,
) -> None:
    try:
        conn = _get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO audit.sync_state (
                        source_system, last_sync_timestamp, last_sync_status,
                        last_batch_id, records_synced, updated_at
                    ) VALUES (%s, NOW(), %s, %s, %s, NOW())
                    ON CONFLICT (source_system) DO UPDATE SET
                        last_sync_timestamp = NOW(),
                        last_sync_status = EXCLUDED.last_sync_status,
                        last_batch_id = EXCLUDED.last_batch_id,
                        records_synced = EXCLUDED.records_synced,
                        updated_at = NOW()
                    """,
                    (source_system, status, str(batch_id) if batch_id else None, records_synced),
                )
            conn.commit()
        finally:
            conn.close()
    except Exception as e:
        log.warning("Could not update audit.sync_state: %s", e)


def log_data_quality(
    execution_id: uuid.UUID | None,
    source_system: str,
    table_name: str,
    check_name: str,
    check_type: str,
    total_records: int,
    passed_records: int,
    failed_records: int,
    details: dict[str, Any] | None = None,
) -> None:
    pass_rate = round(passed_records / total_records, 4) if total_records > 0 else 1.0
    status = "PASS" if failed_records == 0 else "WARN"
    try:
        conn = _get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO audit.data_quality_log (
                        execution_id, source_system, table_name, check_name,
                        check_type, total_records, passed_records, failed_records,
                        pass_rate, threshold, status, details
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        str(execution_id) if execution_id else None,
                        source_system,
                        table_name,
                        check_name,
                        check_type,
                        total_records,
                        passed_records,
                        failed_records,
                        pass_rate,
                        0.9,
                        status,
                        json.dumps(details or {}),
                    ),
                )
            conn.commit()
        finally:
            conn.close()
    except Exception as e:
        log.warning("Could not write audit.data_quality_log: %s", e)


def log_pipeline_metric(
    execution_id: uuid.UUID | None,
    metric_name: str,
    metric_value: float,
    metric_unit: str = "records",
    tags: dict[str, Any] | None = None,
) -> None:
    try:
        conn = _get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO audit.pipeline_metrics (
                        execution_id, metric_name, metric_value, metric_unit, tags
                    ) VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        str(execution_id) if execution_id else None,
                        metric_name,
                        metric_value,
                        metric_unit,
                        json.dumps(tags or {}),
                    ),
                )
            conn.commit()
        finally:
            conn.close()
    except Exception as e:
        log.warning("Could not write audit.pipeline_metrics: %s", e)

