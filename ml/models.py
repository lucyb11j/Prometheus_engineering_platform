from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import (
    GradientBoostingClassifier,
    GradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    mean_absolute_error,
    r2_score,
    roc_auc_score,
    root_mean_squared_error,
)
from sklearn.model_selection import KFold, StratifiedKFold, cross_val_predict

from ml.registry import load_model_artifact, save_model_artifact

# Features libres de data leakage por objetivo:
# - Para sobrecosto (target deriva de actual/planned), se EXCLUYE `cpi` y costos reales.
# - Para retraso de cronograma (target deriva de avg_spi < 0.95), se EXCLUYE `avg_spi`.
COST_FEATURE_COLUMNS = [
    "budget",
    "total_planned_cost",
    "avg_spi",
    "latest_actual_progress",
    "risk_count",
    "avg_risk_score",
]

DELAY_FEATURE_COLUMNS = [
    "budget",
    "total_planned_cost",
    "cpi",
    "latest_actual_progress",
    "risk_count",
    "avg_risk_score",
]

# Mantenido por retrocompatibilidad de importaciones externas
FEATURE_COLUMNS = COST_FEATURE_COLUMNS


def _extract_feature_matrix(projects_df: pd.DataFrame, columns: list[str]) -> np.ndarray:
    working = projects_df.copy()
    for col in columns:
        if col not in working.columns:
            working[col] = 0.0
    return working[columns].fillna(0.0).astype(float).to_numpy()


def _feature_importance_dict(model: Any, columns: list[str]) -> dict[str, float]:
    if not hasattr(model, "feature_importances_"):
        return {}
    return {
        col: round(float(imp), 4)
        for col, imp in sorted(
            zip(columns, model.feature_importances_, strict=False),
            key=lambda x: x[1],
            reverse=True,
        )
    }


def train_cost_overrun_model(
    projects_df: pd.DataFrame,
    artifacts_dir: Path | None = None,
) -> dict[str, Any]:
    """
    D24: Entrena RandomForestRegressor sin data leakage para predecir el % de sobrecosto
    sobre lo planificado, evaluado con validación cruzada out-of-sample (K-Fold).
    """
    if projects_df.empty:
        raise ValueError("Cannot train cost_overrun_rf on empty project features")

    X = _extract_feature_matrix(projects_df, COST_FEATURE_COLUMNS)
    planned = projects_df["total_planned_cost"].astype(float).replace(0, 1.0)
    actual = projects_df["total_actual_cost"].astype(float)
    y = ((actual - planned) / planned * 100.0).to_numpy()

    # Champion/Challenger AutoML: RandomForest vs GradientBoosting evaluado por K-Fold CV
    rf_model = RandomForestRegressor(n_estimators=80, max_depth=5, random_state=42)
    gb_model = GradientBoostingRegressor(n_estimators=60, max_depth=3, learning_rate=0.08, random_state=42)
    rf_model.fit(X, y)
    gb_model.fit(X, y)

    if len(y) >= 4:
        n_splits = min(5, len(y))
        cv = KFold(n_splits=n_splits, shuffle=True, random_state=42)
        rf_cv = cross_val_predict(RandomForestRegressor(n_estimators=80, max_depth=5, random_state=42), X, y, cv=cv)
        gb_cv = cross_val_predict(GradientBoostingRegressor(n_estimators=60, max_depth=3, learning_rate=0.08, random_state=42), X, y, cv=cv)
        rf_rmse = float(root_mean_squared_error(y, rf_cv))
        gb_rmse = float(root_mean_squared_error(y, gb_cv))

        if gb_rmse < rf_rmse:
            model = gb_model
            chosen_algo = "GradientBoostingRegressor"
            cv_preds = gb_cv
        else:
            model = rf_model
            chosen_algo = "RandomForestRegressor"
            cv_preds = rf_cv

        in_sample_preds = model.predict(X)
        eval_r2 = float(r2_score(y, cv_preds))
        eval_mae = float(mean_absolute_error(y, cv_preds))
        eval_rmse = float(root_mean_squared_error(y, cv_preds))
        denom = np.where(np.abs(y) < 1.0, 1.0, np.abs(y))
        eval_mape = float(np.mean(np.abs((y - cv_preds) / denom)) * 100.0)
        validation_mode = f"{n_splits}-fold-cv"
        challenger_rmse = round(rf_rmse if chosen_algo == "GradientBoostingRegressor" else gb_rmse, 3)
    else:
        model = rf_model
        chosen_algo = "RandomForestRegressor"
        in_sample_preds = model.predict(X)
        eval_r2 = float(r2_score(y, in_sample_preds)) if len(y) >= 2 else 1.0
        eval_mae = float(mean_absolute_error(y, in_sample_preds))
        eval_rmse = float(root_mean_squared_error(y, in_sample_preds))
        denom = np.where(np.abs(y) < 1.0, 1.0, np.abs(y))
        eval_mape = float(np.mean(np.abs((y - in_sample_preds) / denom)) * 100.0)
        validation_mode = "in-sample-small-n"
        challenger_rmse = round(eval_rmse, 3)

    baseline_stats = {
        col: {
            "mean": round(float(np.mean(X[:, idx])), 4),
            "std": round(float(np.std(X[:, idx]) or 1.0), 4),
        }
        for idx, col in enumerate(COST_FEATURE_COLUMNS)
    }

    metrics = {
        "r2_score": round(eval_r2, 4),
        "mae_pct": round(eval_mae, 3),
        "rmse_pct": round(eval_rmse, 3),
        "mape_pct": round(eval_mape, 2),
        "challenger_rmse_pct": challenger_rmse,
        "train_r2": round(float(r2_score(y, in_sample_preds)) if len(y) >= 2 else 1.0, 4),
        "validation_mode": validation_mode,
        "leakage_free": True,
    }
    return save_model_artifact(
        model_name="cost_overrun_rf",
        model_obj={"model": model, "features": COST_FEATURE_COLUMNS, "baseline_stats": baseline_stats},
        algorithm=chosen_algo,
        metrics=metrics,
        feature_importances=_feature_importance_dict(model, COST_FEATURE_COLUMNS),
        sample_count=len(y),
        artifacts_dir=artifacts_dir,
    )


def train_schedule_delay_model(
    projects_df: pd.DataFrame,
    artifacts_dir: Path | None = None,
) -> dict[str, Any]:
    """
    D25 / R5: Entrena clasificador sin data leakage (excluyendo `avg_spi`) con selección
    Champion/Challenger (RandomForest vs GradientBoosting) en Stratified K-Fold CV.
    """
    if projects_df.empty:
        raise ValueError("Cannot train schedule_delay_rf on empty project features")

    X = _extract_feature_matrix(projects_df, DELAY_FEATURE_COLUMNS)
    y = (projects_df["avg_spi"].astype(float) < 0.95).astype(int).to_numpy()

    rf_clf = RandomForestClassifier(n_estimators=80, max_depth=5, random_state=42)
    rf_clf.fit(X, y)

    unique_classes, counts = np.unique(y, return_counts=True)
    min_class_count = int(counts.min()) if len(counts) > 0 else 0

    eval_roc_auc: float | None = None
    chosen_algo = "RandomForestClassifier"
    model: Any = rf_clf

    if len(unique_classes) >= 2 and min_class_count >= 2:
        gb_clf = GradientBoostingClassifier(n_estimators=60, max_depth=3, random_state=42)
        gb_clf.fit(X, y)
        n_splits = min(5, min_class_count)
        cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
        rf_preds = cross_val_predict(RandomForestClassifier(n_estimators=80, max_depth=5, random_state=42), X, y, cv=cv)
        gb_preds = cross_val_predict(GradientBoostingClassifier(n_estimators=60, max_depth=3, random_state=42), X, y, cv=cv)
        rf_f1 = float(f1_score(y, rf_preds, zero_division=0))
        gb_f1 = float(f1_score(y, gb_preds, zero_division=0))

        if gb_f1 > rf_f1:
            model = gb_clf
            chosen_algo = "GradientBoostingClassifier"
            cv_preds = gb_preds
            cv_probs = cross_val_predict(GradientBoostingClassifier(n_estimators=60, max_depth=3, random_state=42), X, y, cv=cv, method="predict_proba")[:, 1]
        else:
            model = rf_clf
            chosen_algo = "RandomForestClassifier"
            cv_preds = rf_preds
            cv_probs = cross_val_predict(RandomForestClassifier(n_estimators=80, max_depth=5, random_state=42), X, y, cv=cv, method="predict_proba")[:, 1]

        in_sample_preds = model.predict(X)
        eval_acc = float(accuracy_score(y, cv_preds))
        eval_f1 = float(f1_score(y, cv_preds, zero_division=0))
        eval_roc_auc = float(roc_auc_score(y, cv_probs))
        validation_mode = f"{n_splits}-fold-stratified-cv"
    else:
        in_sample_preds = model.predict(X)
        eval_acc = float(accuracy_score(y, in_sample_preds))
        eval_f1 = float(f1_score(y, in_sample_preds, zero_division=0))
        if len(unique_classes) >= 2 and hasattr(model, "predict_proba"):
            eval_roc_auc = float(roc_auc_score(y, model.predict_proba(X)[:, 1]))
        validation_mode = "in-sample-small-n"

    baseline_stats = {
        col: {
            "mean": round(float(np.mean(X[:, idx])), 4),
            "std": round(float(np.std(X[:, idx]) or 1.0), 4),
        }
        for idx, col in enumerate(DELAY_FEATURE_COLUMNS)
    }

    metrics: dict[str, Any] = {
        "accuracy": round(eval_acc, 4),
        "f1_score": round(eval_f1, 4),
        "roc_auc": round(eval_roc_auc, 4) if eval_roc_auc is not None else 0.5,
        "train_accuracy": round(float(accuracy_score(y, in_sample_preds)), 4),
        "positive_delay_rate": round(float(np.mean(y)), 4),
        "validation_mode": validation_mode,
        "leakage_free": True,
    }
    return save_model_artifact(
        model_name="schedule_delay_rf",
        model_obj={"model": model, "features": DELAY_FEATURE_COLUMNS, "baseline_stats": baseline_stats},
        algorithm=chosen_algo,
        metrics=metrics,
        feature_importances=_feature_importance_dict(model, DELAY_FEATURE_COLUMNS),
        sample_count=len(y),
        artifacts_dir=artifacts_dir,
    )


def compute_model_drift(
    projects_df: pd.DataFrame,
    artifacts_dir: Path | None = None,
) -> dict[str, Any]:
    """Evalúa Data Drift (desviación estandarizada de media por feature vs baseline de entrenamiento)."""
    if projects_df.empty:
        return {"overall_status": "HEALTHY", "avg_drift_score": 0.0, "features": []}

    raw_cost = load_model_artifact("cost_overrun_rf", artifacts_dir)
    if not isinstance(raw_cost, dict) or "baseline_stats" not in raw_cost:
        train_cost_overrun_model(projects_df, artifacts_dir)
        raw_cost = load_model_artifact("cost_overrun_rf", artifacts_dir)

    baseline = raw_cost.get("baseline_stats", {}) if isinstance(raw_cost, dict) else {}
    cols = list(raw_cost.get("features", COST_FEATURE_COLUMNS)) if isinstance(raw_cost, dict) else COST_FEATURE_COLUMNS
    X = _extract_feature_matrix(projects_df, cols)

    feature_drifts: list[dict[str, Any]] = []
    for idx, col in enumerate(cols):
        cur_mean = float(np.mean(X[:, idx]))
        base = baseline.get(col, {"mean": cur_mean, "std": 1.0})
        base_mean = float(base.get("mean", cur_mean))
        base_std = max(float(base.get("std", 1.0)), 1e-6)
        z_shift = abs(cur_mean - base_mean) / base_std
        status = "CRITICAL" if z_shift >= 1.5 else ("WARNING" if z_shift >= 0.75 else "HEALTHY")
        feature_drifts.append(
            {
                "feature": col,
                "baseline_mean": round(base_mean, 3),
                "current_mean": round(cur_mean, 3),
                "drift_score": round(z_shift, 3),
                "status": status,
            }
        )

    avg_drift = round(float(np.mean([f["drift_score"] for f in feature_drifts])), 3) if feature_drifts else 0.0
    overall = "DRIFT_CRITICAL" if avg_drift >= 1.5 else ("DRIFT_WARNING" if avg_drift >= 0.75 else "HEALTHY")
    return {
        "overall_status": overall,
        "avg_drift_score": avg_drift,
        "features": feature_drifts,
    }


def _unwrap_artifact(artifact: Any, default_features: list[str]) -> tuple[Any, list[str]]:
    if isinstance(artifact, dict) and "model" in artifact:
        return artifact["model"], list(artifact.get("features", default_features))
    return artifact, default_features


def predict_project_ml_insights(
    projects_df: pd.DataFrame,
    artifacts_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Genera inferencias combinadas de sobrecosto y probabilidad de retraso usando modelos versionados."""
    if projects_df.empty:
        return []

    raw_cost = load_model_artifact("cost_overrun_rf", artifacts_dir)
    raw_delay = load_model_artifact("schedule_delay_rf", artifacts_dir)

    # Re-entrenar si no existe o si es un artefacto legacy incompatible con el nuevo esquema sin leakage
    if raw_cost is None or not isinstance(raw_cost, dict):
        train_cost_overrun_model(projects_df, artifacts_dir)
        raw_cost = load_model_artifact("cost_overrun_rf", artifacts_dir)
    if raw_delay is None or not isinstance(raw_delay, dict):
        train_schedule_delay_model(projects_df, artifacts_dir)
        raw_delay = load_model_artifact("schedule_delay_rf", artifacts_dir)

    cost_model, cost_cols = _unwrap_artifact(raw_cost, COST_FEATURE_COLUMNS)
    delay_model, delay_cols = _unwrap_artifact(raw_delay, DELAY_FEATURE_COLUMNS)

    X_cost = _extract_feature_matrix(projects_df, cost_cols)
    X_delay = _extract_feature_matrix(projects_df, delay_cols)

    overrun_preds = cost_model.predict(X_cost)

    if hasattr(delay_model, "classes_") and len(delay_model.classes_) == 2:
        delay_probs = delay_model.predict_proba(X_delay)[:, 1]
    else:
        only_cls = int(delay_model.classes_[0]) if hasattr(delay_model, "classes_") else 0
        delay_probs = np.full(len(X_delay), float(only_cls))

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

