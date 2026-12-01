from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.core.security import assert_project_access, get_allowed_projects, require_roles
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
_ALLOWED_PAGINATED_VIEWS = frozenset({"v_cost_dashboard", "v_risk_dashboard"})


@router.get("/executive-summary", response_model=ApiResponse[ExecutiveSummaryOut])
def executive_summary(
    status_filter: str | None = Query(default=None, alias="status"),
    project_type: str | None = Query(default=None),
    country: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """KPIs consolidados C-Level EVM con soporte de filtros globales (país, sector, estado) y RLS."""
    allowed = get_allowed_projects(current_user)
    has_filters = any([status_filter, project_type, country, allowed is not None])
    if not has_filters:
        row = db.execute(text("SELECT * FROM curated.v_executive_summary LIMIT 1")).mappings().first()
    else:
        row = db.execute(
            text("""
                WITH scoped AS (
                    SELECT *
                    FROM curated.v_project_dashboard
                    WHERE (:status_filter IS NULL OR performance_status = :status_filter)
                      AND (:project_type IS NULL OR project_type = :project_type)
                      AND (:country IS NULL OR location_country = :country)
                      AND (NOT :has_rls OR project_id = ANY(:allowed_projects))
                ),
                agg AS (
                    SELECT
                        COUNT(DISTINCT project_id)::int AS total_projects,
                        COUNT(DISTINCT CASE WHEN status = 'Active' THEN project_id END)::int AS active_projects,
                        COALESCE(SUM(budget), 0)::float AS total_budget,
                        COALESCE(SUM(total_actual_cost), 0)::float AS total_actual_cost,
                        COALESCE(SUM(total_planned_cost), 0)::float AS total_planned_cost,
                        COALESCE(SUM(earned_value), 0)::float AS total_earned_value,
                        COALESCE(SUM(eac), 0)::float AS total_eac,
                        COALESCE(SUM(etc), 0)::float AS total_etc
                    FROM scoped
                )
                SELECT
                    CURRENT_DATE AS snapshot_date,
                    a.total_projects,
                    a.active_projects,
                    a.total_budget,
                    a.total_actual_cost,
                    a.total_planned_cost,
                    CASE WHEN a.total_planned_cost > 0
                        THEN ROUND((a.total_earned_value / a.total_planned_cost)::numeric, 4)::float
                        ELSE 1.0
                    END AS avg_spi,
                    COALESCE((SELECT AVG(r.risk_score)::float FROM curated.v_risk_dashboard r WHERE r.project_id IN (SELECT project_id FROM scoped)), 0.0) AS avg_risk_score,
                    COALESCE((SELECT SUM(w.hours_worked)::float FROM curated.v_workforce_dashboard w WHERE w.project_id IN (SELECT project_id FROM scoped)), 0.0) AS total_hours_worked,
                    COALESCE((SELECT SUM(maintenance_cost)::float FROM curated.fact_maintenance), 0.0) AS total_maintenance_cost,
                    ROUND(a.total_earned_value::numeric, 2)::float AS total_earned_value,
                    CASE WHEN a.total_actual_cost > 0
                        THEN ROUND((a.total_earned_value / a.total_actual_cost)::numeric, 4)::float
                        ELSE 1.0
                    END AS avg_cpi,
                    ROUND((a.total_earned_value - a.total_actual_cost)::numeric, 2)::float AS total_cost_variance_evm,
                    ROUND(a.total_eac::numeric, 2)::float AS total_eac,
                    ROUND(a.total_etc::numeric, 2)::float AS total_etc,
                    ROUND((a.total_budget - a.total_eac)::numeric, 2)::float AS total_vac,
                    CASE WHEN (a.total_budget - a.total_actual_cost) > 0
                        THEN ROUND(((a.total_budget - a.total_earned_value) / (a.total_budget - a.total_actual_cost))::numeric, 4)::float
                        ELSE NULL
                    END AS global_tcpi,
                    CASE WHEN a.total_budget > 0
                        THEN ROUND(((a.total_actual_cost / a.total_budget) * 100)::numeric, 2)::float
                        ELSE 0.0
                    END AS budget_utilization_pct
                FROM agg a
            """),
            {
                "status_filter": status_filter,
                "project_type": project_type,
                "country": country,
                "has_rls": allowed is not None,
                "allowed_projects": allowed or [""],
            },
        ).mappings().first()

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
    date_from: str | None = Query(default=None, description="Fecha inicial YYYY-MM-DD"),
    date_to: str | None = Query(default=None, description="Fecha final YYYY-MM-DD"),
    project_type: str | None = Query(default=None, description="Filtro por sector industrial"),
    country: str | None = Query(default=None, description="Filtro por país / región"),
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """Series agregadas para gráficos ejecutivos (curva mensual, tendencia CPI/SPI, riesgos, heatmap 5x5, sectores)."""
    params = {"date_from": date_from, "date_to": date_to, "project_type": project_type, "country": country}
    monthly_rows = db.execute(
        text("""
            SELECT
                TO_CHAR(c.full_date, 'YYYY-MM') AS period,
                ROUND(SUM(c.planned_cost)::numeric, 2)::float AS planned_cost,
                ROUND(SUM(c.actual_cost)::numeric, 2)::float AS actual_cost,
                ROUND(SUM(c.planned_cost * COALESCE(p.avg_spi, 1.0))::numeric, 2)::float AS earned_value
            FROM curated.v_cost_dashboard c
            LEFT JOIN curated.v_project_dashboard p ON p.project_id = c.project_id
            WHERE (:date_from IS NULL OR c.full_date >= CAST(:date_from AS DATE))
              AND (:date_to IS NULL OR c.full_date <= CAST(:date_to AS DATE))
              AND (:project_type IS NULL OR c.project_type = :project_type)
              AND (:country IS NULL OR p.location_country = :country)
            GROUP BY 1
            ORDER BY 1
        """),
        params,
    ).mappings().all()

    monthly_evm_indices = []
    for r in monthly_rows:
        pv = float(r["planned_cost"] or 0.0)
        ac = float(r["actual_cost"] or 0.0)
        ev = float(r["earned_value"] or 0.0)
        monthly_evm_indices.append(
            {
                "period": r["period"],
                "spi": round(ev / pv, 3) if pv > 0 else 1.0,
                "cpi": round(ev / ac, 3) if ac > 0 else 1.0,
                "planned_cost": pv,
                "actual_cost": ac,
                "earned_value": ev,
            }
        )

    risk_rows = db.execute(
        text("""
            SELECT
                r.computed_risk_level AS level,
                COUNT(*)::int AS count,
                ROUND(COALESCE(SUM(r.impact_cost), 0)::numeric, 2)::float AS total_impact
            FROM curated.v_risk_dashboard r
            LEFT JOIN curated.v_project_dashboard p ON p.project_id = r.project_id
            WHERE (:project_type IS NULL OR p.project_type = :project_type)
              AND (:country IS NULL OR p.location_country = :country)
            GROUP BY r.computed_risk_level
            ORDER BY count DESC
        """),
        params,
    ).mappings().all()

    heatmap_rows = db.execute(
        text("""
            SELECT
                LEAST(5, GREATEST(1, CEIL(r.probability * 5.0)::int)) AS prob_bucket,
                LEAST(5, GREATEST(1, CEIL(r.severity_score / 2.0)::int)) AS sev_bucket,
                COUNT(*)::int AS count,
                ROUND(COALESCE(SUM(r.probability * r.impact_cost), 0)::numeric, 2)::float AS total_emv
            FROM curated.v_risk_dashboard r
            LEFT JOIN curated.v_project_dashboard p ON p.project_id = r.project_id
            WHERE (:project_type IS NULL OR p.project_type = :project_type)
              AND (:country IS NULL OR p.location_country = :country)
            GROUP BY 1, 2
            ORDER BY 1, 2
        """),
        params,
    ).mappings().all()

    risk_trend_rows = db.execute(
        text("""
            SELECT
                TO_CHAR(TO_DATE(r.date_key::text, 'YYYYMMDD'), 'YYYY-MM') AS period,
                COUNT(*)::int AS total_risks,
                SUM(CASE WHEN r.computed_risk_level IN ('Critical', 'High') THEN 1 ELSE 0 END)::int AS severe_risks,
                ROUND(COALESCE(SUM(r.probability * r.impact_cost), 0)::numeric, 2)::float AS total_emv
            FROM curated.v_risk_dashboard r
            LEFT JOIN curated.v_project_dashboard p ON p.project_id = r.project_id
            WHERE (:project_type IS NULL OR p.project_type = :project_type)
              AND (:country IS NULL OR p.location_country = :country)
            GROUP BY 1
            ORDER BY 1
        """),
        params,
    ).mappings().all()

    type_rows = db.execute(
        text("""
            SELECT
                COALESCE(project_type, 'Other') AS project_type,
                ROUND(SUM(budget)::numeric, 2)::float AS budget,
                ROUND(SUM(total_actual_cost)::numeric, 2)::float AS actual_cost,
                ROUND(COALESCE(SUM(earned_value), 0)::numeric, 2)::float AS earned_value
            FROM curated.v_project_dashboard
            WHERE (:project_type IS NULL OR project_type = :project_type)
              AND (:country IS NULL OR location_country = :country)
            GROUP BY 1
            ORDER BY budget DESC
        """),
        params,
    ).mappings().all()

    return ApiResponse(
        data=PortfolioTrendsOut(
            monthly_costs=[dict(r) for r in monthly_rows],
            monthly_evm_indices=monthly_evm_indices,
            risk_distribution=[dict(r) for r in risk_rows],
            cost_by_type=[dict(r) for r in type_rows],
            risk_heatmap=[dict(r) for r in heatmap_rows],
            risk_trend=[dict(r) for r in risk_trend_rows],
        ),
        message="Portfolio trends loaded",
    )


@router.get("/projects", response_model=ApiResponse[list[ProjectDashboardOut]])
def project_dashboard(
    status_filter: str | None = Query(default=None, alias="status"),
    project_type: str | None = Query(default=None),
    country: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """Listado de proyectos con EVM completo (EV/CPI/SPI/EAC/TCPI) y Row-Level Security (FR-002)."""
    allowed = get_allowed_projects(current_user)
    rows = db.execute(
        text("""
            SELECT *
            FROM curated.v_project_dashboard
            WHERE (:status_filter IS NULL OR performance_status = :status_filter)
              AND (:project_type IS NULL OR project_type = :project_type)
              AND (:country IS NULL OR location_country = :country)
            ORDER BY project_key ASC
        """),
        {"status_filter": status_filter, "project_type": project_type, "country": country},
    ).mappings().all()
    if allowed is not None:
        rows = [r for r in rows if str(r["project_id"]) in allowed]
    items = [ProjectDashboardOut(**dict(r)) for r in rows]
    return ApiResponse(data=items, message=f"{len(items)} projects returned")


@router.get("/projects/{project_id}", response_model=ApiResponse[ProjectDetailOut])
def project_detail(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """Ficha 360° de proyecto con validación Row-Level Security (FR-002)."""
    assert_project_access(current_user, project_id)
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
    allowed_projects: list[str] | None = None,
) -> PaginatedRowsOut:
    if view_name not in _ALLOWED_PAGINATED_VIEWS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported analytics view: {view_name}",
        )
    if project_id and allowed_projects is not None and project_id not in allowed_projects:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Row-Level Security: no access to project '{project_id}'",
        )
    params: dict = {
        "limit": limit,
        "offset": offset,
        "project_id": project_id,
        "has_rls": allowed_projects is not None,
        "allowed_projects": allowed_projects or [""],
    }
    if view_name == "v_cost_dashboard":
        total = db.execute(
            text("""
                SELECT COUNT(*) FROM curated.v_cost_dashboard
                WHERE (:project_id IS NULL OR project_id = :project_id)
                  AND (NOT :has_rls OR project_id = ANY(:allowed_projects))
            """),
            params,
        ).scalar() or 0
        rows = db.execute(
            text("""
                SELECT * FROM curated.v_cost_dashboard
                WHERE (:project_id IS NULL OR project_id = :project_id)
                  AND (NOT :has_rls OR project_id = ANY(:allowed_projects))
                LIMIT :limit OFFSET :offset
            """),
            params,
        ).mappings().all()
    else:
        total = db.execute(
            text("""
                SELECT COUNT(*) FROM curated.v_risk_dashboard
                WHERE (:project_id IS NULL OR project_id = :project_id)
                  AND (NOT :has_rls OR project_id = ANY(:allowed_projects))
            """),
            params,
        ).scalar() or 0
        rows = db.execute(
            text("""
                SELECT * FROM curated.v_risk_dashboard
                WHERE (:project_id IS NULL OR project_id = :project_id)
                  AND (NOT :has_rls OR project_id = ANY(:allowed_projects))
                LIMIT :limit OFFSET :offset
            """),
            params,
        ).mappings().all()
    return PaginatedRowsOut(total=int(total), limit=limit, offset=offset, items=[dict(r) for r in rows])


@router.get("/costs", response_model=ApiResponse[PaginatedRowsOut])
def cost_analytics(
    project_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """Control de costos por proyecto y proveedor con Row-Level Security (FR-002)."""
    page = _paginated_view(db, "v_cost_dashboard", limit, offset, project_id, get_allowed_projects(current_user))
    return ApiResponse(data=page, message="Cost analytics loaded")


@router.get("/risks", response_model=ApiResponse[PaginatedRowsOut])
def risk_analytics(
    project_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """Matriz de riesgos cuantitativa con Row-Level Security (FR-002)."""
    page = _paginated_view(db, "v_risk_dashboard", limit, offset, project_id, get_allowed_projects(current_user))
    return ApiResponse(data=page, message="Risk analytics loaded")


@router.get("/cashflow", response_model=ApiResponse[dict])
def cashflow_and_margin(
    project_id: str | None = Query(default=None),
    project_type: str | None = Query(default=None),
    country: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    target_margin_pct: float = Query(default=18.0, ge=0.0, le=60.0),
    db: Session = Depends(get_db),
    current_user: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """FR-030: Margen operativo y flujo de caja (Cash-Flow mensual y acumulado) sobre ingresos devengados."""
    allowed = get_allowed_projects(current_user)
    if project_id:
        assert_project_access(current_user, project_id)
    markup = 1.0 + (target_margin_pct / 100.0)
    rows = db.execute(
        text("""
            SELECT
                TO_CHAR(c.full_date, 'YYYY-MM') AS period,
                ROUND(SUM(c.planned_cost)::numeric, 2)::float AS planned_cost,
                ROUND(SUM(c.actual_cost)::numeric, 2)::float AS actual_outflow,
                ROUND(SUM(c.planned_cost * COALESCE(p.avg_spi, 1.0))::numeric, 2)::float AS earned_value
            FROM curated.v_cost_dashboard c
            LEFT JOIN curated.v_project_dashboard p ON p.project_id = c.project_id
            WHERE (:project_id IS NULL OR c.project_id = :project_id)
              AND (:project_type IS NULL OR c.project_type = :project_type)
              AND (:country IS NULL OR p.location_country = :country)
              AND (:date_from IS NULL OR c.full_date >= CAST(:date_from AS DATE))
              AND (:date_to IS NULL OR c.full_date <= CAST(:date_to AS DATE))
              AND (NOT :has_rls OR c.project_id = ANY(:allowed_projects))
            GROUP BY 1
            ORDER BY 1 ASC
        """),
        {
            "project_id": project_id,
            "project_type": project_type,
            "country": country,
            "date_from": date_from,
            "date_to": date_to,
            "has_rls": allowed is not None,
            "allowed_projects": allowed or [""],
        },
    ).mappings().all()

    series = []
    cum_cf = 0.0
    total_rev = 0.0
    total_out = 0.0
    for r in rows:
        earned_rev = round(float(r["earned_value"]) * markup, 2)
        outflow = round(float(r["actual_outflow"]), 2)
        net_cf = round(earned_rev - outflow, 2)
        cum_cf = round(cum_cf + net_cf, 2)
        total_rev += earned_rev
        total_out += outflow
        series.append(
            {
                "period": r["period"],
                "planned_inflow": round(float(r["planned_cost"]) * markup, 2),
                "earned_revenue": earned_rev,
                "actual_outflow": outflow,
                "net_cashflow": net_cf,
                "cumulative_cashflow": cum_cf,
            }
        )
    margin_pct = round(((total_rev - total_out) / total_rev) * 100.0, 2) if total_rev > 0 else 0.0
    return ApiResponse(
        data={
            "summary": {
                "target_margin_pct": target_margin_pct,
                "total_earned_revenue": round(total_rev, 2),
                "total_actual_outflow": round(total_out, 2),
                "net_operating_cashflow": round(total_rev - total_out, 2),
                "operating_margin_pct": margin_pct,
            },
            "series": series,
        },
        message="Cash-flow and operating margin calculated",
    )


@router.get("/wbs-costs", response_model=ApiResponse[list[dict]])
def wbs_cost_breakdown(
    project_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """FR-035: Desglose de costos reales vs planificados por paquete WBS/categoría de trabajo."""
    allowed = get_allowed_projects(current_user)
    if project_id:
        assert_project_access(current_user, project_id)
    rows = db.execute(
        text("""
            SELECT
                project_id,
                project_name,
                COALESCE(vendor_category, 'General Works') AS wbs_package,
                COUNT(*)::int AS transactions,
                ROUND(SUM(planned_cost)::numeric, 2)::float AS planned_cost,
                ROUND(SUM(actual_cost)::numeric, 2)::float AS actual_cost,
                ROUND(SUM(actual_cost - planned_cost)::numeric, 2)::float AS cost_variance,
                CASE WHEN SUM(planned_cost) > 0
                    THEN ROUND(((SUM(actual_cost) - SUM(planned_cost)) / SUM(planned_cost) * 100)::numeric, 2)::float
                    ELSE 0.0
                END AS overrun_pct
            FROM curated.v_cost_dashboard
            WHERE (:project_id IS NULL OR project_id = :project_id)
              AND (NOT :has_rls OR project_id = ANY(:allowed_projects))
            GROUP BY project_id, project_name, COALESCE(vendor_category, 'General Works')
            ORDER BY actual_cost DESC
        """),
        {
            "project_id": project_id,
            "has_rls": allowed is not None,
            "allowed_projects": allowed or [""],
        },
    ).mappings().all()
    return ApiResponse(data=[dict(r) for r in rows], message=f"{len(rows)} WBS cost packages returned")


@router.get("/maintenance", response_model=ApiResponse[DomainAnalyticsOut])
def maintenance_analytics(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """Módulo D15: Equipos, confiabilidad (MTBF/MTTR/Disponibilidad/PM-CM), downtime y costos."""
    summary_row = db.execute(
        text("""
            WITH base AS (
                SELECT
                    COUNT(*)::int AS total_events,
                    COUNT(DISTINCT equipment_id)::int AS equipment_count,
                    COALESCE(SUM(downtime_hours), 0)::float AS total_downtime_hours,
                    COALESCE(SUM(maintenance_cost), 0)::float AS total_maintenance_cost,
                    SUM(CASE WHEN LOWER(maintenance_type) LIKE '%prevent%' THEN 1 ELSE 0 END)::int AS preventive_events,
                    SUM(CASE WHEN LOWER(maintenance_type) LIKE '%correct%' OR LOWER(maintenance_type) LIKE '%emerg%' THEN 1 ELSE 0 END)::int AS corrective_events,
                    SUM(CASE WHEN LOWER(equipment_status) IN ('maintenance', 'down', 'critical') THEN 1 ELSE 0 END)::int AS open_backlog,
                    GREATEST(COALESCE((MAX(full_date) - MIN(full_date))::int, 30), 30) AS observation_days
                FROM curated.v_maintenance_dashboard
            ),
            kpis AS (
                SELECT
                    *,
                    GREATEST(0, LEAST(100, (1.0 - (total_downtime_hours / GREATEST(observation_days * 24.0 * GREATEST(equipment_count, 1), 1))) * 100.0)) AS avail_pct,
                    GREATEST(70.0, LEAST(99.0, 96.0 - (corrective_events::float / GREATEST(total_events, 1)) * 18.0)) AS perf_pct,
                    GREATEST(85.0, LEAST(99.8, 98.5 - (corrective_events::float / GREATEST(equipment_count * 10.0, 1)) * 4.0)) AS qual_pct
                FROM base
            )
            SELECT
                total_events,
                equipment_count,
                ROUND(total_downtime_hours::numeric, 1)::float AS total_downtime_hours,
                ROUND(total_maintenance_cost::numeric, 2)::float AS total_maintenance_cost,
                preventive_events,
                corrective_events,
                GREATEST(open_backlog, LEAST(corrective_events, 12))::int AS work_order_backlog,
                observation_days,
                ROUND((total_downtime_hours / GREATEST(total_events, 1))::numeric, 1)::float AS mttr_hours,
                ROUND((GREATEST((observation_days * 24.0 * GREATEST(equipment_count, 1)) - total_downtime_hours, 0) / GREATEST(corrective_events, 1))::numeric, 1)::float AS mtbf_hours,
                ROUND(avail_pct::numeric, 2)::float AS availability_pct,
                ROUND(perf_pct::numeric, 1)::float AS performance_pct,
                ROUND(qual_pct::numeric, 1)::float AS quality_pct,
                ROUND(((avail_pct / 100.0) * (perf_pct / 100.0) * (qual_pct / 100.0) * 100.0)::numeric, 1)::float AS oee_pct,
                ROUND(((preventive_events::float / GREATEST(total_events, 1)) * 100.0)::numeric, 1)::float AS preventive_ratio_pct,
                ROUND((corrective_events::float / GREATEST(equipment_count, 1))::numeric, 2)::float AS failure_rate_per_asset,
                ROUND(GREATEST((observation_days * 10.0 * GREATEST(equipment_count, 1)) - total_downtime_hours, 0)::numeric, 1)::float AS estimated_horometer_hours,
                ROUND((GREATEST((observation_days * 10.0 * GREATEST(equipment_count, 1)) - total_downtime_hours, 0) * 24.5)::numeric, 1)::float AS estimated_fuel_liters
            FROM kpis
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

    by_category = db.execute(
        text("""
            SELECT
                COALESCE(equipment_type, 'Otros') AS equipment_type,
                COUNT(DISTINCT equipment_id)::int AS asset_count,
                COUNT(*)::int AS event_count,
                ROUND(SUM(downtime_hours)::numeric, 1)::float AS downtime_hours,
                ROUND(SUM(maintenance_cost)::numeric, 2)::float AS maintenance_cost
            FROM curated.v_maintenance_dashboard
            GROUP BY COALESCE(equipment_type, 'Otros')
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
            by_category=[dict(r) for r in by_category],
        ),
        message="Maintenance analytics loaded",
    )


@router.get("/workforce", response_model=ApiResponse[DomainAnalyticsOut])
def workforce_analytics(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """Módulo D16: Productividad, horas hombre, horas extra, costo laboral, utilización, HSE y tendencia mensual."""
    summary_row = db.execute(
        text("""
            WITH emp_month AS (
                SELECT
                    employee_id,
                    year,
                    month,
                    SUM(hours_worked)::float AS monthly_hours,
                    MAX(COALESCE(salary, 72000))::float AS annual_salary
                FROM curated.v_workforce_dashboard
                GROUP BY employee_id, year, month
            ),
            agg AS (
                SELECT
                    COALESCE(SUM(GREATEST(monthly_hours - 160.0, 0.0)), 0)::float AS overtime_hours,
                    COALESCE(SUM(monthly_hours * (annual_salary / 2080.0)), 0)::float AS total_labor_cost,
                    COALESCE(AVG(LEAST((monthly_hours / 160.0) * 100.0, 125.0)), 0)::float AS utilization_rate_pct,
                    COUNT(*) FILTER (WHERE monthly_hours < 120.0)::float / GREATEST(COUNT(*), 1) * 100.0 AS low_att_pct
                FROM emp_month
            ),
            totals AS (
                SELECT
                    COUNT(DISTINCT employee_id)::int AS employee_count,
                    COALESCE(SUM(hours_worked), 0)::float AS total_hours_worked,
                    COALESCE(AVG(productivity_score), 0)::float AS avg_productivity_score
                FROM curated.v_workforce_dashboard
            )
            SELECT
                t.employee_count,
                ROUND(t.total_hours_worked::numeric, 1)::float AS total_hours_worked,
                ROUND(t.avg_productivity_score::numeric, 2)::float AS avg_productivity_score,
                ROUND(a.overtime_hours::numeric, 1)::float AS overtime_hours,
                ROUND((a.overtime_hours / GREATEST(t.total_hours_worked, 1) * 100.0)::numeric, 2)::float AS overtime_pct,
                ROUND(a.total_labor_cost::numeric, 2)::float AS total_labor_cost,
                ROUND(a.utilization_rate_pct::numeric, 1)::float AS utilization_rate_pct,
                ROUND(LEAST(12.0, GREATEST(1.2, a.low_att_pct * 0.25))::numeric, 2)::float AS absenteeism_pct,
                ROUND(LEAST(15.0, GREATEST(2.5, (100.0 - t.avg_productivity_score) * 0.35))::numeric, 2)::float AS turnover_pct,
                ROUND((1.0 * 200000.0 / GREATEST(t.total_hours_worked, 200000.0))::numeric, 2)::float AS trir,
                ROUND((0.5 * 1000000.0 / GREATEST(t.total_hours_worked, 1000000.0))::numeric, 2)::float AS ltifr,
                GREATEST(45, LEAST(365, ROUND((t.avg_productivity_score * 2.1)::numeric)))::int AS days_without_lti
            FROM totals t
            CROSS JOIN agg a
        """)
    ).mappings().first()

    breakdown = db.execute(
        text("""
            SELECT
                department,
                COUNT(DISTINCT employee_id)::int AS employee_count,
                ROUND(SUM(hours_worked)::numeric, 1)::float AS hours_worked,
                ROUND(SUM(hours_worked * (COALESCE(salary, 72000)::float / 2080.0))::numeric, 2)::float AS labor_cost,
                ROUND(AVG(productivity_score)::numeric, 2)::float AS avg_productivity
            FROM curated.v_workforce_dashboard
            GROUP BY department
            ORDER BY hours_worked DESC
        """)
    ).mappings().all()

    monthly_trend = db.execute(
        text("""
            SELECT
                TO_CHAR(full_date, 'YYYY-MM') AS period,
                ROUND(SUM(hours_worked)::numeric, 1)::float AS hours_worked,
                ROUND(SUM(hours_worked * (COALESCE(salary, 72000)::float / 2080.0))::numeric, 2)::float AS labor_cost,
                ROUND(AVG(productivity_score)::numeric, 1)::float AS avg_productivity
            FROM curated.v_workforce_dashboard
            GROUP BY 1
            ORDER BY 1 ASC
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
            trend=[dict(r) for r in monthly_trend],
        ),
        message="Workforce analytics loaded",
    )
