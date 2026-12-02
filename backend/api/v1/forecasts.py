from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.core.security import require_roles
from backend.models.platform_models import PlatformUser
from backend.schemas.common import ApiResponse
from backend.schemas.forecasts import PortfolioForecastOut, ProjectForecastDetailOut
from ml.anomaly import detect_scada_anomalies
from ml.features import (
    load_equipment_maintenance_features,
    load_project_cost_timeseries,
    load_project_features,
    load_risk_features,
    load_scada_readings_features,
    load_schedule_timeseries,
)
from ml.forecasting import (
    compute_risk_scores,
    forecast_portfolio_costs,
    forecast_portfolio_schedule,
    forecast_project_trajectory,
    predict_equipment_failures,
)
from ml.models import compute_model_drift, predict_project_ml_insights
from ml.registry import list_model_run_history, list_registered_models
from pipelines.ml_training_pipeline import run_ml_training_pipeline

router = APIRouter(prefix="/forecasts", tags=["Predictive Analytics & Forecasting (Release 4)"])

_ALL_READ_ROLES = ("Admin", "Executive", "Director", "Analyst", "Engineer")


@router.get("/portfolio", response_model=ApiResponse[PortfolioForecastOut])
def portfolio_forecasts(
    horizon_months: int = Query(default=3, ge=1, le=12),
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """D18–D22: Pronóstico completo de costos (EAC), retrasos, fallas de equipo y scoring EMV."""
    projects_df = load_project_features(db)
    cost_ts_df = load_project_cost_timeseries(db)
    schedule_ts_df = load_schedule_timeseries(db)
    equip_df = load_equipment_maintenance_features(db)
    risk_df = load_risk_features(db)

    cost_forecasts = forecast_portfolio_costs(projects_df, cost_ts_df, horizon_months=horizon_months)
    schedule_forecasts = forecast_portfolio_schedule(projects_df, schedule_ts_df)
    equipment_failures = predict_equipment_failures(equip_df)
    risk_scores = compute_risk_scores(risk_df)

    total_budget = sum(r["budget"] for r in cost_forecasts)
    total_eac = sum(r["predicted_eac"] for r in cost_forecasts)
    delayed_projects = sum(1 for r in schedule_forecasts if r["estimated_delay_days"] > 5)
    critical_equip = sum(1 for r in equipment_failures if r["failure_risk_tier"] in ("Critical", "High"))
    total_emv = sum(r["emv_cost"] for r in risk_scores)

    summary = {
        "total_budget": round(total_budget, 2),
        "total_predicted_eac": round(total_eac, 2),
        "projected_portfolio_overrun": round(total_eac - total_budget, 2),
        "delayed_projects_count": delayed_projects,
        "high_risk_equipment_count": critical_equip,
        "total_risk_emv": round(total_emv, 2),
    }

    return ApiResponse(
        data=PortfolioForecastOut(
            summary=summary,
            cost_forecasts=cost_forecasts,
            schedule_forecasts=schedule_forecasts,
            equipment_failures=equipment_failures[:20],
            risk_scores=risk_scores[:25],
        ),
        message="Portfolio predictive forecasts generated",
    )


@router.get("/projects/{project_id}", response_model=ApiResponse[ProjectForecastDetailOut])
def project_cost_forecast(
    project_id: str,
    horizon_months: int = Query(default=3, ge=1, le=12),
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """D19: Serie histórica + trayectoria proyectada con bandas de confianza para un proyecto."""
    projects_df = load_project_features(db)
    match = projects_df[projects_df["project_id"] == project_id]
    if match.empty:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project '{project_id}' not found",
        )

    proj = match.iloc[0]
    cost_ts = load_project_cost_timeseries(db, project_id=project_id)
    traj = forecast_project_trajectory(
        cost_ts,
        budget=float(proj["budget"]),
        cpi=float(proj["cpi"]),
        horizon_months=horizon_months,
    )

    return ApiResponse(
        data=ProjectForecastDetailOut(
            project_id=project_id,
            project_name=str(proj["project_name"]),
            budget=round(float(proj["budget"]), 2),
            cpi=round(float(proj["cpi"]), 2),
            predicted_eac=traj["predicted_eac"],
            slope_per_month=traj["slope_per_month"],
            model_type=traj["model_type"],
            historical=traj["historical"],
            forecast=traj["forecast"],
        ),
        message=f"Forecast trajectory generated for {project_id}",
    )


@router.post("/ml/train", response_model=ApiResponse[dict])
def train_ml_models(
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles("Admin", "Engineer")),
):
    """D23–D28: Ejecuta el pipeline de entrenamiento supervisado RF e IsolationForest."""
    result = run_ml_training_pipeline(db=db)
    return ApiResponse(data=result, message="ML models trained and registered")


@router.get("/ml/status", response_model=ApiResponse[dict])
def ml_models_status(
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """D24–D28: Estado de modelos registrados, predicciones RF y anomalías SCADA."""
    projects_df = load_project_features(db)
    scada_df = load_scada_readings_features(db)
    project_insights = predict_project_ml_insights(projects_df)
    scada_anomalies = detect_scada_anomalies(scada_df, limit=25)
    drift_report = compute_model_drift(projects_df)
    models = list_registered_models()
    run_history = list_model_run_history(limit=20)

    return ApiResponse(
        data={
            "models": models,
            "run_history": run_history,
            "project_insights": project_insights,
            "scada_anomalies": scada_anomalies,
            "drift_report": drift_report,
        },
        message="ML models status and SCADA anomalies loaded",
    )

