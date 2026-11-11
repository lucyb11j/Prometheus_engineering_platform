from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import accuracy_score, mean_absolute_error, r2_score

from ml.registry import load_model_artifact, save_model_artifact

FEATURE_COLUMNS = [
    "budget",
    "total_planned_cost",
    "cpi",
    "avg_spi",
    "latest_actual_progress",
    "risk_count",
    "avg_risk_score",
]


def _extract_feature_matrix(projects_df: pd.DataFrame) -> np.ndarray:
    working = projects_df.copy()
    for col in FEATURE_COLUMNS:
        if col not in working.columns:
            working[col] = 0.0
    return working[FEATURE_COLUMNS].fillna(0.0).astype(float).to_numpy()


def _feature_importance_dict(model: Any) -> dict[str, float]:
    if not hasattr(model, "feature_importances_"):
        return {}
    return {
        col: round(float(imp), 4)
        for col, imp in sorted(
            zip(FEATURE_COLUMNS, model.feature_importances_),
            key=lambda x: x[1],
            reverse=True,
        )
    }


def train_cost_overrun_model(
    projects_df: pd.DataFrame,
    artifacts_dir: Path | None = None,
) -> dict[str, Any]:
    """D24: Entrena RandomForestRegressor para predecir el % de sobrecosto sobre lo planificado."""
    if projects_df.empty:
        raise ValueError("Cannot train cost_overrun_rf on empty project features")

    X = _extract_feature_matrix(projects_df)
    planned = projects_df["total_planned_cost"].astype(float).replace(0, 1.0)
    actual = projects_df["total_actual_cost"].astype(float)
    y = ((actual - planned) / planned * 100.0).to_numpy()

    model = RandomForestRegressor(n_estimators=80, max_depth=5, random_state=42)
    model.fit(X, y)
    preds = model.predict(X)

    metrics = {
        "r2_score": round(float(r2_score(y, preds)) if len(y) >= 2 else 1.0, 4),
        "mae_pct": round(float(mean_absolute_error(y, preds)), 3),
    }
    return save_model_artifact(
        model_name="cost_overrun_rf",
        model_obj=model,
        algorithm="RandomForestRegressor",
        metrics=metrics,
        feature_importances=_feature_importance_dict(model),
        sample_count=len(y),
        artifacts_dir=artifacts_dir,
    )


def train_schedule_delay_model(
    projects_df: pd.DataFrame,
    artifacts_dir: Path | None = None,
) -> dict[str, Any]:
    """D25: Entrena RandomForestClassifier para clasificar riesgo de retraso (SPI < 0.95)."""
    if projects_df.empty:
        raise ValueError("Cannot train schedule_delay_rf on empty project features")

    X = _extract_feature_matrix(projects_df)
    y = (projects_df["avg_spi"].astype(float) < 0.95).astype(int).to_numpy()

    model = RandomForestClassifier(n_estimators=80, max_depth=5, random_state=42)
    model.fit(X, y)
    preds = model.predict(X)

    metrics = {
        "accuracy": round(float(accuracy_score(y, preds)), 4),
        "positive_delay_rate": round(float(np.mean(y)), 4),
    }
    return save_model_artifact(
        model_name="schedule_delay_rf",
        model_obj=model,
        algorithm="RandomForestClassifier",
        metrics=metrics,
        feature_importances=_feature_importance_dict(model),
        sample_count=len(y),
        artifacts_dir=artifacts_dir,
    )


def predict_project_ml_insights(
    projects_df: pd.DataFrame,
    artifacts_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Genera inferencias combinadas de sobrecosto y probabilidad de retraso usando modelos versionados."""
    if projects_df.empty:
        return []

    cost_model = load_model_artifact("cost_overrun_rf", artifacts_dir)
    delay_model = load_model_artifact("schedule_delay_rf", artifacts_dir)

    if cost_model is None:
        train_cost_overrun_model(projects_df, artifacts_dir)
        cost_model = load_model_artifact("cost_overrun_rf", artifacts_dir)
    if delay_model is None:
        train_schedule_delay_model(projects_df, artifacts_dir)
        delay_model = load_model_artifact("schedule_delay_rf", artifacts_dir)

    X = _extract_feature_matrix(projects_df)
    overrun_preds = cost_model.predict(X)

    if hasattr(delay_model, "classes_") and len(delay_model.classes_) == 2:
        delay_probs = delay_model.predict_proba(X)[:, 1]
    else:
        only_cls = int(delay_model.classes_[0]) if hasattr(delay_model, "classes_") else 0
        delay_probs = np.full(len(X), float(only_cls))

    insights: list[dict[str, Any]] = []
    for idx, (_, row) in enumerate(projects_df.iterrows()):
        prob = round(float(delay_probs[idx]), 3)
        insights.append(
            {
                "project_id": str(row["project_id"]),
                "project_name": str(row["project_name"]),
                "predicted_overrun_pct": round(float(overrun_preds[idx]), 2),
                "delay_probability": prob,
                "ml_alert_level": "High" if prob >= 0.6 or overrun_preds[idx] > 10 else ("Medium" if prob >= 0.35 else "Low"),
            }
        )
    return sorted(insights, key=lambda r: r["delay_probability"], reverse=True)

