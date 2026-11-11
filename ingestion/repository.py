from abc import ABC, abstractmethod
from typing import Any


class IngestionRepository(ABC):
    """
    Interfaz abstracta para repositorios de persistencia.
    
    Permite cambiar la implementación sin modificar el código que la usa.
    
    Implementaciones posibles:
    - PostgresRepository
    - SnowflakeRepository
    - BigQueryRepository
    - S3Repository
    """

    @abstractmethod
    def insert_records(
        self,
        table_name: str,
        columns: list[str],
        records: list[dict],
        metadata: dict[str, Any],
    ) -> int:
        """
        Inserta registros en una tabla.
        
        Args:
            table_name: Nombre completo de la tabla
            columns: Lista de columnas
            records: Lista de diccionarios con los datos
            metadata: Metadata adicional (batch_id, source_system, etc.)
        
        Returns:
            Número de registros insertados
        """
        pass

    @abstractmethod
    def execute_query(self, query: str, params: tuple | None = None) -> list[dict]:
        """Ejecuta una consulta SELECT."""
        pass

    @abstractmethod
    def execute_statement(self, statement: str, params: tuple | None = None) -> int:
        """Ejecuta un statement (INSERT, UPDATE, DELETE)."""
        pass

    @abstractmethod
    def cleanup_staging(self, table_name: str, source_system: str | None = None) -> int:
        """Limpia datos previos en la tabla de staging antes de una carga."""
        pass

    @abstractmethod
    def health_check(self) -> bool:
        """Verifica si el repositorio está disponible."""
        pass
