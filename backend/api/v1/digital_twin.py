import asyncio

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.core.database import SessionLocal, get_db
from backend.core.security import decode_access_token, is_token_revoked, require_roles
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


@router.websocket("/ws/telemetry")
async def digital_twin_ws_stream(
    websocket: WebSocket,
    token: str | None = Query(default=None),
    load_factor_pct: float = Query(default=100.0, ge=50.0, le=160.0),
    ambient_temp_delta: float = Query(default=0.0, ge=-15.0, le=25.0),
    interval_sec: int = Query(default=10, ge=3, le=60),
):
    """R7: Streaming WebSocket en vivo del snapshot del Gemelo Digital SCADA (autenticado por JWT)."""
    if not token:
        await websocket.close(code=1008)
        return
    try:
        payload = decode_access_token(token)
        jti = payload.get("jti")
    except Exception:
        await websocket.close(code=1008)
        return

    db_check = SessionLocal()
    try:
        if jti and is_token_revoked(db_check, jti):
            await websocket.close(code=1008)
            return
    finally:
        db_check.close()

    await websocket.accept()
    try:
        while True:
            db = SessionLocal()
            try:
                snapshot = build_digital_twin_snapshot(
                    db,
                    load_factor_pct=load_factor_pct,
                    ambient_temp_delta=ambient_temp_delta,
                )
            finally:
                db.close()
            await websocket.send_json({"type": "digital_twin_snapshot", "data": snapshot})
            await asyncio.sleep(interval_sec)
    except WebSocketDisconnect:
        return

