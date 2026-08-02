import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ingestion.service import ingestion_service

log = logging.getLogger("metadata.sync")


def sync_metadata_from_information_schema():
    """
    Sincroniza metadata.tables y metadata.columns desde information_schema.
    
    Ejecuta después de cada etapa del pipeline para mantener
    el catálogo actualizado automáticamente.
    """
    log.info("Syncing metadata from information_schema...")

    query = """
        SELECT 
            table_schema,
            table_name,
            column_name,
            data_type,
            is_nullable,
            CASE 
                WHEN constraint_type = 'PRIMARY KEY' THEN TRUE 
                ELSE FALSE 
            END as is_primary_key
        FROM information_schema.columns c
        LEFT JOIN information_schema.key_column_usage kcu
            ON c.table_schema = kcu.table_schema 
            AND c.table_name = kcu.table_name 
            AND c.column_name = kcu.column_name
        LEFT JOIN information_schema.table_constraints tc
            ON kcu.constraint_name = tc.constraint_name 
            AND tc.constraint_type = 'PRIMARY KEY'
        WHERE c.table_schema IN ('staging', 'raw', 'trusted', 'curated')
        ORDER BY c.table_schema, c.table_name, c.ordinal_position
    """

    columns = ingestion_service.execute_query(query)

    tables = {}
    for col in columns:
        key = (col["table_schema"], col["table_name"])
        if key not in tables:
            tables[key] = []
        tables[key].append(col)

    for (schema, table_name), cols in tables.items():
        ingestion_service.execute_statement(
            """
            INSERT INTO metadata.tables (schema_name, table_name, column_count, last_refreshed)
            VALUES (%s, %s, %s, NOW())
            ON CONFLICT (schema_name, table_name) DO UPDATE SET
                column_count = EXCLUDED.column_count,
                last_refreshed = NOW()
            """,
            (schema, table_name, len(cols)),
        )

        table_id_query = ingestion_service.execute_query(
            "SELECT table_id FROM metadata.tables WHERE schema_name = %s AND table_name = %s",
            (schema, table_name),
        )
        if table_id_query:
            table_id = table_id_query[0]["table_id"]
            ingestion_service.execute_statement(
                "DELETE FROM metadata.columns WHERE table_id = %s",
                (table_id,),
            )
            for col in cols:
                ingestion_service.execute_statement(
                    """
                    INSERT INTO metadata.columns (table_id, column_name, data_type, is_nullable, is_primary_key)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (table_id, col["column_name"], col["data_type"], 
                     col["is_nullable"] == "YES", col["is_primary_key"]),
                )

    log.info("Metadata sync completed: %d tables, %d columns", len(tables), len(columns))


if __name__ == "__main__":
    sync_metadata_from_information_schema()
