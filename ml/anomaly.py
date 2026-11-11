from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from ml.registry import load_model_artifact, save_model_artifact


def _normalize_sensor_readings(scada_df: pd.DataFrame) -> pd.DataFrame:
    df = scada_df.copy()
    df["reading_value"] = df["reading_value"].astype(float)
    stats = df.groupby("sensor_type")["reading_value"].agg(["mean", "std"]).reset_index()
    stats["std"] = stats["std"].replace(0, 1.0).fillna(1.0)
    merged = df.merge(stats, on="sensor_type", how="left")
    merged["z_score"] = (merged["reading_value"] - merged["mean"]) / merged["std"]
    return merged


def train_scada_anomaly_model(
    scada_df: pd.DataFrame,
    contamination: float = 0.08,
    artifacts_dir: Path | None = None,
) -> dict[str, Any]:
    """D27: Entrena IsolationForest sobre lecturas normalizadas por tipo de sensor SCADA."""
    if scada_df.empty:
        return save_model_artifact(
            model_name="scada_anomaly_iforest",
            model_obj=None,
            algorithm="IsolationForest",
            metrics={"anomaly_rate": 0.0},
            sample_count=0,
            artifacts_dir=artifacts_dir,
        )

    norm_df = _normalize_sensor_readings(scada_df)
    X = norm_df[["z_score"]].fillna(0.0).to_numpy()

    model = IsolationForest(contamination=contamination, random_state=42)
    labels = model.fit_predict(X)
    anomaly_rate = float(np.mean(labels == -1))

    return save_model_artifact(
        model_name="scada_anomaly_iforest",
        model_obj=model,
        algorithm="IsolationForest",
        metrics={"anomaly_rate": round(anomaly_rate, 4), "contamination": contamination},
        feature_importances={"sensor_z_score": 1.0},
        sample_count=len(norm_df),
        artifacts_dir=artifacts_dir,
    )


def detect_scada_anomalies(
    scada_df: pd.DataFrame,
    limit: int = 20,
    artifacts_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Detecta lecturas anómalas de telemetría usando el modelo IsolationForest registrado."""
    if scada_df.empty:
        return []

    model = load_model_artifact("scada_anomaly_iforest", artifacts_dir)
    if model is None:
        train_scada_anomaly_model(scada_df, artifacts_dir=artifacts_dir)
        model = load_model_artifact("scada_anomaly_iforest", artifacts_dir)

    if model is None:
        return []

    norm_df = _normalize_sensor_readings(scada_df)
    X = norm_df[["z_score"]].fillna(0.0).to_numpy()
    norm_df["is_anomaly"] = model.predict(X) == -1
    norm_df["anomaly_score"] = -model.decision_function(X)

    anomalies = norm_df[norm_df["is_anomaly"]].sort_values("anomaly_score", ascending=False).head(limit)
    return [
        {
            "equipment_id": str(row["equipment_id"]),
            "sensor_type": str(row["sensor_type"]),
            "reading_value": round(float(row["reading_value"]), 2),
            "unit": str(row.get("unit") or ""),
            "z_score": round(float(row["z_score"]), 2),
            "anomaly_score": round(float(row["anomaly_score"]), 3),
            "reading_timestamp": str(row.get("reading_timestamp") or ""),
            "severity": "Critical" if abs(float(row["z_score"])) >= 2.5 else "High",
        }
        for _, row in anomalies.iterrows()
    ]

