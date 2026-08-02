import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from etl.ingest import ingest_all

log = logging.getLogger("etl.steps.01_api_to_staging")


def run(sources: list[str] | None = None) -> dict:
    """
    Paso 1: API → Staging
    
    Transición: Sistemas de origen → Capa de landing zone
    
    Responsabilidad:
    - Conectores obtienen JSON de APIs
    - IngestionService persiste en staging
    - Datos tal cual llegan (TEXT, sin validar)
    """
    log.info("=" * 50)
    log.info("STEP 01: API → STAGING")
    log.info("=" * 50)
    started = time.time()

    counts = ingest_all(sources)

    elapsed = time.time() - started
    total = sum(sum(c.values()) for c in counts.values())
    log.info("Step 01 completed: %d records in %.2fs", total, elapsed)
    return counts
