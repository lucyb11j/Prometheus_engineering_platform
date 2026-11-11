from io import BytesIO

from fastapi.testclient import TestClient
import openpyxl

from analytics.reporting import export_executive_excel, export_executive_pdf
from backend.core.database import init_platform_schema
from backend.main import app


def test_export_executive_excel_and_pdf_structure():
    summary = {
        "total_projects": 2,
        "active_projects": 2,
        "total_budget": 1000000,
        "total_actual_cost": 450000,
        "avg_spi": 0.98,
        "total_hours_worked": 12000,
    }
    projects = [
        {
            "project_id": "PRJ-01",
            "project_name": "Hydroelectric Dam Expansion",
            "project_type": "Energy",
            "status": "Active",
            "budget": 600000,
            "total_planned_cost": 300000,
            "total_actual_cost": 280000,
            "total_cost_variance": -20000,
            "avg_spi": 1.02,
            "latest_actual_progress": 55.0,
            "performance_status": "On Track",
        }
    ]
    risks = [
        {
            "risk_id": "RSK-01",
            "project_name": "Hydroelectric Dam Expansion",
            "risk_name": "Turbine Delivery Delay",
            "risk_category": "Supply Chain",
            "probability": 0.4,
            "severity_score": 8,
            "impact_cost": 75000,
            "impact_days": 21,
            "risk_score": 3.2,
            "computed_risk_level": "Medium",
        }
    ]

    xlsx_bytes = export_executive_excel(summary, projects, risks)
    wb = openpyxl.load_workbook(BytesIO(xlsx_bytes))
    assert wb.sheetnames == ["Executive Summary", "Project Portfolio", "Top Risks"]
    assert wb["Project Portfolio"]["A2"].value == "PRJ-01"
    wb.close()

    pdf_bytes = export_executive_pdf(summary, projects, risks)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 1000


def test_live_report_download_endpoints():
    init_platform_schema()
    with TestClient(app) as client:
        login = client.post("/api/v1/auth/login", json={"username": "admin", "password": "Admin123!"})
        assert login.status_code == 200
        token = login.json()["data"]["access_token"]
        hdr = {"Authorization": f"Bearer {token}"}

        excel_resp = client.get("/api/v1/reports/executive/excel", headers=hdr)
        assert excel_resp.status_code == 200
        assert "spreadsheetml.sheet" in excel_resp.headers["content-type"]
        wb = openpyxl.load_workbook(BytesIO(excel_resp.content))
        assert "Project Portfolio" in wb.sheetnames
        wb.close()

        pdf_resp = client.get("/api/v1/reports/executive/pdf", headers=hdr)
        assert pdf_resp.status_code == 200
        assert pdf_resp.headers["content-type"] == "application/pdf"
        assert pdf_resp.content.startswith(b"%PDF")

