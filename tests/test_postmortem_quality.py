import base64
from datetime import datetime, timezone
from pathlib import Path
import uuid

from fastapi.testclient import TestClient
import pandas as pd
import pytest

from backend.core.config import Settings
from backend.core.crypto import decrypt_sensitive_config, encrypt_sensitive_config
from backend.core.database import SessionLocal, init_platform_schema
from backend.core.totp import get_totp_code
from backend.main import app
from backend.models.platform_models import (
    AlertAcknowledgement,
    DataSourceRegistry,
    EtlDlqEntry,
    EtlJobRecord,
    EtlSchedule,
    PlatformUser,
)
from backend.services.etl_service import reconcile_orphan_jobs
from backend.services.scheduler_service import cron_matches
from etl.config.database import DatabaseConfig
from ml.forecasting import forecast_portfolio_schedule, predict_equipment_failures
from ml.models import (
    COST_FEATURE_COLUMNS,
    DELAY_FEATURE_COLUMNS,
    train_cost_overrun_model,
    train_schedule_delay_model,
)


def test_ml_models_have_no_feature_leakage(tmp_path: Path):
    """P0: Verifica que los modelos RF no incluyan el target derivado entre sus features."""
    assert "cpi" not in COST_FEATURE_COLUMNS
    assert "total_actual_cost" not in COST_FEATURE_COLUMNS
    assert "avg_spi" not in DELAY_FEATURE_COLUMNS

    projects_df = pd.DataFrame(
        [
            {"project_id": f"P-{i}", "project_name": f"Proj {i}", "budget": 500000 + i * 50000, "total_planned_cost": 200000 + i * 10000, "total_actual_cost": 240000 if i % 2 == 0 else 190000, "cpi": 0.82 if i % 2 == 0 else 1.05, "avg_spi": 0.85 if i % 2 == 0 else 0.99, "latest_actual_progress": 40 + i * 5, "risk_count": 4 if i % 2 == 0 else 1, "avg_risk_score": 7.0 if i % 2 == 0 else 2.0}
            for i in range(1, 9)
        ]
    )
    cost_meta = train_cost_overrun_model(projects_df, artifacts_dir=tmp_path)
    delay_meta = train_schedule_delay_model(projects_df, artifacts_dir=tmp_path)

    assert cost_meta["metrics"]["leakage_free"] is True
    assert "cv" in cost_meta["metrics"]["validation_mode"]
    assert "rmse_pct" in cost_meta["metrics"]
    assert delay_meta["metrics"]["leakage_free"] is True
    assert "cv" in delay_meta["metrics"]["validation_mode"]
    assert "f1_score" in delay_meta["metrics"]


def test_equipment_reliability_metrics_and_rul():
    """P0/P1: Verifica MTTR, MTBF, disponibilidad [0-100] y RUL estimado."""
    df = pd.DataFrame(
        [
            {
                "equipment_id": "EQ-99",
                "equipment_name": "Haul Truck 797F",
                "equipment_type": "Truck",
                "event_count": 5,
                "corrective_count": 3,
                "total_downtime_hours": 60.0,
                "observation_days": 90,
            }
        ]
    )
    preds = predict_equipment_failures(df)
    assert len(preds) == 1
    p = preds[0]
    assert p["mttr_hours"] == 12.0
    assert p["mtbf_hours"] > 0
    assert 0.0 <= p["availability_pct"] <= 100.0
    assert p["estimated_rul_days"] >= 3


def test_schedule_forecast_uses_real_project_duration():
    """P0: Verifica que el retraso estimado use start_date/planned_end_date reales."""
    df = pd.DataFrame(
        [
            {
                "project_key": 1,
                "project_id": "P-LONG",
                "project_name": "Mega Dam",
                "avg_spi": 0.80,
                "latest_actual_progress": 50.0,
                "latest_planned_progress": 62.5,
                "start_date": "2026-01-01",
                "planned_end_date": "2027-01-01",
            }
        ]
    )
    res = forecast_portfolio_schedule(df, pd.DataFrame())
    assert res[0]["planned_duration_days"] == 365
    # 365 * (1/0.8 - 1) = 91 días (no hardcodeado a 180)
    assert res[0]["estimated_delay_days"] == 91


def test_production_security_validation_blocks_defaults():
    """P1: Verifica que ENVIRONMENT=production rechace secretos por defecto."""
    insecure = Settings(ENVIRONMENT="production")
    with pytest.raises(RuntimeError, match="Refusing to start in production"):
        insecure.validate_production_security()


def test_evm_kpis_maintenance_workforce_and_csv_export():
    """P0/P1: Verifica nuevos KPIs EVM, confiabilidad, laboral y exportación CSV (FR-070)."""
    init_platform_schema()
    with TestClient(app) as client:
        login = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin123!"})
        assert login.status_code == 200
        hdr = {"Authorization": f"Bearer {login.json()['data']['access_token']}"}

        exec_resp = client.get("/api/v1/analytics/executive-summary", headers=hdr)
        assert exec_resp.status_code == 200
        ex = exec_resp.json()["data"]
        assert "total_earned_value" in ex
        assert "avg_cpi" in ex
        assert "total_eac" in ex
        assert "budget_utilization_pct" in ex

        trends = client.get("/api/v1/analytics/portfolio-trends", headers=hdr)
        assert trends.status_code == 200
        assert "risk_heatmap" in trends.json()["data"]

        maint = client.get("/api/v1/analytics/maintenance", headers=hdr)
        assert maint.status_code == 200
        ms = maint.json()["data"]["summary"]
        assert 0.0 <= ms["availability_pct"] <= 100.0
        assert ms["mttr_hours"] >= 0
        assert ms["mtbf_hours"] >= 0

        wf = client.get("/api/v1/analytics/workforce", headers=hdr)
        assert wf.status_code == 200
        ws = wf.json()["data"]["summary"]
        assert "overtime_hours" in ws
        assert "total_labor_cost" in ws
        assert "utilization_rate_pct" in ws

        csv_resp = client.get("/api/v1/reports/executive/csv", headers=hdr)
        assert csv_resp.status_code == 200
        assert "text/csv" in csv_resp.headers["content-type"]
        assert "earned_value" in csv_resp.text


def test_credential_encryption_roundtrip_and_etl_prod_guard(monkeypatch):
    """C: Verifica cifrado Fernet en reposo de connection_config y guard de DB_PASSWORD en ETL."""
    raw = {
        "base_url": "https://erp.internal",
        "password": "SuperSecretPassword!99",
        "api_key": "tok_live_12345",
        "nested": {"connection_url": "postgresql://u:pass@host:5432/db"},
    }
    encrypted = encrypt_sensitive_config(raw)
    assert encrypted["base_url"] == raw["base_url"]
    assert encrypted["password"].startswith("enc:v1:")
    assert encrypted["api_key"].startswith("enc:v1:")
    assert encrypted["nested"]["connection_url"].startswith("enc:v1:")
    assert "SuperSecretPassword!99" not in str(encrypted)

    decrypted = decrypt_sensitive_config(encrypted)
    assert decrypted == raw

    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("DB_PASSWORD", raising=False)
    with pytest.raises(RuntimeError, match="DB_PASSWORD"):
        DatabaseConfig()


def test_jwt_logout_revocation_and_refresh_token_rotation():
    """C: Verifica revocación real en /auth/logout y rotación de refresh tokens en /auth/refresh."""
    init_platform_schema()
    with TestClient(app) as client:
        login = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin123!"})
        assert login.status_code == 200
        tokens = login.json()["data"]
        access1 = tokens["access_token"]
        refresh1 = tokens["refresh_token"]
        assert refresh1 is not None

        # Refresh rota el token y emite nuevo par
        ref = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh1})
        assert ref.status_code == 200
        tokens2 = ref.json()["data"]
        access2 = tokens2["access_token"]
        refresh2 = tokens2["refresh_token"]
        assert access2 != access1
        assert refresh2 != refresh1

        # Reutilizar refresh1 ya revocado debe fallar con 401
        reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh1})
        assert reuse.status_code == 401

        # Logout revoca access2 y refresh2 de inmediato
        hdr2 = {"Authorization": f"Bearer {access2}"}
        out = client.post("/api/v1/auth/logout", json={"refresh_token": refresh2}, headers=hdr2)
        assert out.status_code == 200
        assert out.json()["data"]["revoked"] is True

        # Usar access2 después de logout debe ser rechazado con 401
        me_after = client.get("/api/v1/auth/me", headers=hdr2)
        assert me_after.status_code == 401


def test_reconcile_orphan_etl_jobs():
    """C: Verifica que jobs ETL con PID muerto tras reinicio pasen a INTERRUPTED."""
    init_platform_schema()
    db = SessionLocal()
    fake_id = f"orphan-{uuid.uuid4()}"
    try:
        db.add(
            EtlJobRecord(
                job_id=fake_id,
                mode="api",
                pid=9999999,
                status="RUNNING",
                triggered_by="test",
                started_at=datetime.now(timezone.utc),
            )
        )
        db.commit()
        fixed = reconcile_orphan_jobs(db)
        assert fixed >= 1
        rec = db.query(EtlJobRecord).filter(EtlJobRecord.job_id == fake_id).first()
        assert rec is not None and rec.status == "INTERRUPTED"
    finally:
        db.query(EtlJobRecord).filter(EtlJobRecord.job_id == fake_id).delete()
        db.commit()
        db.close()


def test_fr001_mfa_totp_lifecycle():
    """FR-001: Verifica enrolamiento, validación en login y desactivación de MFA TOTP (RFC 6238)."""
    init_platform_schema()
    uname = f"mfa_test_{uuid.uuid4().hex[:8]}"
    with TestClient(app) as client:
        admin_login = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin123!"})
        assert admin_login.status_code == 200
        admin_hdr = {"Authorization": f"Bearer {admin_login.json()['data']['access_token']}"}

        created = client.post(
            "/api/v1/users",
            headers=admin_hdr,
            json={
                "username": uname,
                "email": f"{uname}@prometheus.local",
                "full_name": "MFA Test User",
                "role": "Analyst",
                "password": "UserPass123!",
            },
        )
        assert created.status_code == 201
        try:
            u_login = client.post("/api/v1/auth/login", json={"username": uname, "password": "UserPass123!"})
            assert u_login.status_code == 200
            u_hdr = {"Authorization": f"Bearer {u_login.json()['data']['access_token']}"}

            setup = client.post("/api/v1/auth/mfa/setup", headers=u_hdr)
            assert setup.status_code == 200
            secret = setup.json()["data"]["secret"]
            assert setup.json()["data"]["otpauth_uri"].startswith("otpauth://totp/")

            code = get_totp_code(secret)
            verify = client.post("/api/v1/auth/mfa/verify", headers=u_hdr, json={"code": code})
            assert verify.status_code == 200
            assert verify.json()["data"]["mfa_enabled"] is True

            # Login sin mfa_code debe fallar con 401
            no_mfa = client.post("/api/v1/auth/login", json={"username": uname, "password": "UserPass123!"})
            assert no_mfa.status_code == 401

            # Login con código TOTP válido debe aprobarse
            with_mfa = client.post(
                "/api/v1/auth/login",
                json={"username": uname, "password": "UserPass123!", "mfa_code": get_totp_code(secret)},
            )
            assert with_mfa.status_code == 200

            # Desactivar MFA
            disable = client.post(
                "/api/v1/auth/mfa/disable",
                headers=u_hdr,
                json={"code": get_totp_code(secret)},
            )
            assert disable.status_code == 200
            assert disable.json()["data"]["mfa_enabled"] is False
        finally:
            db = SessionLocal()
            try:
                db.query(PlatformUser).filter(PlatformUser.username == uname).delete()
                db.commit()
            finally:
                db.close()


def test_fr002_row_level_security_project_isolation():
    """FR-002: Verifica aislamiento de proyectos (RLS) por allowed_projects en analytics y CSV."""
    init_platform_schema()
    uname = f"rls_test_{uuid.uuid4().hex[:8]}"
    with TestClient(app) as client:
        admin_login = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin123!"})
        assert admin_login.status_code == 200
        admin_hdr = {"Authorization": f"Bearer {admin_login.json()['data']['access_token']}"}

        # Obtener 2 project_ids reales del portafolio
        all_prjs = client.get("/api/v1/analytics/projects", headers=admin_hdr).json()["data"]
        assert len(all_prjs) >= 2
        allowed_id = all_prjs[0]["project_id"]
        forbidden_id = all_prjs[1]["project_id"]

        created = client.post(
            "/api/v1/users",
            headers=admin_hdr,
            json={
                "username": uname,
                "email": f"{uname}@prometheus.local",
                "full_name": "RLS Scoped Analyst",
                "role": "Analyst",
                "password": "UserPass123!",
                "allowed_projects": [allowed_id],
            },
        )
        assert created.status_code == 201
        try:
            u_login = client.post("/api/v1/auth/login", json={"username": uname, "password": "UserPass123!"})
            assert u_login.status_code == 200
            u_hdr = {"Authorization": f"Bearer {u_login.json()['data']['access_token']}"}

            scoped = client.get("/api/v1/analytics/projects", headers=u_hdr)
            assert scoped.status_code == 200
            scoped_ids = [p["project_id"] for p in scoped.json()["data"]]
            assert scoped_ids == [allowed_id]

            denied = client.get(f"/api/v1/analytics/projects/{forbidden_id}", headers=u_hdr)
            assert denied.status_code == 403

            csv_scoped = client.get("/api/v1/reports/executive/csv", headers=u_hdr)
            assert csv_scoped.status_code == 200
            assert allowed_id in csv_scoped.text
            assert forbidden_id not in csv_scoped.text
        finally:
            db = SessionLocal()
            try:
                db.query(PlatformUser).filter(PlatformUser.username == uname).delete()
                db.commit()
            finally:
                db.close()


def test_fr030_fr035_fr040_fr060_fr070_new_endpoints():
    """FR-030/035/040/060/070: Verifica Cash-Flow, WBS Costs, Horómetro/Combustible, Alertas y CSVs."""
    init_platform_schema()
    with TestClient(app) as client:
        login = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin123!"})
        assert login.status_code == 200
        hdr = {"Authorization": f"Bearer {login.json()['data']['access_token']}"}

        # FR-030: Cash-flow & Operating Margin
        cf = client.get("/api/v1/analytics/cashflow", headers=hdr)
        assert cf.status_code == 200
        cf_data = cf.json()["data"]
        assert "operating_margin_pct" in cf_data["summary"]
        assert "net_operating_cashflow" in cf_data["summary"]
        assert isinstance(cf_data["series"], list)

        # FR-035: WBS Cost Breakdown
        wbs = client.get("/api/v1/analytics/wbs-costs", headers=hdr)
        assert wbs.status_code == 200
        assert isinstance(wbs.json()["data"], list)
        if wbs.json()["data"]:
            assert "wbs_package" in wbs.json()["data"][0]

        # FR-040: Horometer & Fuel in Maintenance summary
        maint = client.get("/api/v1/analytics/maintenance", headers=hdr)
        assert maint.status_code == 200
        ms = maint.json()["data"]["summary"]
        assert ms["estimated_horometer_hours"] >= 0
        assert ms["estimated_fuel_liters"] >= 0

        # FR-060: Push Alerts & Webhooks evaluation + listing
        eval_resp = client.post("/api/v1/alerts/evaluate", headers=hdr)
        assert eval_resp.status_code == 200
        assert "dispatched_count" in eval_resp.json()["data"]

        list_resp = client.get("/api/v1/alerts", headers=hdr)
        assert list_resp.status_code == 200
        assert isinstance(list_resp.json()["data"], list)

        # FR-070: Filtered CSV exports
        costs_csv = client.get("/api/v1/reports/costs/csv", headers=hdr)
        assert costs_csv.status_code == 200
        assert "text/csv" in costs_csv.headers["content-type"]

        risks_csv = client.get("/api/v1/reports/risks/csv", headers=hdr)
        assert risks_csv.status_code == 200
        assert "text/csv" in risks_csv.headers["content-type"]


def test_section4_dashboard_kpis_drift_digital_twin_and_etl_observability():
    """Sección 4: Verifica nuevos KPIs ejecutivos, OEE/HSE, Drift MLOps, Gemelo Digital (geo/ack) y Observabilidad ETL."""
    init_platform_schema()
    with TestClient(app) as client:
        login = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin123!"})
        assert login.status_code == 200
        hdr = {"Authorization": f"Bearer {login.json()['data']['access_token']}"}

        # 1 & 2: Tendencia CPI/SPI y tendencia temporal de riesgos
        trends = client.get("/api/v1/analytics/portfolio-trends", headers=hdr)
        assert trends.status_code == 200
        tdata = trends.json()["data"]
        assert isinstance(tdata["monthly_evm_indices"], list)
        assert isinstance(tdata["risk_trend"], list)

        # 3: Mantenimiento OEE, Backlog y Treemap por categoría
        maint = client.get("/api/v1/analytics/maintenance", headers=hdr)
        assert maint.status_code == 200
        mdata = maint.json()["data"]
        assert 0.0 <= mdata["summary"]["oee_pct"] <= 100.0
        assert "work_order_backlog" in mdata["summary"]
        assert isinstance(mdata["by_category"], list)

        # 4: Workforce HSE (TRIR/LTIFR), ausentismo/rotación y tendencia mensual
        wf = client.get("/api/v1/analytics/workforce", headers=hdr)
        assert wf.status_code == 200
        wdata = wf.json()["data"]
        assert "trir" in wdata["summary"]
        assert "ltifr" in wdata["summary"]
        assert "days_without_lti" in wdata["summary"]
        assert "overtime_pct" in wdata["summary"]
        assert isinstance(wdata["trend"], list)

        # 5: Forecasting ML Status + Drift MLOps
        ml_st = client.get("/api/v1/forecasts/ml/status", headers=hdr)
        assert ml_st.status_code == 200
        drift = ml_st.json()["data"]["drift_report"]
        assert drift["overall_status"] in ("HEALTHY", "DRIFT_WARNING", "DRIFT_CRITICAL")
        assert isinstance(drift["features"], list)

        # 6: Digital Twin coords, conectividad y acknowledge de alerta
        dt = client.get("/api/v1/digital-twin/overview", headers=hdr)
        assert dt.status_code == 200
        dt_data = dt.json()["data"]
        assert "online_sensors" in dt_data["summary"]
        if dt_data["sites"]:
            assert "latitude" in dt_data["sites"][0] and "longitude" in dt_data["sites"][0]

        fake_alert_id = f"TEST-ACK-{uuid.uuid4().hex[:6]}"
        try:
            ack = client.post(
                f"/api/v1/digital-twin/alerts/{fake_alert_id}/acknowledge",
                headers=hdr,
                json={"status": "ACKNOWLEDGED", "note": "Verificado por test"},
            )
            assert ack.status_code == 200
            assert ack.json()["data"]["status"] == "ACKNOWLEDGED"
        finally:
            db = SessionLocal()
            try:
                db.query(AlertAcknowledgement).filter(AlertAcknowledgement.alert_id == fake_alert_id).delete()
                db.commit()
            finally:
                db.close()

        # 7: Observabilidad ETL (tasa rechazo, frescura, cuarentena, linaje, schedules cron) + X-Request-ID
        obs = client.get("/api/v1/etl/observability", headers=hdr)
        assert obs.status_code == 200
        assert obs.headers.get("X-Request-ID")
        odata = obs.json()["data"]
        assert "rejection_rate_pct" in odata["rejection_summary"]
        assert isinstance(odata["freshness"], list)
        assert len(odata["lineage_layers"]) == 4
        assert isinstance(odata["schedules"], list)

        sched_name = f"Test Cron {uuid.uuid4().hex[:6]}"
        created_sc = client.post(
            "/api/v1/etl/schedules",
            headers=hdr,
            json={"name": sched_name, "cron_expression": "30 4 * * *", "mode": "api"},
        )
        assert created_sc.status_code == 201
        sc_id = created_sc.json()["data"]["schedule_id"]
        try:
            toggled = client.patch(f"/api/v1/etl/schedules/{sc_id}/toggle", headers=hdr)
            assert toggled.status_code == 200
            assert toggled.json()["data"]["is_enabled"] is False
        finally:
            db = SessionLocal()
            try:
                db.query(EtlSchedule).filter(EtlSchedule.schedule_id == sc_id).delete()
                db.commit()
            finally:
                db.close()


def test_integration_filters_and_cron_scheduler():
    """Verifica filtros sincronizados en executive-summary/cashflow y parser Cron del scheduler."""
    assert cron_matches("0 5 * * *", datetime(2026, 12, 1, 5, 0, tzinfo=timezone.utc)) is True
    assert cron_matches("0 5 * * *", datetime(2026, 12, 1, 5, 1, tzinfo=timezone.utc)) is False
    assert cron_matches("*/15 8-18 * * 1-5", datetime(2026, 12, 1, 10, 30, tzinfo=timezone.utc)) is True

    init_platform_schema()
    with TestClient(app) as client:
        login = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin123!"})
        assert login.status_code == 200
        hdr = {"Authorization": f"Bearer {login.json()['data']['access_token']}"}

        all_prjs = client.get("/api/v1/analytics/projects", headers=hdr).json()["data"]
        sample_type = all_prjs[0]["project_type"]
        filtered_exec = client.get(
            f"/api/v1/analytics/executive-summary?project_type={sample_type}",
            headers=hdr,
        )
        assert filtered_exec.status_code == 200
        assert filtered_exec.json()["data"]["total_projects"] <= len(all_prjs)

        filtered_cf = client.get(
            f"/api/v1/analytics/cashflow?project_type={sample_type}",
            headers=hdr,
        )
        assert filtered_cf.status_code == 200
        assert "operating_margin_pct" in filtered_cf.json()["data"]["summary"]


def test_r1_to_r7_full_phase_completion():
    """R1–R7: Verifica DLQ con reintentos, Holt-Winters, AutoML + run_history, RAG Copilot y WebSocket Digital Twin."""
    init_platform_schema()
    with TestClient(app) as client:
        login = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin123!"})
        assert login.status_code == 200
        token = login.json()["data"]["access_token"]
        hdr = {"Authorization": f"Bearer {token}"}

        # R1: DLQ enqueue + retry -> RESOLVED
        enq = client.post(
            "/api/v1/etl/dlq",
            headers=hdr,
            json={
                "source_system": "erp",
                "entity_type": "staging.erp_transactions",
                "record_id": f"TX-{uuid.uuid4().hex[:6]}",
                "payload": {"amount": 12500.0, "currency": "USD"},
                "error_message": "Temporary timeout",
            },
        )
        assert enq.status_code == 201
        dlq_id = enq.json()["data"]["dlq_id"]
        try:
            retried = client.post(f"/api/v1/etl/dlq/{dlq_id}/retry", headers=hdr)
            assert retried.status_code == 200
            assert retried.json()["data"]["status"] == "RESOLVED"
        finally:
            db = SessionLocal()
            try:
                db.query(EtlDlqEntry).filter(EtlDlqEntry.dlq_id == dlq_id).delete()
                db.commit()
            finally:
                db.close()

        # R4 + R5: Forecasting Holt-Winters / AutoML + run_history
        train_resp = client.post("/api/v1/forecasts/ml/train", headers=hdr)
        assert train_resp.status_code == 200
        ml_st = client.get("/api/v1/forecasts/ml/status", headers=hdr)
        assert ml_st.status_code == 200
        assert len(ml_st.json()["data"]["run_history"]) >= 1

        # R6: Copilot TF-IDF RAG retrieval
        cop = client.post(
            "/api/v1/advanced/copilot",
            headers=hdr,
            json={"question": "¿Qué proyectos presentan mayor sobrecosto o retraso SPI?"},
        )
        assert cop.status_code == 200
        assert "[RAG Warehouse]" in cop.json()["data"]["answer"]

        # R7: WebSocket live telemetry stream
        with client.websocket_connect(f"/api/v1/digital-twin/ws/telemetry?token={token}&interval_sec=3") as ws:
            frame = ws.receive_json()
            assert frame["type"] == "digital_twin_snapshot"
            assert "assets" in frame["data"]
            assert "sites" in frame["data"]


def test_superadmin_console_and_multi_admin_org_hierarchy():
    """SuperAdmin: Verifica consola exclusiva, upload-ingest y aislamiento Multi-Admin por organización."""
    init_platform_schema()
    suffix = uuid.uuid4().hex[:6]
    admin_b_user = f"admin_b_{suffix}"
    analyst_b_user = f"ana_b_{suffix}"
    src_name = f"CSV Upload Test {suffix}"
    uploaded_file_path: Path | None = None
    created_source_id: int | None = None

    with TestClient(app) as client:
        # 1. Login SuperAdmin y Admin
        sa_login = client.post("/api/v1/auth/login", json={"username": "superadmin", "password": "SuperAdmin123!"})
        assert sa_login.status_code == 200
        sa_hdr = {"Authorization": f"Bearer {sa_login.json()['data']['access_token']}"}
        assert client.get("/api/v1/auth/me", headers=sa_hdr).json()["data"]["role"] == "SuperAdmin"

        adm_login = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin123!"})
        assert adm_login.status_code == 200
        adm_hdr = {"Authorization": f"Bearer {adm_login.json()['data']['access_token']}"}

        # 2. /superadmin/overview exclusivo para SuperAdmin (Admin -> 403)
        assert client.get("/api/v1/superadmin/overview", headers=adm_hdr).status_code == 403
        ov = client.get("/api/v1/superadmin/overview", headers=sa_hdr)
        assert ov.status_code == 200
        ov_data = ov.json()["data"]
        for key in (
            "summary",
            "data_verification",
            "sources_audit",
            "etl_timings",
            "platform_failures",
            "ml_monitoring",
            "digital_twin_monitoring",
            "organizations_hierarchy",
        ):
            assert key in ov_data
        assert ov_data["summary"]["total_users"] >= 2

        try:
            # 3. Upload directo de archivo CSV desde consola SuperAdmin
            csv_b64 = base64.b64encode(b"project_id,cost\nP6-PRJ001,12345.67\n").decode("ascii")
            up = client.post(
                "/api/v1/superadmin/upload-ingest",
                headers=sa_hdr,
                json={
                    "name": src_name,
                    "filename": f"sample_{suffix}.csv",
                    "source_type": "csv",
                    "target_table": "staging.custom_costs",
                    "content_base64": csv_b64,
                },
            )
            assert up.status_code == 201
            up_data = up.json()["data"]
            created_source_id = up_data["source_id"]
            uploaded_file_path = Path(up_data["saved_path"])
            assert uploaded_file_path.exists()
            assert up_data["estimated_rows"] == 1

            # 4. Jerarquía Multi-Admin por organización
            # Admin regular NO puede crear otro Admin ni SuperAdmin
            for forbidden_role in ("Admin", "SuperAdmin"):
                forb = client.post(
                    "/api/v1/users",
                    headers=adm_hdr,
                    json={
                        "username": f"forb_{forbidden_role.lower()}_{suffix}",
                        "email": f"forb_{forbidden_role.lower()}_{suffix}@prometheus.local",
                        "full_name": "Forbidden Escalation",
                        "role": forbidden_role,
                        "password": "UserPass123!",
                    },
                )
                assert forb.status_code == 403

            # SuperAdmin crea Admin para otra organización ("Minera Sur")
            adm_b = client.post(
                "/api/v1/users",
                headers=sa_hdr,
                json={
                    "username": admin_b_user,
                    "email": f"{admin_b_user}@minerasur.local",
                    "full_name": "Admin Minera Sur",
                    "role": "Admin",
                    "organization": "Minera Sur",
                    "password": "UserPass123!",
                },
            )
            assert adm_b.status_code == 201
            assert adm_b.json()["data"]["organization"] == "Minera Sur"

            # Admin B inicia sesión y crea un Analyst (queda aislado en "Minera Sur")
            adm_b_login = client.post("/api/v1/auth/login", json={"username": admin_b_user, "password": "UserPass123!"})
            assert adm_b_login.status_code == 200
            adm_b_hdr = {"Authorization": f"Bearer {adm_b_login.json()['data']['access_token']}"}

            ana_b = client.post(
                "/api/v1/users",
                headers=adm_b_hdr,
                json={
                    "username": analyst_b_user,
                    "email": f"{analyst_b_user}@minerasur.local",
                    "full_name": "Analyst Minera Sur",
                    "role": "Analyst",
                    "organization": "Prometheus Corporate",  # debe forzarse a "Minera Sur"
                    "password": "UserPass123!",
                },
            )
            assert ana_b.status_code == 201
            ana_b_data = ana_b.json()["data"]
            assert ana_b_data["organization"] == "Minera Sur"
            assert ana_b_data["managed_by"] == admin_b_user
            ana_b_id = ana_b_data["user_id"]

            # Admin A (Prometheus Corporate) NO ve ni puede modificar/desactivar usuarios de Minera Sur
            adm_a_list = client.get("/api/v1/users", headers=adm_hdr).json()["data"]
            assert all(u["username"] != analyst_b_user for u in adm_a_list)
            assert all(u["role"] != "SuperAdmin" for u in adm_a_list)
            assert client.patch(
                f"/api/v1/users/{ana_b_id}",
                headers=adm_hdr,
                json={"full_name": "Hijack Attempt"},
            ).status_code == 403
            assert client.delete(f"/api/v1/users/{ana_b_id}", headers=adm_hdr).status_code == 403

            # Admin B sí puede actualizar a su propio usuario con PATCH
            ok_patch = client.patch(
                f"/api/v1/users/{ana_b_id}",
                headers=adm_b_hdr,
                json={"full_name": "Analyst Minera Sur Sr"},
            )
            assert ok_patch.status_code == 200
            assert ok_patch.json()["data"]["full_name"] == "Analyst Minera Sur Sr"
        finally:
            if uploaded_file_path and uploaded_file_path.exists():
                uploaded_file_path.unlink(missing_ok=True)
            db = SessionLocal()
            try:
                if created_source_id is not None:
                    db.query(DataSourceRegistry).filter(DataSourceRegistry.source_id == created_source_id).delete()
                db.query(PlatformUser).filter(PlatformUser.username.in_([admin_b_user, analyst_b_user])).delete(
                    synchronize_session=False
                )
                db.commit()
            finally:
                db.close()
