from pydantic import BaseModel, Field


class MonteCarloRequest(BaseModel):
    project_id: str | None = None
    iterations: int = Field(default=2000, ge=200, le=10000)


class ScenarioRequest(BaseModel):
    cost_shock_pct: float = Field(default=5.0, ge=-50.0, le=100.0)
    schedule_acceleration_pct: float = Field(default=0.0, ge=-30.0, le=50.0)
    risk_mitigation_pct: float = Field(default=25.0, ge=0.0, le=90.0)


class ResourceOptimizeRequest(BaseModel):
    extra_budget: float = Field(default=250000.0, ge=1000.0, le=50000000.0)


class CopilotQueryRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=500)

