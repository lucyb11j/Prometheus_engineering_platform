from pydantic import BaseModel, Field


class IoTTelemetryIn(BaseModel):
    equipment_id: str = Field(..., min_length=2, max_length=64)
    sensor_type: str = Field(..., min_length=2, max_length=64)
    reading_value: float
    unit: str = Field(default="units", max_length=24)

