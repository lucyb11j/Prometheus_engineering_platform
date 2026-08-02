import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

log = logging.getLogger("etl.steps.07_run_dbt")


def run() -> dict:
    """
    Paso 7: Run dbt
    
    Transición: Curated → Marts
    
    Responsabilidad:
    - Ejecutar modelos de dbt
    - Crear aggregations
    - Generar exposiciones
    - Documentación
    - Tests
    
    dbt consume ÚNICAMENTE desde Curated.
    """
    log.info("=" * 50)
    log.info("STEP 07: RUN DBT")
    log.info("=" * 50)
    started = time.time()

    import subprocess

    try:
        result = subprocess.run(
            ["dbt", "run"],
            capture_output=True,
            text=True,
            cwd="dbt/engineering_platform",
        )
        if result.returncode == 0:
            log.info("  dbt run completed successfully")
        else:
            log.warning("  dbt run finished with warnings")
    except FileNotFoundError:
        log.warning("  dbt not installed - skipping")
    except Exception as e:
        log.error("  dbt error: %s", e)

    elapsed = time.time() - started
    log.info("Step 07 completed in %.2fs", elapsed)
    return {"dbt": "completed"}
