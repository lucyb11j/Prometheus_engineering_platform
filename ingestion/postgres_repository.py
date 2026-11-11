import hashlib
import logging
import uuid
from datetime import datetime
from typing import Any

import psycopg2
from psycopg2.extras import execute_values

from ingestion.repository import IngestionRepository

log = logging.getLogger("ingestion.postgres")


class PostgresRepository(IngestionRepository):
    """
    Implementación de IngestionRepository para PostgreSQL.
    
    Para cambiar a otro motor (Snowflake, BigQuery, S3),
    crear una nueva clase que implemente IngestionRepository.
    """

    def __init__(self):
        self._conn = None

    def _get_connection(self):
        if self._conn is None or self._conn.closed:
            from etl.config.database import config
            self._conn = psycopg2.connect(config.DB.dsn)
        return self._conn

    def close(self):
        if self._conn and not self._conn.closed:
            self._conn.close()
            self._conn = None

    def compute_record_hash(self, record: dict, business_fields: list[str] | None = None) -> str:
        """
        Calcula hash MD5 usando SOLO datos de negocio.
        
        NO incluye campos de metadata que cambian entre cargas.
        """
        exclude_fields = {
            "batch_id", "ingestion_timestamp", "etl_execution_id",
            "record_hash", "source_system", "source_endpoint",
            "file_name", "file_row_number", "load_id",
        }
        if business_fields:
            hash_data = {k: v for k, v in record.items() if k in business_fields}
        else:
            hash_data = {k: v for k, v in record.items() if k not in exclude_fields}
        
        sorted_items = sorted(hash_data.items())
        return hashlib.md5(str(sorted_items).encode()).hexdigest()

    def insert_records(
        self,
        table_name: str,
        columns: list[str],
        records: list[dict],
        metadata: dict[str, Any],
    ) -> int:
        if not records:
            return 0

        conn = self._get_connection()
        try:
            batch_id = metadata.get("batch_id", uuid.uuid4())
            source_system = metadata.get("source_system", "")
            source_endpoint = metadata.get("source_endpoint", "")
            etl_execution_id = metadata.get("etl_execution_id")
            business_fields = metadata.get("business_fields")

            rows_to_insert = []
            for i, record in enumerate(records):
                row = []
                for col in columns:
                    if col == "batch_id":
                        row.append(str(batch_id))
                    elif col == "source_system":
                        row.append(source_system)
                    elif col == "source_endpoint":
                        row.append(source_endpoint)
                    elif col == "ingestion_timestamp":
                        row.append(datetime.now())
                    elif col == "record_hash":
                        row.append(self.compute_record_hash(record, business_fields))
                    elif col == "etl_execution_id":
                        row.append(str(etl_execution_id) if etl_execution_id else None)
                    elif col == "file_name":
                        row.append(None)
                    elif col == "file_row_number":
                        row.append(i + 1)
                    else:
                        val = record.get(col)
                        row.append(str(val) if val not in (None, "") else None)
                rows_to_insert.append(row)

            with conn.cursor() as cur:
                insert_cols = ", ".join(columns)
                execute_values(
                    cur,
                    f"INSERT INTO {table_name} ({insert_cols}) VALUES %s",
                    rows_to_insert,
                    page_size=500,
                )
            conn.commit()
            log.info("Inserted %d records into %s (batch: %s)", len(records), table_name, batch_id)
            return len(records)
        except Exception as e:
            conn.rollback()
            log.error("Error inserting into %s: %s", table_name, e)
            raise

    def execute_query(self, query: str, params: tuple | None = None) -> list[dict]:
        conn = self._get_connection()
        with conn.cursor() as cur:
            cur.execute(query, params)
            columns = [desc[0] for desc in cur.description]
            return [dict(zip(columns, row)) for row in cur.fetchall()]

    def execute_statement(self, statement: str, params: tuple | None = None) -> int:
        conn = self._get_connection()
        with conn.cursor() as cur:
            cur.execute(statement, params)
            conn.commit()
            return cur.rowcount

    def cleanup_staging(self, table_name: str, source_system: str | None = None) -> int:
        import re
        if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*\.[a-zA-Z_][a-zA-Z0-9_]*", table_name):
            raise ValueError(f"Invalid table name: {table_name}")
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                if source_system:
                    cur.execute(f"DELETE FROM {table_name} WHERE source_system = %s", (source_system,))
                else:
                    cur.execute(f"TRUNCATE TABLE {table_name}")
                deleted = cur.rowcount
            conn.commit()
            return deleted if deleted >= 0 else 0
        except Exception as e:
            conn.rollback()
            log.error("Error cleaning up staging table %s: %s", table_name, e)
            raise

    def health_check(self) -> bool:
        try:
            conn = self._get_connection()
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
            return True
        except Exception:
            return False
