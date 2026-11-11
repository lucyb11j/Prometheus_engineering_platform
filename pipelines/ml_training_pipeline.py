import argparse
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from backend.core.database import SessionLocal
from ml.anomaly import train_scada_anomaly_model
from ml.features import load_project_features, load_scada_readings_features
from ml.models import train_cost_overrun_model, train_schedule_delay_model


def run_ml_training_pipeline(
    db: Session | None = None,
    artifacts_dir: Path | None = None,
) -> dict[str, Any]:
    """
    D28: Pipeline reproducible de entrenamiento y registro de modelos ML (Release 5).
    """
    owns_session = db is None
    session = db or SessionLocal()
    try:
        projects_df = load_project_features(session)
        scada_df = load_scada_readings_features(session)

        cost_meta = train_cost_overrun_model(projects_df, artifacts_dir=artifacts_dir)
        delay_meta = train_schedule_delay_model(projects_df, artifacts_dir=artifacts_dir)
        scada_meta = train_scada_anomaly_model(scada_df, artifacts_dir=artifacts_dir)

        return {
            "status": "SUCCESS",
            "models_trained": [cost_meta, delay_meta, scada_meta],
        }
    finally:
        if owns_session:
            session.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Release 5 ML Training Pipeline")
    parser.parse_args()
    result = run_ml_training_pipeline()
    print(f"ML Training completed: {len(result['models_trained'])} models registered.")

