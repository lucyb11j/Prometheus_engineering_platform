import logging
import uuid
from datetime import datetime
from typing import Any

from ingestion.repository import IngestionRepository
from ingestion.postgres_repository import PostgresRepository

log = logging.getLogger("ingestion")


class IngestionService:
    """
    Servicio de ingesta que usa un repositorio abstracto.
    
    No conoce la implementación concreta del repositorio.
    Para cambiar de PostgreSQL a otro motor, solo se cambia
    el repositorio inyectado.
    """

    def __init__(self, repository: IngestionRepository | None = None):
        self._repository = repository or PostgresRepository()

    def insert_records(
        self,
        table_name: str,
        columns: list[str],
        records: list[dict],
        source_system: str,
        source_endpoint: str,
        batch_id: uuid.UUID | None = None,
        etl_execution_id: uuid.UUID | None = None,
        business_fields: list[str] | None = None,
    ) -> int:
        metadata = {
            "batch_id": batch_id or uuid.uuid4(),
            "source_system": source_system,
            "source_endpoint": source_endpoint,
            "etl_execution_id": etl_execution_id,
            "business_fields": business_fields,
        }
        return self._repository.insert_records(table_name, columns, records, metadata)

    def execute_query(self, query: str, params: tuple | None = None) -> list[dict]:
        return self._repository.execute_query(query, params)

    def execute_statement(self, statement: str, params: tuple | None = None) -> int:
        return self._repository.execute_statement(statement, params)

    def cleanup_staging(self, table_name: str, source_system: str | None = None) -> int:
        return self._repository.cleanup_staging(table_name, source_system)

    def health_check(self) -> bool:
        return self._repository.health_check()


ingestion_service = IngestionService()
