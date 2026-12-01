import csv
from io import StringIO

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from analytics.reporting import (
    export_executive_excel,
    export_executive_pdf,
    fetch_executive_report_payload,
)
from backend.core.database import get_db
from backend.core.security import assert_project_access, get_allowed_projects, require_roles
from backend.models.platform_models import PlatformUser

router = APIRouter(prefix="/reports", tags=["Reporting Engine (R3 / D17)"])

_REPORT_ROLES = ("Admin", "Executive", "Director", "Analyst")


def _rows_to_csv_response(rows: list[dict], columns: list[str], filename: str) -> Response:
    buf = StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return Response(
        content=buf.getvalue().encode("utf-8-sig"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/executive/excel")
def download_executive_excel(
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_REPORT_ROLES)),
):
    """D17 / FR-070: Descarga reporte ejecutivo completo en Excel (.xlsx)."""
    payload = fetch_executive_report_payload(db)
    content = export_executive_excel(payload["summary"], payload["projects"], payload["risks"])
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="prometheus_executive_report.xlsx"'},
    )


@router.get("/executive/pdf")
def download_executive_pdf(
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_REPORT_ROLES)),
):
    """D17 / FR-070: Descarga reporte ejecutivo completo en PDF."""
    payload = fetch_executive_report_payload(db)
    content = export_executive_pdf(payload["summary"], payload["projects"], payload["risks"])
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="prometheus_executive_report.pdf"'},
    )


@router.get("/executive/csv")
def download_executive_csv(
    status_filter: str | None = Query(default=None, alias="status"),
    project_type: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: PlatformUser = Depends(require_roles(*_REPORT_ROLES)),
):
    """D17 / FR-070: Descarga portafolio EVM en CSV con filtros opcionales y RLS (FR-002)."""
    payload = fetch_executive_report_payload(db)
    projects = payload.get("projects", [])
    allowed = get_allowed_projects(current_user)
    if allowed is not None:
        projects = [p for p in projects if str(p.get("project_id")) in allowed]
    if status_filter:
        projects = [p for p in projects if p.get("performance_status") == status_filter]
    if project_type:
        projects = [p for p in projects if p.get("project_type") == project_type]

    columns = [
        "project_id",
        "project_name",
        "project_type",
        "status",
        "budget",
        "total_planned_cost",
        "total_actual_cost",
        "earned_value",
        "cost_variance_evm",
        "cpi",
        "avg_spi",
        "eac",
        "etc",
        "vac",
        "tcpi",
        "latest_actual_progress",
        "performance_status",
    ]
    return _rows_to_csv_response(projects, columns, "prometheus_portfolio_evm.csv")


@router.get("/costs/csv")
def download_costs_csv(
    project_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: PlatformUser = Depends(require_roles(*_REPORT_ROLES)),
):
    """FR-070: Exportación CSV del módulo de Costos con filtro por proyecto y RLS."""
    allowed = get_allowed_projects(current_user)
    if project_id:
        assert_project_access(current_user, project_id)
    rows = db.execute(
        text("""
            SELECT full_date::text AS full_date, project_id, project_name, vendor_name, vendor_category,
                   planned_cost::float, actual_cost::float, cost_variance::float
            FROM curated.v_cost_dashboard
            WHERE (:project_id IS NULL OR project_id = :project_id)
              AND (NOT :has_rls OR project_id = ANY(:allowed_projects))
            ORDER BY full_date DESC
        """),
        {"project_id": project_id, "has_rls": allowed is not None, "allowed_projects": allowed or [""]},
    ).mappings().all()
    cols = ["full_date", "project_id", "project_name", "vendor_name", "vendor_category", "planned_cost", "actual_cost", "cost_variance"]
    return _rows_to_csv_response([dict(r) for r in rows], cols, "prometheus_costs_export.csv")


@router.get("/risks/csv")
def download_risks_csv(
    project_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: PlatformUser = Depends(require_roles(*_REPORT_ROLES)),
):
    """FR-070: Exportación CSV de la Matriz de Riesgos con filtro por proyecto y RLS."""
    allowed = get_allowed_projects(current_user)
    if project_id:
        assert_project_access(current_user, project_id)
    rows = db.execute(
        text("""
            SELECT risk_id, project_id, project_name, risk_name, risk_category,
                   probability::float, severity_score::float, impact_cost::float,
                   impact_days::int, risk_score::float, computed_risk_level
            FROM curated.v_risk_dashboard
            WHERE (:project_id IS NULL OR project_id = :project_id)
              AND (NOT :has_rls OR project_id = ANY(:allowed_projects))
            ORDER BY risk_score DESC
        """),
        {"project_id": project_id, "has_rls": allowed is not None, "allowed_projects": allowed or [""]},
    ).mappings().all()
    cols = ["risk_id", "project_id", "project_name", "risk_name", "risk_category", "probability", "severity_score", "impact_cost", "impact_days", "risk_score", "computed_risk_level"]
    return _rows_to_csv_response([dict(r) for r in rows], cols, "prometheus_risks_export.csv")

