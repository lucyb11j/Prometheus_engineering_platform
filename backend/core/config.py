import logging
import os
from pydantic_settings import BaseSettings

logger = logging.getLogger("prometheus.config")

_INSECURE_DEFAULT_SECRETS = {
    "pap-dev-secret-change-in-production",
    "pap-dev-enc-key-change-in-production",
    "tu_password_secreto",
    "Admin123!",
    "SuperAdmin123!",
}


class Settings(BaseSettings):
    APP_NAME: str = "Prometheus Analytics Platform API"
    APP_VERSION: str = "1.2.0"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development").lower()

    DB_HOST: str = os.getenv("DB_HOST", "localhost")
    DB_PORT: int = int(os.getenv("DB_PORT", "5432"))
    DB_NAME: str = os.getenv("DB_NAME", "analytics_db")
    DB_USER: str = os.getenv("DB_USER", "admin")
    DB_PASSWORD: str = os.getenv("DB_PASSWORD", "tu_password_secreto")

    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "pap-dev-secret-change-in-production")
    CREDENTIAL_ENCRYPTION_KEY: str = os.getenv(
        "CREDENTIAL_ENCRYPTION_KEY", "pap-dev-enc-key-change-in-production"
    )
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
    REFRESH_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_MINUTES", "10080"))
    COOKIE_SECURE: bool = os.getenv("COOKIE_SECURE", "false").lower() == "true"
    ALERT_WEBHOOK_URL: str = os.getenv("ALERT_WEBHOOK_URL", "")

    DEFAULT_ADMIN_USERNAME: str = os.getenv("DEFAULT_ADMIN_USERNAME", "admin")
    DEFAULT_ADMIN_EMAIL: str = os.getenv("DEFAULT_ADMIN_EMAIL", "admin@prometheus.local")
    DEFAULT_ADMIN_PASSWORD: str = os.getenv("DEFAULT_ADMIN_PASSWORD", "Admin123!")
    DEFAULT_SUPERADMIN_USERNAME: str = os.getenv("DEFAULT_SUPERADMIN_USERNAME", "superadmin")
    DEFAULT_SUPERADMIN_EMAIL: str = os.getenv("DEFAULT_SUPERADMIN_EMAIL", "superadmin@prometheus.local")
    DEFAULT_SUPERADMIN_PASSWORD: str = os.getenv("DEFAULT_SUPERADMIN_PASSWORD", "SuperAdmin123!")

    CORS_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:3000,http://localhost:5173,http://localhost:8501",
        ).split(",")
        if origin.strip()
    ]

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+psycopg2://{self.DB_USER}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
        )

    def validate_production_security(self) -> None:
        """Exige secretos no por defecto en producción (ISO/IEC 27001 / NFR-003)."""
        insecure_fields = []
        if self.JWT_SECRET_KEY in _INSECURE_DEFAULT_SECRETS or len(self.JWT_SECRET_KEY) < 24:
            insecure_fields.append("JWT_SECRET_KEY")
        if self.CREDENTIAL_ENCRYPTION_KEY in _INSECURE_DEFAULT_SECRETS or len(self.CREDENTIAL_ENCRYPTION_KEY) < 24:
            insecure_fields.append("CREDENTIAL_ENCRYPTION_KEY")
        if self.DB_PASSWORD in _INSECURE_DEFAULT_SECRETS:
            insecure_fields.append("DB_PASSWORD")
        if self.DEFAULT_ADMIN_PASSWORD in _INSECURE_DEFAULT_SECRETS:
            insecure_fields.append("DEFAULT_ADMIN_PASSWORD")
        if self.DEFAULT_SUPERADMIN_PASSWORD in _INSECURE_DEFAULT_SECRETS:
            insecure_fields.append("DEFAULT_SUPERADMIN_PASSWORD")

        if insecure_fields:
            msg = f"Insecure default credentials detected for: {', '.join(insecure_fields)}"
            if self.ENVIRONMENT == "production":
                raise RuntimeError(f"Refusing to start in production: {msg}")
            logger.warning("[DEV WARNING] %s — configure via environment variables before production.", msg)


settings = Settings()

