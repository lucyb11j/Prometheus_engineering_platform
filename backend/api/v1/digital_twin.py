from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from pydantic import BaseModel

from backend.core.database import get_db
from backend.core.security import require_roles
from backend.models.platform_models import PlatformUser
from backend.schemas.common import ApiResponse
from backend.schemas.digital_twin import IoTTelemetryIn
from ml.digital_twin import (
    acknowledge_scada_alert,
    build_digital_twin_snapshot,
    get_asset_twin_telemetry,
    ingest_live_iot_reading,
)


class AlertAckIn(BaseModel):
    status: str = "ACKNOWLEDGED"
    note: str | None = None

router = APIRouter(prefix="/digital-twin", tags=["Digital Twin Ecosystem (Release 7)"])

_ALL_READ_ROLES = ("Admin", "Executive", "Director", "Analyst", "Engineer")


@router.get("/overview", response_model=ApiResponse[dict])
def digital_twin_overview(
    load_factor_pct: float = Query(default=100.0, ge=50.0, le=160.0),
    ambient_temp_delta: float = Query(default=0.0, ge=-15.0, le=25.0),
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """D37–D39: Snapshot virtual de activos, alertas SCADA y salud por sitio."""
    snapshot = build_digital_twin_snapshot(
        db,
        load_factor_pct=load_factor_pct,
        ambient_temp_delta=ambient_temp_delta,
    )
    return ApiResponse(data=snapshot, message="Digital Twin snapshot loaded")


@router.get("/assets/{equipment_id}", response_model=ApiResponse[dict])
def digital_twin_asset_detail(
    equipment_id: str,
    limit: int = Query(default=40, ge=5, le=200),
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles(*_ALL_READ_ROLES)),
):
    """D36: Telemetría de sensores y alertas activas para un activo físico."""
    detail = get_asset_twin_telemetry(db, equipment_id=equipment_id, limit=limit)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Equipment '{equipment_id}' not found",
        )
    return ApiResponse(data=detail, message=f"Digital Twin telemetry for {equipment_id}")


@router.post("/telemetry", response_model=ApiResponse[dict], status_code=status.HTTP_201_CREATED)
def post_iot_telemetry(
    payload: IoTTelemetryIn,
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles("Admin", "Engineer")),
):
    """D35: Ingesta lectura IoT en vivo al gemelo digital y evalúa alertas."""
    try:
        res = ingest_live_iot_reading(
            db,
            equipment_id=payload.equipment_id,
            sensor_type=payload.sensor_type,
            reading_value=payload.reading_value,
            unit=payload.unit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return ApiResponse(data=res, message="Live IoT telemetry ingested into Digital Twin")


@router.post("/alerts/{alert_id}/acknowledge", response_model=ApiResponse[dict])
def ack_alert(
    alert_id: str,
    payload: AlertAckIn | None = None,
    db: Session = Depends(get_db),
    current_user: PlatformUser = Depends(require_roles("Admin", "Director", "Engineer")),
):
    """Reconoce o cierra operativamente una alerta SCADA del Gemelo Digital."""
    st = payload.status if payload else "ACKNOWLEDGED"
    note = payload.note if payload else None
    res = acknowledge_scada_alert(db, alert_id=alert_id, username=current_user.username, status=st, note=note)
    return ApiResponse(data=res, message=f"Alert {alert_id} marked as {st}")

