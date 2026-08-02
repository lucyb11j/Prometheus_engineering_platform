import os
from dataclasses import dataclass, field


@dataclass
class SourceAPIConfig:
    host: str = "0.0.0.0"
    port: int = 8000
    reload: bool = False
    ssl_certfile: str | None = None
    ssl_keyfile: str | None = None
    verify_ssl: bool = False

    def __post_init__(self):
        self.host = os.getenv("SOURCE_API_HOST", self.host)
        self.port = int(os.getenv("SOURCE_API_PORT", str(self.port)))
        self.reload = os.getenv("SOURCE_API_RELOAD", "false").lower() == "true"
        self.ssl_certfile = os.getenv("SOURCE_API_SSL_CERT", self.ssl_certfile)
        self.ssl_keyfile = os.getenv("SOURCE_API_SSL_KEY", self.ssl_keyfile)
        self.verify_ssl = os.getenv("SOURCE_API_VERIFY_SSL", "false").lower() == "true"

    @property
    def base_url(self) -> str:
        protocol = "https" if self.ssl_certfile else "http"
        return f"{protocol}://{self.host}:{self.port}"

    @property
    def use_ssl(self) -> bool:
        return self.ssl_certfile is not None and self.ssl_keyfile is not None


@dataclass
class DataConfig:
    scada_equipment_count: int = 20
    scada_readings_per_equipment: int = 50
    primavera_projects: int = 10
    primavera_activities_per_project: int = 20
    erp_transactions_count: int = 200
    maintenance_orders_count: int = 150
    hr_employees_count: int = 100
    procurement_contracts_count: int = 50

    def __post_init__(self):
        self.scada_equipment_count = int(os.getenv("SCADA_EQUIPMENT_COUNT", str(self.scada_equipment_count)))
        self.scada_readings_per_equipment = int(os.getenv("SCADA_READINGS_PER_EQUIPMENT", str(self.scada_readings_per_equipment)))
        self.primavera_projects = int(os.getenv("PRIMAVERA_PROJECTS", str(self.primavera_projects)))
        self.primavera_activities_per_project = int(os.getenv("PRIMAVERA_ACTIVITIES_PER_PROJECT", str(self.primavera_activities_per_project)))
        self.erp_transactions_count = int(os.getenv("ERP_TRANSACTIONS_COUNT", str(self.erp_transactions_count)))
        self.maintenance_orders_count = int(os.getenv("MAINTENANCE_ORDERS_COUNT", str(self.maintenance_orders_count)))
        self.hr_employees_count = int(os.getenv("HR_EMPLOYEES_COUNT", str(self.hr_employees_count)))
        self.procurement_contracts_count = int(os.getenv("PROCUREMENT_CONTRACTS_COUNT", str(self.procurement_contracts_count)))


source_config = SourceAPIConfig()
data_config = DataConfig()
