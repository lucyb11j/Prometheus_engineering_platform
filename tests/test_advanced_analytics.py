from fastapi.testclient import TestClient
import pandas as pd

from backend.core.database import init_platform_schema
from backend.main import app
from ml.optimization import (
    optimize_resource_allocation,
    run_monte_carlo_cost_simulation,
    run_scenario_and_sensitivity_analysis,
)


def test_monte_carlo_scenarios_and_linear_optimization():
    projects_df = pd.DataFrame(
        [
            {"project_id": "P-1", "project_name": "Hydro", "budget": 500000, "total_planned_cost": 250000, "total_actual_cost": 260000, "cpi": 0.90, "avg_spi": 0.80, "risk_count": 3},
            {"project_id": "P-2", "project_name": "Bridge", "budget": 300000, "total_planned_cost": 150000, "total_actual_cost": 140000, "cpi": 1.05, "avg_spi": 0.99, "risk_count": 1},
        ]
    )
    risk_df = pd.DataFrame(
        [
            {"project_id": "P-1", "probability": 0.5, "impact_cost": 80000},
            {"project_id": "P-2", "probability": 0.2, "impact_cost": 20000},
        ]
    )

    mc = run_monte_carlo_cost_simulation(projects_df, risk_df, iterations=1000)
    assert mc["p10"] <= mc["p50"] <= mc["p80"] <= mc["p90"]
    assert len(mc["histogram"]) == 12

    scen = run_scenario_and_sensitivity_analysis(projects_df, risk_df, cost_shock_pct=10, risk_mitigation_pct=40)
    assert len(scen["scenarios"]) == 4
    assert len(scen["sensitivity"]) == 3

    opt = optimize_resource_allocation(projects_df, extra_budget=200000)
    assert opt["status"] == "OPTIMAL"
    assert 0 < opt["total_allocated"] <= 200000.01
    # El proyecto con menor SPI (P-1) debe recibir prioridad
    assert opt["allocations"][0]["project_id"] == "P-1"


def test_live_advanced_and_copilot_endpoints():
    init_platform_schema()
    with TestClient(app) as client:
        login = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin123!"})
        assert login.status_code == 200
        hdr = {"Authorization": f"Bearer {login.json()['data']['access_token']}"}

        mc_resp = client.post("/api/v1/advanced/monte-carlo", json={"iterations": 500}, headers=hdr)
        assert mc_resp.status_code == 200
        assert mc_resp.json()["data"]["p50"] > 0

        sc_resp = client.post("/api/v1/advanced/scenarios", json={"cost_shock_pct": 10}, headers=hdr)
        assert sc_resp.status_code == 200
        assert len(sc_resp.json()["data"]["scenarios"]) == 4

        opt_resp = client.post("/api/v1/advanced/optimize-resources", json={"extra_budget": 150000}, headers=hdr)
        assert opt_resp.status_code == 200
        assert opt_resp.json()["data"]["status"] == "OPTIMAL"

        for prompt, expected_intent in [
            ("¿Qué proyectos tienen retraso?", "schedule_status"),
            ("¿Qué equipos fallarán?", "equipment_health"),
            ("Muestra los riesgos críticos", "risk_monitoring"),
            ("Resumen de sobrecostos", "cost_forecast"),
        ]:
            cop = client.post("/api/v1/advanced/copilot", json={"question": prompt}, headers=hdr)
            assert cop.status_code == 200
            assert cop.json()["data"]["intent"] == expected_intent
            assert len(cop.json()["data"]["answer"]) > 10

