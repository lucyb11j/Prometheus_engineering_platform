from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.core.security import require_roles
from backend.models.platform_models import PlatformUser
from backend.schemas.analytics import (
    DomainAnalyticsOut,
    ExecutiveSummaryOut,
    PaginatedRowsOut,
    PortfolioTrendsOut,
    ProjectDashboardOut,
    ProjectDetailOut,
)
from backend.schemas.common import ApiResponse

router = APIRouter(prefix="/analytics", tags=["Analytics & Data Warehouse (R2/R3)"])

_ALL_READ_ROLES = ("Admin", "Executive", "Director", "Analyst", "Engineer")


@router.get("/executive-summary", response_model=ApiResponse[ExecutiveSummaryOut])
def executive_summary(
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """KPIs consolidados C-Level desde curated.v_executive_summary."""
    row = db.execute(text("SELECT * FROM curated.v_executive_summary LIMIT 1")).mappings().first()
    if row is None:
        summary = ExecutiveSummaryOut(
            total_projects=0,
            active_projects=0,
            total_budget=0.0,
            total_actual_cost=0.0,
            total_planned_cost=0.0,
            avg_spi=1.0,
            avg_risk_score=0.0,
            total_hours_worked=0.0,
            total_maintenance_cost=0.0,
        )
    else:
        summary = ExecutiveSummaryOut(**dict(row))
    return ApiResponse(data=summary, message="Executive summary loaded")


@router.get("/portfolio-trends", response_model=ApiResponse[PortfolioTrendsOut])
def portfolio_trends(
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """Series agregadas para gráficos ejecutivos (curva mensual, riesgos, tipos)."""
    monthly_rows = db.execute(
        text("""
            SELECT
                TO_CHAR(full_date, 'YYYY-MM') AS period,
                ROUND(SUM(planned_cost)::numeric, 2)::float AS planned_cost,
                ROUND(SUM(actual_cost)::numeric, 2)::float AS actual_cost
            FROM curated.v_cost_dashboard
            GROUP BY 1
            ORDER BY 1
        """)
    ).mappings().all()

    risk_rows = db.execute(
        text("""
            SELECT
                computed_risk_level AS level,
                COUNT(*)::int AS count,
                ROUND(COALESCE(SUM(impact_cost), 0)::numeric, 2)::float AS total_impact
            FROM curated.v_risk_dashboard
            GROUP BY computed_risk_level
            ORDER BY count DESC
        """)
    ).mappings().all()

    type_rows = db.execute(
        text("""
            SELECT
                COALESCE(project_type, 'Other') AS project_type,
                ROUND(SUM(budget)::numeric, 2)::float AS budget,
                ROUND(SUM(total_actual_cost)::numeric, 2)::float AS actual_cost
            FROM curated.v_project_dashboard
            GROUP BY 1
            ORDER BY budget DESC
        """)
    ).mappings().all()

    return ApiResponse(
        data=PortfolioTrendsOut(
            monthly_costs=[dict(r) for r in monthly_rows],
            risk_distribution=[dict(r) for r in risk_rows],
            cost_by_type=[dict(r) for r in type_rows],
        ),
        message="Portfolio trends loaded",
    )


@router.get("/projects", response_model=ApiResponse[list[ProjectDashboardOut]])
def project_dashboard(
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """Listado de proyectos con CPI/SPI y estado desde curated.v_project_dashboard."""
    sql = "SELECT * FROM curated.v_project_dashboard"
    params: dict = {}
    if status_filter:
        sql += " WHERE performance_status = :status_filter"
        params["status_filter"] = status_filter
    sql += " ORDER BY project_key ASC"
    rows = db.execute(text(sql), params).mappings().all()
    items = [ProjectDashboardOut(**dict(r)) for r in rows]
    return ApiResponse(data=items, message=f"{len(items)} projects returned")


@router.get("/projects/{project_id}", response_model=ApiResponse[ProjectDetailOut])
def project_detail(
    project_id: str,
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """Ficha 360° de proyecto: Curva S, costos mensuales, proveedores, riesgos y personal."""
    proj_row = db.execute(
        text("""
            SELECT
                project_key, project_id, project_name, project_type, status,
                budget::float, location_city, location_country,
                total_planned_cost::float, total_actual_cost::float, total_cost_variance::float,
                avg_spi::float, COALESCE(cpi, 1.0)::float AS cpi, performance_status,
                COALESCE(latest_actual_progress, 0)::float AS latest_actual_progress,
                COALESCE(latest_planned_progress, 0)::float AS latest_planned_progress,
                risk_count::int, employee_count::int, total_hours_worked::float
            FROM curated.mart_project_performance
            WHERE project_id = :project_id
            LIMIT 1
        """),
        {"project_id": project_id},
    ).mappings().first()

    if proj_row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project '{project_id}' not found",
        )

    project_key = proj_row["project_key"]

    schedule_curve = db.execute(
        text("""
            SELECT
                dd.full_date::text AS period,
                fs.planned_progress::float AS planned_progress,
                fs.actual_progress::float AS actual_progress,
                fs.spi::float AS spi
            FROM curated.fact_schedule fs
            JOIN curated.dim_date dd ON dd.date_key = fs.date_key
            WHERE fs.project_key = :project_key
            ORDER BY dd.full_date ASC
        """),
        {"project_key": project_key},
    ).mappings().all()

    monthly_costs = db.execute(
        text("""
            SELECT
                TO_CHAR(full_date, 'YYYY-MM') AS period,
                ROUND(SUM(planned_cost)::numeric, 2)::float AS planned_cost,
                ROUND(SUM(actual_cost)::numeric, 2)::float AS actual_cost,
                ROUND(SUM(cost_variance)::numeric, 2)::float AS cost_variance
            FROM curated.v_cost_dashboard
            WHERE project_id = :project_id
            GROUP BY 1
            ORDER BY 1
        """),
        {"project_id": project_id},
    ).mappings().all()

    vendor_breakdown = db.execute(
        text("""
            SELECT
                COALESCE(vendor_name, 'Internal') AS vendor_name,
                COALESCE(vendor_category, 'General') AS vendor_category,
                ROUND(SUM(actual_cost)::numeric, 2)::float AS actual_cost
            FROM curated.v_cost_dashboard
            WHERE project_id = :project_id
            GROUP BY 1, 2
            ORDER BY actual_cost DESC
        """),
        {"project_id": project_id},
    ).mappings().all()

    risks = db.execute(
        text("""
            SELECT
                risk_id, risk_name, risk_category,
                probability::float, severity_score::float,
                impact_cost::float, impact_days::int,
                risk_score::float, computed_risk_level
            FROM curated.v_risk_dashboard
            WHERE project_id = :project_id
            ORDER BY risk_score DESC
        """),
        {"project_id": project_id},
    ).mappings().all()

    workforce = db.execute(
        text("""
            SELECT
                employee_id, full_name, department, role,
                ROUND(SUM(hours_worked)::numeric, 1)::float AS hours_worked,
                ROUND(AVG(productivity_score)::numeric, 2)::float AS avg_productivity
            FROM curated.v_workforce_dashboard
            WHERE project_id = :project_id
            GROUP BY employee_id, full_name, department, role
            ORDER BY hours_worked DESC
        """),
        {"project_id": project_id},
    ).mappings().all()

    return ApiResponse(
        data=ProjectDetailOut(
            project=dict(proj_row),
            schedule_curve=[dict(r) for r in schedule_curve],
            monthly_costs=[dict(r) for r in monthly_costs],
            vendor_breakdown=[dict(r) for r in vendor_breakdown],
            risks=[dict(r) for r in risks],
            workforce=[dict(r) for r in workforce],
        ),
        message=f"Project {project_id} detail loaded",
    )


def _paginated_view(
    db: Session,
    view_name: str,
    limit: int,
    offset: int,
    project_id: str | None = None,
) -> PaginatedRowsOut:
    where_clause = ""
    params: dict = {"limit": limit, "offset": offset}
    if project_id:
        where_clause = " WHERE project_id = :project_id"
        params["project_id"] = project_id

    total = db.execute(text(f"SELECT COUNT(*) FROM curated.{view_name}{where_clause}"), params).scalar() or 0
    rows = db.execute(
        text(f"SELECT * FROM curated.{view_name}{where_clause} LIMIT :limit OFFSET :offset"),
        params,
    ).mappings().all()
    return PaginatedRowsOut(total=int(total), limit=limit, offset=offset, items=[dict(r) for r in rows])


@router.get("/costs", response_model=ApiResponse[PaginatedRowsOut])
def cost_analytics(
    project_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """Control de costos por proyecto y proveedor (curated.v_cost_dashboard)."""
    page = _paginated_view(db, "v_cost_dashboard", limit, offset, project_id)
    return ApiResponse(data=page, message="Cost analytics loaded")


@router.get("/risks", response_model=ApiResponse[PaginatedRowsOut])
def risk_analytics(
    project_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """Matriz de riesgos cuantitativa (curated.v_risk_dashboard)."""
    page = _paginated_view(db, "v_risk_dashboard", limit, offset, project_id)
    return ApiResponse(data=page, message="Risk analytics loaded")


@router.get("/maintenance", response_model=ApiResponse[DomainAnalyticsOut])
def maintenance_analytics(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """Módulo D15: Equipos, confiabilidad, downtime y costos de mantenimiento."""
    summary_row = db.execute(
        text("""
            SELECT
                COUNT(*)::int AS total_events,
                COUNT(DISTINCT equipment_id)::int AS equipment_count,
                ROUND(COALESCE(SUM(downtime_hours), 0)::numeric, 1)::float AS total_downtime_hours,
                ROUND(COALESCE(SUM(maintenance_cost), 0)::numeric, 2)::float AS total_maintenance_cost
            FROM curated.v_maintenance_dashboard
        """)
    ).mappings().first()

    breakdown = db.execute(
        text("""
            SELECT
                maintenance_type,
                COUNT(*)::int AS event_count,
                ROUND(SUM(downtime_hours)::numeric, 1)::float AS downtime_hours,
                ROUND(SUM(maintenance_cost)::numeric, 2)::float AS maintenance_cost
            FROM curated.v_maintenance_dashboard
            GROUP BY maintenance_type
            ORDER BY maintenance_cost DESC
        """)
    ).mappings().all()

    items = db.execute(
        text("""
            SELECT
                maintenance_key, full_date::text, equipment_id, equipment_name,
                equipment_type, equipment_status, maintenance_type,
                downtime_hours::float, maintenance_cost::float
            FROM curated.v_maintenance_dashboard
            ORDER BY full_date DESC
            LIMIT :limit
        """),
        {"limit": limit},
    ).mappings().all()

    return ApiResponse(
        data=DomainAnalyticsOut(
            summary=dict(summary_row) if summary_row else {},
            breakdown=[dict(r) for r in breakdown],
            items=[dict(r) for r in items],
        ),
        message="Maintenance analytics loaded",
    )


@router.get("/workforce", response_model=ApiResponse[DomainAnalyticsOut])
def workforce_analytics(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """Módulo D16: Productividad, horas hombre y distribución por departamento."""
    summary_row = db.execute(
        text("""
            SELECT
                COUNT(DISTINCT employee_id)::int AS employee_count,
                ROUND(COALESCE(SUM(hours_worked), 0)::numeric, 1)::float AS total_hours_worked,
                ROUND(COALESCE(AVG(productivity_score), 0)::numeric, 2)::float AS avg_productivity_score
            FROM curated.v_workforce_dashboard
        """)
    ).mappings().first()

    breakdown = db.execute(
        text("""
            SELECT
                department,
                COUNT(DISTINCT employee_id)::int AS employee_count,
                ROUND(SUM(hours_worked)::numeric, 1)::float AS hours_worked,
                ROUND(AVG(productivity_score)::numeric, 2)::float AS avg_productivity
            FROM curated.v_workforce_dashboard
            GROUP BY department
            ORDER BY hours_worked DESC
        """)
    ).mappings().all()

    items = db.execute(
        text("""
            SELECT
                employee_id, full_name, department, role,
                project_id, project_name,
                ROUND(SUM(hours_worked)::numeric, 1)::float AS hours_worked,
                ROUND(AVG(productivity_score)::numeric, 2)::float AS productivity_score
            FROM curated.v_workforce_dashboard
            GROUP BY employee_id, full_name, department, role, project_id, project_name
            ORDER BY hours_worked DESC
            LIMIT :limit
        """),
        {"limit": limit},
    ).mappings().all()

    return ApiResponse(
        data=DomainAnalyticsOut(
            summary=dict(summary_row) if summary_row else {},
            breakdown=[dict(r) for r in breakdown],
            items=[dict(r) for r in items],
        ),
        message="Workforce analytics loaded",
    )
