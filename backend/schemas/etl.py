from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class EtlTriggerRequest(BaseModel):
    mode: Literal["auto", "api", "csv"] = "api"
    stages: list[str] | None = Field(default=None, description="Lista opcional de etapas a ejecutar")


class EtlTriggerResponse(BaseModel):
    job_id: str
    mode: str
    status: str
    started_at: datetime


class EtlExecutionOut(BaseModel):
    execution_id: str
    pipeline_name: str
    stage_name: str
    source_system: str | None = None
    status: str
    started_at: datetime
    completed_at: datetime | None = None
    duration_seconds: float | None = None
    records_processed: int = 0
    records_rejected: int = 0
    error_message: str | None = None


class DataQualityLogOut(BaseModel):
    check_id: int
    source_system: str
    table_name: str
    check_name: str
    check_type: str
    total_records: int
    passed_records: int
    failed_records: int
    pass_rate: float | None = None
    status: str
    checked_at: datetime
    details: dict[str, Any] | None = None

