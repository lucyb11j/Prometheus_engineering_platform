# Guía de Ejecución — Data Warehouse

## Orden de ejecución

Los scripts deben ejecutarse en este orden estricto sobre una base de datos limpia (`analytics_db`):

```bash
PGPASSWORD=tu_password_secreto psql -h localhost -U admin -d analytics_db -f warehouse/sql/create_schemas.sql
PGPASSWORD=tu_password_secreto psql -h localhost -U admin -d analytics_db -f warehouse/sql/create_staging_tables.sql
PGPASSWORD=tu_password_secreto psql -h localhost -U admin -d analytics_db -f warehouse/sql/create_raw_tables.sql
PGPASSWORD=tu_password_secreto psql -h localhost -U admin -d analytics_db -f warehouse/sql/create_trusted_tables.sql
PGPASSWORD=tu_password_secreto psql -h localhost -U admin -d analytics_db -f warehouse/sql/create_dimensions.sql
PGPASSWORD=tu_password_secreto psql -h localhost -U admin -d analytics_db -f warehouse/sql/create_facts.sql
PGPASSWORD=tu_password_secreto psql -h localhost -U admin -d analytics_db -f warehouse/sql/create_audit_tables.sql
PGPASSWORD=tu_password_secreto psql -h localhost -U admin -d analytics_db -f warehouse/sql/create_metadata_tables.sql
PGPASSWORD=tu_password_secreto psql -h localhost -U admin -d analytics_db -f warehouse/sql/table.sql
```

*(Opcional para pruebas sin APIs)* Cargar datos semilla:
```bash
PGPASSWORD=tu_password_secreto psql -h localhost -U admin -d analytics_db -f warehouse/sql/seed_data.sql
```

## Ejecución del Pipeline Completo (APIs → Staging → Raw → Trusted → Curated → dbt)

```bash
# 1. Levantar APIs origen
python -m source_apis.main

# 2. Ejecutar pipeline completo (7 etapas + sync metadata)
python etl/main.py

# 3. Ejecutar pruebas de calidad
pytest tests/
```

También soporta modo CSV clásico (`datasets/*.csv`):
```bash
python etl/main.py --mode csv
```
