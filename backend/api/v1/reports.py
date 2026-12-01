import csv
from io import StringIO

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from analytics.reporting import (
    export_executive_excel,
    export_executive_pdf,
    fetch_executive_report_payload,
)
from backend.core.database import get_db
from backend.core.security import require_roles
from backend.models.platform_models import PlatformUser

router = APIRouter(prefix="/reports", tags=["Reporting Engine (R3 / D17)"])

_REPORT_ROLES = ("Admin", "Executive", "Director", "Analyst")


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
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_REPORT_ROLES)),
):
    """D17 / FR-070: Descarga portafolio de proyectos con métricas EVM en formato CSV."""
    payload = fetch_executive_report_payload(db)
    projects = payload.get("projects", [])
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
    buf = StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for row in projects:
        writer.writerow(row)
    return Response(
        content=buf.getvalue().encode("utf-8-sig"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="prometheus_portfolio_evm.csv"'},
    )

