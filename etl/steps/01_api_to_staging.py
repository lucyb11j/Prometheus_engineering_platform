import logging
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from etl.audit import log_stage_end, log_stage_start
from etl.ingest import ingest_all

log = logging.getLogger("etl.steps.01_api_to_staging")


def run(sources: list[str] | None = None, execution_id: uuid.UUID | None = None) -> dict:
    """
    Paso 1: API → Staging

    Transición: Sistemas de origen → Capa de landing zone
    """
    log.info("=" * 50)
    log.info("STEP 01: API → STAGING")
    log.info("=" * 50)
    started = time.time()
    exec_id = execution_id or uuid.uuid4()
    log_stage_start(exec_id, "engineering_platform", "api_to_staging")

    try:
        counts = ingest_all(sources, execution_id=exec_id)
        elapsed = time.time() - started
        total = sum(sum(c.values()) for c in counts.values())
        log_stage_end(exec_id, "SUCCESS", elapsed, records_processed=total, records_inserted=total)
        log.info("Step 01 completed: %d records in %.2fs", total, elapsed)
        return counts
    except Exception as e:
        elapsed = time.time() - started
        log_stage_end(exec_id, "FAILED", elapsed, error_message=str(e))
        raise
