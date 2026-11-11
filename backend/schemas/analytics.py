from datetime import date
from typing import Any

from pydantic import BaseModel


class ExecutiveSummaryOut(BaseModel):
    snapshot_date: date | None = None
    total_projects: int
    active_projects: int
    total_budget: float
    total_actual_cost: float
    total_planned_cost: float
    avg_spi: float
    avg_risk_score: float
    total_hours_worked: float
    total_maintenance_cost: float


class ProjectDashboardOut(BaseModel):
    project_key: int
    project_id: str
    project_name: str
    project_type: str | None = None
    status: str
    budget: float
    total_planned_cost: float
    total_actual_cost: float
    total_cost_variance: float
    avg_spi: float
    latest_actual_progress: float
    latest_planned_progress: float
    performance_status: str


class PaginatedRowsOut(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[dict[str, Any]]


class PortfolioTrendsOut(BaseModel):
    monthly_costs: list[dict[str, Any]]
    risk_distribution: list[dict[str, Any]]
    cost_by_type: list[dict[str, Any]]


class ProjectDetailOut(BaseModel):
    project: dict[str, Any]
    schedule_curve: list[dict[str, Any]]
    monthly_costs: list[dict[str, Any]]
    vendor_breakdown: list[dict[str, Any]]
    risks: list[dict[str, Any]]
    workforce: list[dict[str, Any]]


class DomainAnalyticsOut(BaseModel):
    summary: dict[str, Any]
    breakdown: list[dict[str, Any]]
    items: list[dict[str, Any]]
