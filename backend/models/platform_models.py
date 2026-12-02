from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Integer, JSON, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.core.database import Base

_JSON_TYPE = JSON().with_variant(JSONB, "postgresql")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PlatformUser(Base):
    """Usuarios de plataforma y roles RBAC (Epics E01 / E02)."""

    __tablename__ = "users"
    __table_args__ = {"schema": "app"}

    user_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="Analyst")
    organization: Mapped[str] = mapped_column(String(100), nullable=False, default="Prometheus Corporate", index=True)
    managed_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    mfa_secret_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    allowed_projects: Mapped[list[str] | None] = mapped_column(_JSON_TYPE, nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class UserActivityAudit(Base):
    """Bitácora de auditoría de autenticación y administración (US-009)."""

    __tablename__ = "user_activity_audit"
    __table_args__ = {"schema": "app"}

    audit_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class DataSourceRegistry(Base):
    """Registro centralizado de fuentes reales y simuladas (Epic E03)."""

    __tablename__ = "data_sources"
    __table_args__ = {"schema": "app"}

    source_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    connection_config: Mapped[dict] = mapped_column(_JSON_TYPE, nullable=False, default=dict)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str] = mapped_column(String(80), nullable=False, default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


class EtlJobRecord(Base):
    """Persistencia de jobs ETL lanzados desde la API (US-015 / US-017)."""

    __tablename__ = "etl_jobs"
    __table_args__ = {"schema": "app"}

    job_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    mode: Mapped[str] = mapped_column(String(20), nullable=False)
    pid: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="RUNNING")
    exit_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    triggered_by: Mapped[str] = mapped_column(String(80), nullable=False, default="system")
    log_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RevokedToken(Base):
    """Lista negra persistente de JWT revocados por jti (logout / rotación de refresh tokens)."""

    __tablename__ = "revoked_tokens"
    __table_args__ = {"schema": "app"}

    jti: Mapped[str] = mapped_column(String(64), primary_key=True)
    username: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    token_type: Mapped[str] = mapped_column(String(16), nullable=False, default="access")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    revoked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class AlertNotification(Base):
    """Bitácora y despacho de alertas push/webhook por transgresión de umbrales (FR-060)."""

    __tablename__ = "alert_notifications"
    __table_args__ = {"schema": "app"}

    notification_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    channel: Mapped[str] = mapped_column(String(32), nullable=False, default="in_app")
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="EVM")
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="High")
    entity_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    delivery_status: Mapped[str] = mapped_column(String(32), nullable=False, default="STORED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class AlertAcknowledgement(Base):
    """Registro de reconocimiento y cierre operativo de alertas SCADA (Gemelo Digital)."""

    __tablename__ = "alert_acknowledgements"
    __table_args__ = {"schema": "app"}

    alert_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    acknowledged_by: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="ACKNOWLEDGED")
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    acknowledged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class EtlSchedule(Base):
    """Programación de ejecuciones ETL recurrentes mediante expresiones Cron."""

    __tablename__ = "etl_schedules"
    __table_args__ = {"schema": "app"}

    schedule_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    cron_expression: Mapped[str] = mapped_column(String(64), nullable=False, default="0 5 * * *")
    mode: Mapped[str] = mapped_column(String(32), nullable=False, default="api")
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sla_deadline: Mapped[str] = mapped_column(String(16), nullable=False, default="06:00")
    created_by: Mapped[str] = mapped_column(String(80), nullable=False, default="admin")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class EtlDlqEntry(Base):
    """Dead-Letter Queue (DLQ) real para registros fallidos con reintentos exponenciales (R1)."""

    __tablename__ = "etl_dlq_entries"
    __table_args__ = {"schema": "app"}

    dlq_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_system: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    record_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    error_message: Mapped[str] = mapped_column(Text, nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="PENDING", index=True)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
