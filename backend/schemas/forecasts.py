from typing import Any

from pydantic import BaseModel


class PortfolioForecastOut(BaseModel):
    summary: dict[str, Any]
    cost_forecasts: list[dict[str, Any]]
    schedule_forecasts: list[dict[str, Any]]
    equipment_failures: list[dict[str, Any]]
    risk_scores: list[dict[str, Any]]


class ProjectForecastDetailOut(BaseModel):
    project_id: str
    project_name: str
    budget: float
    cpi: float
    predicted_eac: float
    slope_per_month: float
    model_type: str
    historical: list[dict[str, Any]]
    forecast: list[dict[str, Any]]

