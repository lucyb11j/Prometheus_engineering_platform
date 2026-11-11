"""
Consolidación del pipeline ETL:
Soporta tanto ingesta de APIs (v4) como carga de datasets CSV (v1),
ejecuta las 7 etapas con validación, sincronización de metadatos y dbt.
"""
import argparse
import logging
import os
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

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

CSV_STAGES = [
    "extract",
    "transform",
    "load_raw",
    "load_trusted",
    "load_curated",
    "data_validation",
    "run_dbt",
]


def run_csv_pipeline(stages: list[str] | None = None) -> int:
    """Ejecuta el pipeline clásico basado en archivos CSV (datasets/*.csv)."""
    from etl.extract import (
        extract_projects, extract_locations, extract_vendors,
        extract_employees, extract_equipment, extract_costs,
        extract_schedule, extract_maintenance, extract_risks, extract_workforce,
    )
    from etl.transform import (
        transform_projects, transform_locations, transform_vendors,
        transform_employees, transform_equipment, transform_costs,
        transform_schedule, transform_maintenance, transform_risks, transform_workforce,
    )
    from etl.load.load_raw import load_raw
    from etl.load.load_trusted import load_trusted
    from etl.load.load_curated import (
        load_dim_date, load_dim_location, load_dim_vendor,
        load_dim_employee, load_dim_equipment, load_dim_project,
        load_dim_risk, load_fact_cost, load_fact_schedule,
        load_fact_maintenance, load_fact_workforce, load_fact_risk,
        _ensure_curated_tables,
    )
    import psycopg2
    from metadata.sync import sync_metadata_from_information_schema

    start = time.time()
    log.info("=" * 50)
    log.info("CSV Medallion ETL Pipeline started")
    log.info("=" * 50)

    stages = stages or CSV_STAGES
    raw_data: dict = {}
    transformed_data: dict = {}

    if "extract" in stages:
        log.info("=== EXTRACT phase ===")
        raw_data["projects"] = extract_projects(config.SOURCE_FILES["projects"])
        raw_data["locations"] = extract_locations(config.SOURCE_FILES["locations"])
        raw_data["vendors"] = extract_vendors(config.SOURCE_FILES["vendors"])
        raw_data["employees"] = extract_employees(config.SOURCE_FILES["employees"])
        raw_data["equipment"] = extract_equipment(config.SOURCE_FILES["equipment"])
        raw_data["costs"] = extract_costs(config.SOURCE_FILES["costs"])
        raw_data["schedule"] = extract_schedule(config.SOURCE_FILES["schedule"])
        raw_data["maintenance"] = extract_maintenance(config.SOURCE_FILES["maintenance"])
        raw_data["risks"] = extract_risks(config.SOURCE_FILES["risks"])
        raw_data["workforce"] = extract_workforce(config.SOURCE_FILES["workforce"])

    if "transform" in stages:
        log.info("=== TRANSFORM phase ===")
        if not raw_data:
            # Si no se pasó 'extract' en stages, extraer para poder transformar
            raw_data["projects"] = extract_projects(config.SOURCE_FILES["projects"])
            raw_data["locations"] = extract_locations(config.SOURCE_FILES["locations"])
            raw_data["vendors"] = extract_vendors(config.SOURCE_FILES["vendors"])
            raw_data["employees"] = extract_employees(config.SOURCE_FILES["employees"])
            raw_data["equipment"] = extract_equipment(config.SOURCE_FILES["equipment"])
            raw_data["costs"] = extract_costs(config.SOURCE_FILES["costs"])
            raw_data["schedule"] = extract_schedule(config.SOURCE_FILES["schedule"])
            raw_data["maintenance"] = extract_maintenance(config.SOURCE_FILES["maintenance"])
            raw_data["risks"] = extract_risks(config.SOURCE_FILES["risks"])
            raw_data["workforce"] = extract_workforce(config.SOURCE_FILES["workforce"])

        transformed_data["projects"] = transform_projects(raw_data["projects"])
        transformed_data["locations"] = transform_locations(raw_data["locations"])
        transformed_data["vendors"] = transform_vendors(raw_data["vendors"])
        transformed_data["employees"] = transform_employees(raw_data["employees"])
        transformed_data["equipment"] = transform_equipment(raw_data["equipment"])
        transformed_data["costs"] = transform_costs(raw_data["costs"])
        transformed_data["schedule"] = transform_schedule(raw_data["schedule"])
        transformed_data["maintenance"] = transform_maintenance(raw_data["maintenance"])
        transformed_data["risks"] = transform_risks(raw_data["risks"])
        transformed_data["workforce"] = transform_workforce(raw_data["workforce"])

    if "load_raw" in stages:
        log.info("=== LOAD (raw) phase ===")
        data_to_load = raw_data or transformed_data
        for table, rows in data_to_load.items():
            if rows:
                inserted = load_raw(table, rows)
                log.info("  raw.%s: %d rows inserted", table, inserted)

    if "load_trusted" in stages:
        log.info("=== LOAD (trusted) phase ===")
        data_to_load = transformed_data or raw_data
        for table, rows in data_to_load.items():
            if rows:
                upserted = load_trusted(table, rows)
                log.info("  trusted.%s: %d rows upserted", table, upserted)

    if "load_curated" in stages:
        log.info("=== LOAD (curated) phase ===")
        conn = psycopg2.connect(config.DB.dsn)
        try:
            _ensure_curated_tables(conn)
            load_dim_date(conn)
            data_to_load = transformed_data or raw_data
            loc_map = load_dim_location(conn, data_to_load.get("locations", []))
            vend_map = load_dim_vendor(conn, data_to_load.get("vendors", []))
            emp_map = load_dim_employee(conn, data_to_load.get("employees", []))
            eq_map = load_dim_equipment(conn, data_to_load.get("equipment", []))
            proj_map = load_dim_project(conn, data_to_load.get("projects", []), loc_map)
            risk_map = load_dim_risk(conn, data_to_load.get("risks", []))

            load_fact_cost(conn, data_to_load.get("costs", []), proj_map, vend_map)
            load_fact_schedule(conn, data_to_load.get("schedule", []), proj_map)
            load_fact_maintenance(conn, data_to_load.get("maintenance", []), eq_map)
            load_fact_workforce(conn, data_to_load.get("workforce", []), emp_map, proj_map)
            load_fact_risk(conn, data_to_load.get("risks", []), proj_map, risk_map)
        finally:
            conn.close()

    if "data_validation" in stages:
        import importlib
        dv = importlib.import_module("etl.steps.06_data_validation")
        dv.run()

    if "run_dbt" in stages:
        import importlib
        dbt_step = importlib.import_module("etl.steps.07_run_dbt")
        dbt_step.run()

    try:
        sync_metadata_from_information_schema()
    except Exception as e:
        log.warning("Metadata sync failed: %s", e)

    elapsed = time.time() - start
    log.info("=" * 50)
    log.info("Pipeline completed in %.2f seconds", elapsed)
    log.info("=" * 50)
    return 0


def run_pipeline(stages: list[str] | None = None, sources: list[str] | None = None, mode: str = "auto") -> int:
    """
    Orquestador principal. Si mode='csv' ejecuta carga directa desde datasets/.
    Si mode='api' o 'auto' ejecuta las etapas v4 (api_to_staging, ..., run_dbt).
    """
    if mode == "csv":
        return run_csv_pipeline(stages)

    STAGE_MODULES = {
        "api_to_staging": "etl.steps.01_api_to_staging",
        "staging_to_raw": "etl.steps.02_staging_to_raw",
        "raw_validation": "etl.steps.03_raw_validation",
        "raw_to_trusted": "etl.steps.04_raw_to_trusted",
        "trusted_to_curated": "etl.steps.05_trusted_to_curated",
        "data_validation": "etl.steps.06_data_validation",
        "run_dbt": "etl.steps.07_run_dbt",
    }

    start = time.time()
    log.info("=" * 50)
    log.info("ETL Pipeline started (mode=%s)", mode)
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

    from metadata.sync import sync_metadata_from_information_schema
    try:
        sync_metadata_from_information_schema()
    except Exception as e:
        log.warning("Metadata sync failed: %s", e)

    elapsed = time.time() - start
    log.info("=" * 50)
    log.info("ETL Pipeline completed in %.2f seconds", elapsed)
    log.info("=" * 50)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Engineering Platform ETL Pipeline")
    parser.add_argument(
        "--mode",
        choices=["auto", "api", "csv"],
        default="auto",
        help="Pipeline execution mode: api (HTTP source APIs) or csv (datasets/*.csv)",
    )
    parser.add_argument(
        "--stages",
        nargs="+",
        default=None,
        help="Stages to run",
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
        print("Available API stages:")
        for s in ALL_STAGES:
            print(f"  - {s}")
        print("Available CSV stages:")
        for s in CSV_STAGES:
            print(f"  - {s}")
        sys.exit(0)

    sys.exit(run_pipeline(args.stages, args.sources, mode=args.mode))
