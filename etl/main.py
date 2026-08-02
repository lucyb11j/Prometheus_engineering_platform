import sys
import time
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etl.config.database import config

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(Path(config.LOG_DIR) / "etl.log"),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger("etl")


ALL_STAGES = [
    "api_to_staging",
    "staging_to_raw",
    "raw_validation",
    "raw_to_trusted",
    "trusted_to_curated",
    "data_validation",
    "run_dbt",
]

STAGE_MODULES = {
    "api_to_staging": "etl.steps.01_api_to_staging",
    "staging_to_raw": "etl.steps.02_staging_to_raw",
    "raw_validation": "etl.steps.03_raw_validation",
    "raw_to_trusted": "etl.steps.04_raw_to_trusted",
    "trusted_to_curated": "etl.steps.05_trusted_to_curated",
    "data_validation": "etl.steps.06_data_validation",
    "run_dbt": "etl.steps.07_run_dbt",
}


def run_pipeline(stages: list[str] | None = None, sources: list[str] | None = None) -> int:
    start = time.time()
    log.info("=" * 50)
    log.info("ETL Pipeline started")
    log.info("=" * 50)

    stages = stages or ALL_STAGES

    for stage_name in stages:
        if stage_name not in STAGE_MODULES:
            log.error("Unknown stage: %s", stage_name)
            continue

        log.info("Running stage: %s", stage_name)
        module = __import__(STAGE_MODULES[stage_name], fromlist=["run"])

        if stage_name == "api_to_staging":
            module.run(sources)
        else:
            module.run()

    elapsed = time.time() - start
    log.info("=" * 50)
    log.info("ETL Pipeline completed in %.2f seconds", elapsed)
    log.info("=" * 50)
    return 0


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Engineering Platform ETL Pipeline")
    parser.add_argument(
        "--stages",
        nargs="+",
        choices=ALL_STAGES,
        default=None,
        help="Stages to run (default: all)",
    )
    parser.add_argument(
        "--sources",
        nargs="+",
        choices=["scada", "primavera", "erp", "maintenance", "hr", "procurement", "procurement_deliveries"],
        default=None,
        help="Source systems to ingest (default: all)",
    )
    parser.add_argument(
        "--list-stages",
        action="store_true",
        help="List all available stages",
    )
    args = parser.parse_args()

    if args.list_stages:
        print("Available stages:")
        for s in ALL_STAGES:
            print(f"  - {s}")
        sys.exit(0)

    sys.exit(run_pipeline(args.stages, args.sources))
