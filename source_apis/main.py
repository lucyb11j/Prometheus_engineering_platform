import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from source_apis.config import source_config
from source_apis.scada_api import router as scada_router
from source_apis.primavera_api import router as primavera_router
from source_apis.erp_api import router as erp_router
from source_apis.maintenance_api import router as maintenance_router
from source_apis.hr_api import router as hr_router
from source_apis.procurement_api import router as procurement_router

app = FastAPI(
    title="Engineering Platform - Source Systems Simulator",
    description="Mock APIs simulating SCADA, Primavera P6, ERP, Maintenance, HR, and Procurement systems",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(scada_router)
app.include_router(primavera_router)
app.include_router(erp_router)
app.include_router(maintenance_router)
app.include_router(hr_router)
app.include_router(procurement_router)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "services": {
            "scada": "operational",
            "primavera_p6": "operational",
            "erp": "operational",
            "maintenance": "operational",
            "hr": "operational",
            "procurement": "operational",
        },
    }


@app.get("/")
def root():
    return {
        "message": "Engineering Platform Source Systems Simulator",
        "version": "1.0.0",
        "available_systems": [
            {"name": "SCADA", "prefix": "/api/v1/scada", "docs": "/docs"},
            {"name": "Primavera P6", "prefix": "/api/v1/primavera", "docs": "/docs"},
            {"name": "ERP", "prefix": "/api/v1/erp", "docs": "/docs"},
            {"name": "Maintenance", "prefix": "/api/v1/maintenance", "docs": "/docs"},
            {"name": "HR", "prefix": "/api/v1/hr", "docs": "/docs"},
            {"name": "Procurement", "prefix": "/api/v1/procurement", "docs": "/docs"},
        ],
    }


if __name__ == "__main__":
    ssl_kwargs = {}
    if source_config.use_ssl:
        ssl_kwargs = {
            "ssl_certfile": source_config.ssl_certfile,
            "ssl_keyfile": source_config.ssl_keyfile,
        }
    uvicorn.run(
        "source_apis.main:app",
        host=source_config.host,
        port=source_config.port,
        reload=source_config.reload,
        **ssl_kwargs,
    )
