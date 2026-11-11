from fastapi.testclient import TestClient

from backend.core.database import init_platform_schema
from backend.main import app


def _login(client: TestClient, username: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    return resp.json()["data"]["access_token"]


def test_digital_twin_overview_stress_and_telemetry():
    init_platform_schema()
    with TestClient(app) as client:
        token = _login(client, "admin", "Admin123!")
        hdr = {"Authorization": f"Bearer {token}"}

        base = client.get("/api/v1/digital-twin/overview", headers=hdr)
        assert base.status_code == 200
        base_data = base.json()["data"]
        assert base_data["summary"]["total_assets"] >= 1
        assert len(base_data["sites"]) >= 1

        stressed = client.get(
            "/api/v1/digital-twin/overview?load_factor_pct=145&ambient_temp_delta=15",
            headers=hdr,
        )
        assert stressed.status_code == 200
        assert (
            stressed.json()["data"]["summary"]["avg_twin_health"]
            <= base_data["summary"]["avg_twin_health"]
        )

        first_eq = base_data["assets"][0]["equipment_id"]
        detail = client.get(f"/api/v1/digital-twin/assets/{first_eq}", headers=hdr)
        assert detail.status_code == 200
        detail_data = detail.json()["data"]
        assert detail_data["equipment"]["equipment_id"] == first_eq
        assert "telemetry_series" in detail_data
        assert "sensor_types" in detail_data

        missing = client.get("/api/v1/digital-twin/assets/NON-EXISTENT-EQ", headers=hdr)
        assert missing.status_code == 404

        iot_post = client.post(
            "/api/v1/digital-twin/telemetry",
            headers=hdr,
            json={
                "equipment_id": first_eq,
                "sensor_type": "temperature",
                "reading_value": 68.5,
                "unit": "°C",
            },
        )
        assert iot_post.status_code == 201
        assert iot_post.json()["data"]["equipment_id"] == first_eq

    # Limpiar lectura sintética de prueba para no contaminar el gemelo en vivo
    from sqlalchemy import text
    from backend.core.database import engine
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM raw.scada_readings WHERE source_system = 'iot_twin_stream'"))
        conn.execute(text("DELETE FROM curated.fact_scada_readings WHERE reading_value = 68.5 AND equipment_key IN (SELECT equipment_key FROM curated.dim_equipment WHERE equipment_id = :eid)"), {"eid": first_eq})

