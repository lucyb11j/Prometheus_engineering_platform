from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.core.database import Base, get_db, init_platform_schema
from backend.main import app
from backend.services.auth_service import ensure_default_admin


@pytest.fixture()
def api_client():
    test_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        execution_options={"schema_translate_map": {"app": None}},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    with test_engine.begin() as conn:
        Base.metadata.create_all(bind=conn)

    seed_db = TestingSessionLocal()
    ensure_default_admin(seed_db)
    seed_db.close()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app, raise_server_exceptions=True) as client:
        yield client
    app.dependency_overrides.clear()
    test_engine.dispose()


def _login(client: TestClient, username: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["access_token"]


def test_health_metrics_and_auth_flow(api_client: TestClient):
    health = api_client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    metrics = api_client.get("/metrics")
    assert metrics.status_code == 200
    assert "pap_http_requests_total" in metrics.text

    bad = api_client.post("/api/v1/auth/login", json={"username": "admin", "password": "wrong"})
    assert bad.status_code == 401

    token = _login(api_client, "admin", "Admin123!")
    headers = {"Authorization": f"Bearer {token}"}

    me = api_client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["data"]["role"] == "Admin"

    # US-002: cambio de contraseña
    chg = api_client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "Admin123!", "new_password": "NewPassword123!"},
    )
    assert chg.status_code == 200
    assert _login(api_client, "admin", "NewPassword123!")
    # Restaurar contraseña
    api_client.post(
        "/api/v1/auth/change-password",
        headers={"Authorization": f"Bearer {_login(api_client, 'admin', 'NewPassword123!')}"},
        json={"current_password": "NewPassword123!", "new_password": "Admin123!"},
    )

    logout = api_client.post("/api/v1/auth/logout", headers=headers)
    assert logout.status_code == 200


def test_user_admin_and_rbac_enforcement(api_client: TestClient):
    admin_token = _login(api_client, "admin", "Admin123!")
    admin_hdr = {"Authorization": f"Bearer {admin_token}"}

    # Crear Engineer y Analyst
    r_eng = api_client.post(
        "/api/v1/users",
        headers=admin_hdr,
        json={
            "username": "eng_carlos",
            "email": "carlos@prometheus.local",
            "full_name": "Carlos Ingeniero",
            "password": "Password123!",
            "role": "Engineer",
        },
    )
    assert r_eng.status_code == 201
    eng_id = r_eng.json()["data"]["user_id"]

    r_ana = api_client.post(
        "/api/v1/users",
        headers=admin_hdr,
        json={
            "username": "ana_lucia",
            "email": "lucia@prometheus.local",
            "full_name": "Lucia Analista",
            "password": "Password123!",
            "role": "Analyst",
        },
    )
    assert r_ana.status_code == 201

    # Search
    search_resp = api_client.get("/api/v1/users?search=carlos", headers=admin_hdr)
    assert len(search_resp.json()["data"]) == 1

    # RBAC: Analyst no puede gestionar usuarios ni registrar fuentes
    ana_token = _login(api_client, "ana_lucia", "Password123!")
    ana_hdr = {"Authorization": f"Bearer {ana_token}"}
    assert api_client.get("/api/v1/users", headers=ana_hdr).status_code == 403
    assert (
        api_client.post(
            "/api/v1/sources",
            headers=ana_hdr,
            json={"name": "Unauthorized", "source_type": "csv", "connection_config": {}},
        ).status_code
        == 403
    )

    # RBAC: Engineer tampoco puede administrar usuarios ni Analyst ejecutar ETL
    eng_token = _login(api_client, "eng_carlos", "Password123!")
    eng_hdr = {"Authorization": f"Bearer {eng_token}"}
    assert api_client.get("/api/v1/users", headers=eng_hdr).status_code == 403
    assert api_client.post("/api/v1/etl/run", headers=ana_hdr, json={"mode": "api"}).status_code == 403

    # Admin actualiza y deshabilita usuario
    upd = api_client.put(
        f"/api/v1/users/{eng_id}",
        headers=admin_hdr,
        json={"full_name": "Carlos Senior"},
    )
    assert upd.json()["data"]["full_name"] == "Carlos Senior"

    audit = api_client.get("/api/v1/users/audit", headers=admin_hdr)
    assert audit.status_code == 200
    assert len(audit.json()["data"]) >= 3


def test_data_source_registration_masking_test_and_preview(api_client: TestClient, tmp_path: Path):
    admin_token = _login(api_client, "admin", "Admin123!")
    admin_hdr = {"Authorization": f"Bearer {admin_token}"}

    # Crear Engineer para probar permisos E03
    api_client.post(
        "/api/v1/users",
        headers=admin_hdr,
        json={
            "username": "eng_sources",
            "email": "sources@prometheus.local",
            "full_name": "Source Engineer",
            "password": "Password123!",
            "role": "Engineer",
        },
    )
    eng_token = _login(api_client, "eng_sources", "Password123!")
    eng_hdr = {"Authorization": f"Bearer {eng_token}"}

    csv_file = tmp_path / "field_costs.csv"
    csv_file.write_text("project_id,actual_cost\nP-100,45000\nP-200,82000\n", encoding="utf-8")

    reg = api_client.post(
        "/api/v1/sources",
        headers=eng_hdr,
        json={
            "name": "Field Costs CSV",
            "source_type": "csv",
            "description": "Partes diarios reales en CSV",
            "connection_config": {"file_path": str(csv_file), "required_columns": ["project_id", "actual_cost"]},
        },
    )
    assert reg.status_code == 201
    source_id = reg.json()["data"]["source_id"]

    # Verificar test-connection real sobre CSV
    test_conn = api_client.post(f"/api/v1/sources/{source_id}/test-connection", headers=eng_hdr)
    assert test_conn.status_code == 200
    assert test_conn.json()["data"]["ok"] is True

    # Verificar preview real de filas
    prev = api_client.post(f"/api/v1/sources/{source_id}/preview?limit=1", headers=eng_hdr)
    assert prev.status_code == 200
    assert prev.json()["data"]["row_count"] == 1
    assert prev.json()["data"]["records"][0]["project_id"] == "P-100"

    # Verificar enmascaramiento de secretos en fuente Postgres
    pg_reg = api_client.post(
        "/api/v1/sources",
        headers=eng_hdr,
        json={
            "name": "External ERP DB",
            "source_type": "postgres",
            "connection_config": {
                "host": "erp.internal",
                "port": 5432,
                "dbname": "erp",
                "user": "readonly",
                "password": "super-secret-password",
            },
        },
    )
    assert pg_reg.status_code == 201
    assert pg_reg.json()["data"]["connection_config"]["password"] == "***"


def test_live_postgres_warehouse_endpoints():
    """Valida contra PostgreSQL 16 real los endpoints de Analytics y Auditoría ETL."""
    init_platform_schema()
    with TestClient(app) as client:
        token = _login(client, "admin", "Admin123!")
        hdr = {"Authorization": f"Bearer {token}"}

        summary = client.get("/api/v1/analytics/executive-summary", headers=hdr)
        assert summary.status_code == 200
        assert summary.json()["data"]["total_projects"] >= 1

        projects = client.get("/api/v1/analytics/projects", headers=hdr)
        assert projects.status_code == 200
        proj_list = projects.json()["data"]
        assert len(proj_list) >= 1

        first_id = proj_list[0]["project_id"]
        detail = client.get(f"/api/v1/analytics/projects/{first_id}", headers=hdr)
        assert detail.status_code == 200
        assert detail.json()["data"]["project"]["project_id"] == first_id
        assert "schedule_curve" in detail.json()["data"]

        trends = client.get("/api/v1/analytics/portfolio-trends", headers=hdr)
        assert trends.status_code == 200
        assert "monthly_costs" in trends.json()["data"]

        maint = client.get("/api/v1/analytics/maintenance", headers=hdr)
        assert maint.status_code == 200
        assert maint.json()["data"]["summary"]["equipment_count"] >= 1

        wf = client.get("/api/v1/analytics/workforce", headers=hdr)
        assert wf.status_code == 200
        assert wf.json()["data"]["summary"]["employee_count"] >= 1

        history = client.get("/api/v1/etl/history?limit=5", headers=hdr)
        assert history.status_code == 200

