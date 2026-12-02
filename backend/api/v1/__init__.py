from fastapi import APIRouter

from backend.api.v1.advanced import router as advanced_router
from backend.api.v1.alerts import router as alerts_router
from backend.api.v1.analytics import router as analytics_router
from backend.api.v1.auth import router as auth_router
from backend.api.v1.digital_twin import router as digital_twin_router
from backend.api.v1.etl import router as etl_router
from backend.api.v1.forecasts import router as forecasts_router
from backend.api.v1.reports import router as reports_router
from backend.api.v1.sources import router as sources_router
from backend.api.v1.superadmin import router as superadmin_router
from backend.api.v1.users import router as users_router

api_v1_router = APIRouter()
api_v1_router.include_router(auth_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(superadmin_router)
api_v1_router.include_router(sources_router)
api_v1_router.include_router(etl_router)
api_v1_router.include_router(analytics_router)
api_v1_router.include_router(forecasts_router)
api_v1_router.include_router(advanced_router)
api_v1_router.include_router(digital_twin_router)
api_v1_router.include_router(alerts_router)
api_v1_router.include_router(reports_router)

