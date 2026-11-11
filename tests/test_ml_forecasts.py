from pathlib import Path

from fastapi.testclient import TestClient
import pandas as pd

from backend.core.database import init_platform_schema
from backend.main import app
from ml.anomaly import detect_scada_anomalies, train_scada_anomaly_model
from ml.forecasting import (
    compute_risk_scores,
    forecast_portfolio_costs,
    forecast_portfolio_schedule,
    forecast_project_trajectory,
    predict_equipment_failures,
)
from ml.models import (
    predict_project_ml_insights,
    train_cost_overrun_model,
    train_schedule_delay_model,
)
from ml.registry import list_registered_models


def test_linear_cost_trajectory_and_confidence_bands():
    ts = pd.DataFrame(
        [
            {"project_id": "P-1", "period": "2026-07", "planned_cost": 100000, "actual_cost": 105000},
            {"project_id": "P-1", "period": "2026-08", "planned_cost": 110000, "actual_cost": 120000},
            {"project_id": "P-1", "period": "2026-09", "planned_cost": 120000, "actual_cost": 135000},
        ]
    )
    traj = forecast_project_trajectory(ts, budget=1000000, cpi=0.92, horizon_months=3)
    assert traj["model_type"] == "LinearRegression"
    assert len(traj["historical"]) == 3
    assert len(traj["forecast"]) == 3
    assert traj["forecast"][0]["period"] == "2026-10"
    for pt in traj["forecast"]:
        assert pt["lower_bound"] <= pt["predicted_cost"] <= pt["upper_bound"]


def test_portfolio_schedule_equipment_and_risk_scoring():
    projects = pd.DataFrame(
        [
            {
                "project_key": 1,
                "project_id": "P-1",
                "project_name": "Plant Alpha",
                "budget": 500000,
                "total_actual_cost": 300000,
                "cpi": 0.85,
                "avg_spi": 0.80,
                "latest_actual_progress": 50.0,
                "latest_planned_progress": 62.0,
            }
        ]
    )
    cost_ts = pd.DataFrame(
        [
            {"project_id": "P-1", "period": "2026-08", "planned_cost": 100000, "actual_cost": 140000},
            {"project_id": "P-1", "period": "2026-09", "planned_cost": 110000, "actual_cost": 160000},
        ]
    )
    sched_ts = pd.DataFrame(
        [
            {"project_key": 1, "period": "2026-08-01", "planned_progress": 40.0, "actual_progress": 32.0, "spi": 0.80},
            {"project_key": 1, "period": "2026-09-01", "planned_progress": 62.0, "actual_progress": 50.0, "spi": 0.80},
        ]
    )

    cost_res = forecast_portfolio_costs(projects, cost_ts)
    assert cost_res[0]["predicted_eac"] > 500000
    assert cost_res[0]["cost_risk_status"] == "Overrun Risk"

    sched_res = forecast_portfolio_schedule(projects, sched_ts)
    assert sched_res[0]["estimated_delay_days"] > 0
    assert sched_res[0]["schedule_status"] == "Critical Delay"

    equip_df = pd.DataFrame(
        [
            {
                "equipment_id": "EQ-01",
                "equipment_name": "Turbine A",
                "equipment_type": "Turbine",
                "event_count": 6,
                "corrective_count": 5,
                "total_downtime_hours": 48.0,
            }
        ]
    )
    eq_preds = predict_equipment_failures(equip_df)
    assert 0.65 <= eq_preds[0]["failure_probability"] <= 0.96
    assert eq_preds[0]["failure_risk_tier"] == "Critical"

    risk_df = pd.DataFrame(
        [
            {
                "risk_id": "R-01",
                "project_id": "P-1",
                "project_name": "Plant Alpha",
                "risk_name": "Supply Delay",
                "risk_category": "Supply Chain",
                "probability": 0.5,
                "impact_cost": 80000,
                "impact_days": 20,
                "risk_score": 8.0,
                "computed_risk_level": "Critical",
            }
        ]
    )
    scored = compute_risk_scores(risk_df)
    assert scored[0]["emv_cost"] == 40000.0
    assert "proveedor" in scored[0]["recommended_mitigation"].lower()


def test_live_forecasts_endpoints():
    init_platform_schema()
    with TestClient(app) as client:
        login = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin123!"})
        assert login.status_code == 200
        hdr = {"Authorization": f"Bearer {login.json()['data']['access_token']}"}

        resp = client.get("/api/v1/forecasts/portfolio?horizon_months=3", headers=hdr)
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert len(data["cost_forecasts"]) >= 1
        pid = data["cost_forecasts"][0]["project_id"]

        proj_resp = client.get(f"/api/v1/forecasts/projects/{pid}?horizon_months=3", headers=hdr)
        assert proj_resp.status_code == 200
        assert len(proj_resp.json()["data"]["forecast"]) == 3

        train_resp = client.post("/api/v1/forecasts/ml/train", headers=hdr)
        assert train_resp.status_code == 200
        assert len(train_resp.json()["data"]["models_trained"]) == 3

        ml_status = client.get("/api/v1/forecasts/ml/status", headers=hdr)
        assert ml_status.status_code == 200
        assert len(ml_status.json()["data"]["models"]) >= 3


def test_release5_random_forest_and_scada_anomaly_pipeline(tmp_path: Path):
    projects_df = pd.DataFrame(
        [
            {"project_id": "P-1", "project_name": "Dam", "budget": 500000, "total_planned_cost": 200000, "total_actual_cost": 250000, "cpi": 0.80, "avg_spi": 0.82, "latest_actual_progress": 40, "risk_count": 4, "avg_risk_score": 7.5},
            {"project_id": "P-2", "project_name": "Road", "budget": 400000, "total_planned_cost": 180000, "total_actual_cost": 175000, "cpi": 1.03, "avg_spi": 1.01, "latest_actual_progress": 60, "risk_count": 1, "avg_risk_score": 2.0},
            {"project_id": "P-3", "project_name": "Port", "budget": 600000, "total_planned_cost": 300000, "total_actual_cost": 360000, "cpi": 0.83, "avg_spi": 0.88, "latest_actual_progress": 45, "risk_count": 3, "avg_risk_score": 6.0},
            {"project_id": "P-4", "project_name": "Grid", "budget": 300000, "total_planned_cost": 120000, "total_actual_cost": 115000, "cpi": 1.04, "avg_spi": 0.99, "latest_actual_progress": 75, "risk_count": 1, "avg_risk_score": 1.5},
            {"project_id": "P-5", "project_name": "Plant", "budget": 700000, "total_planned_cost": 350000, "total_actual_cost": 345000, "cpi": 1.01, "avg_spi": 0.97, "latest_actual_progress": 55, "risk_count": 2, "avg_risk_score": 3.0},
        ]
    )

    cost_meta = train_cost_overrun_model(projects_df, artifacts_dir=tmp_path)
    delay_meta = train_schedule_delay_model(projects_df, artifacts_dir=tmp_path)
    assert cost_meta["version"] == 1
    assert delay_meta["metrics"]["accuracy"] >= 0.8

    insights = predict_project_ml_insights(projects_df, artifacts_dir=tmp_path)
    assert len(insights) == 5
    assert insights[0]["project_id"] in {"P-1", "P-3"}

    # SCADA anomaly detection: normal readings ~50 + clear spike 500
    scada_rows = [
        {"equipment_id": f"EQ-{i}", "sensor_type": "vibration", "reading_value": 50.0 + (i % 3), "unit": "mm/s", "reading_timestamp": f"2026-11-11T0{i%9}:00:00"}
        for i in range(24)
    ]
    scada_rows.append({"equipment_id": "EQ-SPIKE", "sensor_type": "vibration", "reading_value": 500.0, "unit": "mm/s", "reading_timestamp": "2026-11-11T10:00:00"})
    scada_df = pd.DataFrame(scada_rows)

    scada_meta = train_scada_anomaly_model(scada_df, contamination=0.05, artifacts_dir=tmp_path)
    assert scada_meta["sample_count"] == 25
    anomalies = detect_scada_anomalies(scada_df, artifacts_dir=tmp_path)
    assert any(a["equipment_id"] == "EQ-SPIKE" for a in anomalies)
    assert len(list_registered_models(artifacts_dir=tmp_path)) == 3

