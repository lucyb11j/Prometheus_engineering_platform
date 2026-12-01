from contextlib import asynccontextmanager
import time
import uuid

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from backend.api.v1 import api_v1_router
from backend.core.config import settings
from backend.core.database import SessionLocal, init_platform_schema
from backend.core.logging_config import configure_structured_logging, get_logger, request_id_ctx
from backend.core.metrics import HTTP_REQUEST_LATENCY, HTTP_REQUESTS_TOTAL
from backend.services.auth_service import ensure_default_admin
from backend.services.etl_service import reconcile_orphan_jobs
from backend.services.scheduler_service import start_scheduler, stop_scheduler
from backend.services.source_service import ensure_default_sources

configure_structured_logging()
logger = get_logger("api")


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.validate_production_security()
    init_platform_schema()
    db = SessionLocal()
    try:
        ensure_default_admin(db)
        ensure_default_sources(db)
        reconcile_orphan_jobs(db)
    finally:
        db.close()
    start_scheduler()
    try:
        yield
    finally:
        await stop_scheduler()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Enterprise REST API (OpenAPI 3.1) para Prometheus Analytics Platform",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)


@app.middleware("http")
async def prometheus_metrics_middleware(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
    token = request_id_ctx.set(req_id)
    try:
        if request.url.path == "/metrics":
            response = await call_next(request)
            response.headers["X-Request-ID"] = req_id
            return response
        start = time.perf_counter()
        response = await call_next(request)
        duration = time.perf_counter() - start
        route = request.scope.get("route")
        route_path = getattr(route, "path", request.url.path)
        HTTP_REQUESTS_TOTAL.labels(request.method, route_path, str(response.status_code)).inc()
        HTTP_REQUEST_LATENCY.labels(request.method, route_path).observe(duration)
        response.headers["X-Request-ID"] = req_id
        logger.info("%s %s -> %s (%.1fms)", request.method, route_path, response.status_code, duration * 1000)
        return response
    finally:
        request_id_ctx.reset(token)


@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok", "service": settings.APP_NAME, "version": settings.APP_VERSION}


@app.get("/metrics", tags=["Observability"], include_in_schema=False)
def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


app.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host="0.0.0.0", port=8001, reload=False)
