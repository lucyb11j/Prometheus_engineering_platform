import logging
import subprocess
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from etl.audit import log_stage_end, log_stage_start

log = logging.getLogger("etl.steps.07_run_dbt")


def run(execution_id: uuid.UUID | None = None) -> dict:
    """
    Paso 7: Run dbt (Curated → Marts + Tests)
    dbt consume ÚNICAMENTE desde Curated.
    """
    log.info("=" * 50)
    log.info("STEP 07: RUN DBT")
    log.info("=" * 50)
    started = time.time()
    exec_id = execution_id or uuid.uuid4()
    log_stage_start(exec_id, "engineering_platform", "run_dbt")

    venv_dbt = Path(sys.executable).parent / "dbt"
    dbt_bin = str(venv_dbt) if venv_dbt.exists() else "dbt"
    dbt_dir = str(Path(__file__).resolve().parent.parent.parent / "dbt" / "engineering_platform")

    try:
        log.info("  Executing dbt run (%s)...", dbt_bin)
        run_res = subprocess.run(
            [dbt_bin, "run"],
            capture_output=True,
            text=True,
            cwd=dbt_dir,
        )
        if run_res.returncode != 0:
            msg = f"dbt run failed:\n{run_res.stdout}\n{run_res.stderr}"
            log.error(msg)
            raise RuntimeError(msg)
        log.info("  dbt run completed successfully")

        log.info("  Executing dbt test...")
        test_res = subprocess.run(
            [dbt_bin, "test"],
            capture_output=True,
            text=True,
            cwd=dbt_dir,
        )
        if test_res.returncode != 0:
            msg = f"dbt test failed:\n{test_res.stdout}\n{test_res.stderr}"
            log.error(msg)
            raise RuntimeError(msg)
        log.info("  dbt test completed successfully (all tests passed)")

        elapsed = time.time() - started
        log_stage_end(exec_id, "SUCCESS", elapsed)
        log.info("Step 07 completed in %.2fs", elapsed)
        return {"dbt": "completed"}
    except Exception as e:
        elapsed = time.time() - started
        log_stage_end(exec_id, "FAILED", elapsed, error_message=str(e))
        raise
