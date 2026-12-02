from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from typing import Any

import joblib

logger = logging.getLogger("prometheus.ml.registry")
DEFAULT_ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"


def _registry_path(artifacts_dir: Path | None = None) -> Path:
    base = artifacts_dir or DEFAULT_ARTIFACTS_DIR
    base.mkdir(parents=True, exist_ok=True)
    return base / "registry.json"


def _read_registry(artifacts_dir: Path | None = None) -> dict[str, Any]:
    reg_file = _registry_path(artifacts_dir)
    if not reg_file.exists():
        return {"models": {}}
    try:
        return json.loads(reg_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        logger.warning("Failed to parse ML registry %s: %s", reg_file, exc)
        return {"models": {}}


def save_model_artifact(
    model_name: str,
    model_obj: Any,
    algorithm: str,
    metrics: dict[str, Any],
    feature_importances: dict[str, float] | None = None,
    sample_count: int = 0,
    artifacts_dir: Path | None = None,
) -> dict[str, Any]:
    """D23 / D28: Serializa un modelo entrenado con joblib y registra sus métricas."""
    base = artifacts_dir or DEFAULT_ARTIFACTS_DIR
    base.mkdir(parents=True, exist_ok=True)
    artifact_file = base / f"{model_name}.joblib"
    joblib.dump(model_obj, artifact_file)

    registry = _read_registry(base)
    prev_version = int(registry.get("models", {}).get(model_name, {}).get("version", 0))
    entry = {
        "model_name": model_name,
        "version": prev_version + 1,
        "algorithm": algorithm,
        "artifact_path": str(artifact_file),
        "sample_count": int(sample_count),
        "metrics": metrics,
        "feature_importances": feature_importances or {},
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "monitoring_status": "HEALTHY" if sample_count >= 5 else "LOW_SAMPLE_WARNING",
    }
    registry.setdefault("models", {})[model_name] = entry
    history = registry.setdefault("run_history", [])
    history.append(
        {
            "run_id": f"{model_name}-v{entry['version']}",
            "model_name": model_name,
            "version": entry["version"],
            "algorithm": algorithm,
            "sample_count": int(sample_count),
            "metrics": metrics,
            "trained_at": entry["trained_at"],
        }
    )
    registry["run_history"] = history[-30:]
    _registry_path(base).write_text(json.dumps(registry, indent=2), encoding="utf-8")
    return entry


def load_model_artifact(model_name: str, artifacts_dir: Path | None = None) -> Any | None:
    base = artifacts_dir or DEFAULT_ARTIFACTS_DIR
    artifact_file = base / f"{model_name}.joblib"
    if not artifact_file.exists():
        return None
    return joblib.load(artifact_file)


def list_registered_models(artifacts_dir: Path | None = None) -> list[dict[str, Any]]:
    registry = _read_registry(artifacts_dir)
    return list(registry.get("models", {}).values())


def list_model_run_history(artifacts_dir: Path | None = None, limit: int = 20) -> list[dict[str, Any]]:
    registry = _read_registry(artifacts_dir)
    return list(reversed(registry.get("run_history", [])))[:limit]

