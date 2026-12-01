from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.core.security import require_roles
from backend.models.platform_models import PlatformUser
from backend.schemas.common import ApiResponse
from backend.services.notification_service import (
    evaluate_and_dispatch_alerts,
    list_alert_notifications,
)

router = APIRouter(prefix="/alerts", tags=["Push Alerts & Webhooks (FR-060)"])


@router.get("", response_model=ApiResponse[list[dict]])
def get_alerts(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles("Admin", "Executive", "Director", "Analyst", "Engineer")),
):
    """FR-060: Consulta la bitácora de alertas disparadas por transgresión de umbrales."""
    items = list_alert_notifications(db, limit=limit)
    return ApiResponse(data=items, message=f"{len(items)} alert notifications returned")


@router.post("/evaluate", response_model=ApiResponse[dict])
def trigger_alert_evaluation(
    spi_threshold: float = Query(default=0.85, ge=0.5, le=1.0),
    cpi_threshold: float = Query(default=0.85, ge=0.5, le=1.0),
    db: Session = Depends(get_db),
    _: PlatformUser = Depends(require_roles("Admin", "Director", "Engineer")),
):
    """FR-060: Evalúa umbrales EVM y SCADA críticos y despacha notificaciones Webhook/In-App."""
    res = evaluate_and_dispatch_alerts(db, spi_threshold=spi_threshold, cpi_threshold=cpi_threshold)
    return ApiResponse(data=res, message=f"{res['dispatched_count']} alerts evaluated and recorded")
