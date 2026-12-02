from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.core.config import settings


class Base(DeclarativeBase):
    pass


engine: Engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_platform_schema(target_engine: Engine | None = None) -> None:
    """Crea el esquema `app` (en PostgreSQL), tablas y columnas evolutivas idempotentes."""
    active_engine = target_engine or engine
    if active_engine.dialect.name == "postgresql":
        with active_engine.begin() as conn:
            conn.execute(text("CREATE SCHEMA IF NOT EXISTS app"))
    Base.metadata.create_all(bind=active_engine)
    if active_engine.dialect.name == "postgresql":
        with active_engine.begin() as conn:
            conn.execute(text("ALTER TABLE app.users ADD COLUMN IF NOT EXISTS mfa_enabled BOOLEAN NOT NULL DEFAULT FALSE"))
            conn.execute(text("ALTER TABLE app.users ADD COLUMN IF NOT EXISTS mfa_secret_enc TEXT"))
            conn.execute(text("ALTER TABLE app.users ADD COLUMN IF NOT EXISTS allowed_projects JSONB"))
            conn.execute(text("ALTER TABLE app.users ADD COLUMN IF NOT EXISTS organization VARCHAR(100) NOT NULL DEFAULT 'Prometheus Corporate'"))
            conn.execute(text("ALTER TABLE app.users ADD COLUMN IF NOT EXISTS managed_by VARCHAR(80)"))


def get_db() -> Generator[Session, None, None]:
    """Dependencia FastAPI para entregar una sesión SQLAlchemy por request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

