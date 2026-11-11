from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.core.security import require_roles
from backend.models.platform_models import PlatformUser
from backend.schemas.advanced import (
    CopilotQueryRequest,
    MonteCarloRequest,
    ResourceOptimizeRequest,
    ScenarioRequest,
)
from backend.schemas.common import ApiResponse
from ml.copilot import answer_copilot_question
from ml.features import load_project_features, load_risk_features
from ml.optimization import (
    optimize_resource_allocation,
    run_monte_carlo_cost_simulation,
    run_scenario_and_sensitivity_analysis,
)

router = APIRouter(prefix="/advanced", tags=["Advanced Analytics, Optimization & Copilot (Release 6)"])

_ALL_READ_ROLES = ("Admin", "Executive", "Director", "Analyst", "Engineer")


@router.post("/monte-carlo", response_model=ApiResponse[dict])
def monte_carlo_simulation(
    payload: MonteCarloRequest,
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """D31: Simulación Monte Carlo de costos y contingencia."""
    projects_df = load_project_features(db)
    risk_df = load_risk_features(db)
    try:
        result = run_monte_carlo_cost_simulation(
            projects_df,
            risk_df,
            project_id=payload.project_id,
            iterations=payload.iterations,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return ApiResponse(data=result, message="Monte Carlo simulation completed")


@router.post("/scenarios", response_model=ApiResponse[dict])
def scenario_analysis(
    payload: ScenarioRequest,
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """D32 & D33: Análisis What-If de escenarios y sensibilidad."""
    projects_df = load_project_features(db)
    risk_df = load_risk_features(db)
    result = run_scenario_and_sensitivity_analysis(
        projects_df,
        risk_df,
        cost_shock_pct=payload.cost_shock_pct,
        schedule_acceleration_pct=payload.schedule_acceleration_pct,
        risk_mitigation_pct=payload.risk_mitigation_pct,
    )
    return ApiResponse(data=result, message="Scenario and sensitivity analysis completed")


@router.post("/optimize-resources", response_model=ApiResponse[dict])
def resource_optimization(
    payload: ResourceOptimizeRequest,
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """D29 & D30: Optimización lineal de asignación presupuestaria de contingencia."""
    projects_df = load_project_features(db)
    result = optimize_resource_allocation(projects_df, extra_budget=payload.extra_budget)
    return ApiResponse(data=result, message="Resource allocation optimization completed")


@router.post("/copilot", response_model=ApiResponse[dict])
def ai_copilot_query(
    payload: CopilotQueryRequest,
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """Asistente analítico en lenguaje natural respaldado por el Data Warehouse."""
    result = answer_copilot_question(db, payload.question)
    return ApiResponse(data=result, message="Copilot response generated")

