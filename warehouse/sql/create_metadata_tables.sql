-- ============================================================
-- METADATA SCHEMA - Catálogo del data warehouse
-- ============================================================
-- Propósito: Auto-descripción del sistema. Permite que el
--            sistema conozca sus fuentes y tablas sin depender
--            únicamente de archivos YAML.
-- ============================================================

CREATE SCHEMA IF NOT EXISTS metadata;

-- ============================================================
-- Fuentes de datos registradas
-- ============================================================
DROP TABLE IF EXISTS metadata.sources CASCADE;
CREATE TABLE metadata.sources (
    source_id           SERIAL PRIMARY KEY,
    source_name         TEXT UNIQUE NOT NULL,
    display_name        TEXT NOT NULL,
    description         TEXT,
    source_type         TEXT NOT NULL DEFAULT 'api',
    base_url            TEXT,
    is_enabled          BOOLEAN DEFAULT TRUE,
    sync_strategy       TEXT DEFAULT 'full',
    sync_frequency      TEXT DEFAULT 'daily',
    last_sync_timestamp TIMESTAMP,
    last_sync_status    TEXT,
    config_json         JSONB,
    created_at          TIMESTAMP DEFAULT NOW(),
    updated_at          TIMESTAMP DEFAULT NOW()
);

INSERT INTO metadata.sources (source_name, display_name, description, source_type, base_url, sync_strategy) VALUES
('scada', 'SCADA System', 'Lecturas de sensores industriales (IoT)', 'api', 'http://localhost:8000', 'incremental'),
('primavera_p6', 'Primavera P6', 'Cronogramas y actividades de proyectos', 'api', 'http://localhost:8000', 'full'),
('erp', 'ERP System', 'Transacciones financieras y compras', 'api', 'http://localhost:8000', 'incremental'),
('maintenance', 'Maintenance System', 'Órdenes de trabajo y mantenimiento', 'api', 'http://localhost:8000', 'incremental'),
('hr', 'HR System', 'Recursos humanos y nómina', 'api', 'http://localhost:8000', 'incremental'),
('procurement', 'Procurement System', 'Contratos y adquisiciones', 'api', 'http://localhost:8000', 'full')
ON CONFLICT (source_name) DO NOTHING;

-- ============================================================
-- Tablas del data warehouse
-- ============================================================
DROP TABLE IF EXISTS metadata.tables CASCADE;
CREATE TABLE metadata.tables (
    table_id            SERIAL PRIMARY KEY,
    schema_name         TEXT NOT NULL,
    table_name          TEXT NOT NULL,
    display_name        TEXT,
    description         TEXT,
    source_system       TEXT,
    table_type          TEXT DEFAULT 'data',
    is_enabled          BOOLEAN DEFAULT TRUE,
    column_count        INTEGER,
    row_count           BIGINT,
    last_refreshed      TIMESTAMP,
    created_at          TIMESTAMP DEFAULT NOW(),
    updated_at          TIMESTAMP DEFAULT NOW(),
    UNIQUE(schema_name, table_name)
);

INSERT INTO metadata.tables (schema_name, table_name, display_name, description, source_system, table_type) VALUES
('staging', 'scada_readings', 'SCADA Readings', 'Lecturas de sensores SCADA', 'scada', 'staging'),
('staging', 'primavera_activities', 'Primavera Activities', 'Actividades de Primavera P6', 'primavera_p6', 'staging'),
('staging', 'erp_transactions', 'ERP Transactions', 'Transacciones del ERP', 'erp', 'staging'),
('staging', 'maintenance_orders', 'Maintenance Orders', 'Órdenes de mantenimiento', 'maintenance', 'staging'),
('staging', 'hr_records', 'HR Records', 'Registros de recursos humanos', 'hr', 'staging'),
('staging', 'procurement_contracts', 'Procurement Contracts', 'Contratos de adquisiciones', 'procurement', 'staging'),
('raw', 'projects', 'Projects', 'Proyectos', NULL, 'raw'),
('raw', 'costs', 'Costs', 'Costos', NULL, 'raw'),
('raw', 'schedule', 'Schedule', 'Cronograma', NULL, 'raw'),
('raw', 'maintenance', 'Maintenance', 'Mantenimiento', NULL, 'raw'),
('raw', 'risks', 'Risks', 'Riesgos', NULL, 'raw'),
('trusted', 'project', 'Project', 'Proyectos validados', NULL, 'trusted'),
('trusted', 'cost', 'Cost', 'Costos validados', NULL, 'trusted'),
('trusted', 'schedule', 'Schedule', 'Cronograma validado', NULL, 'trusted'),
('curated', 'dim_project', 'Dim Project', 'Dimensión de proyectos', NULL, 'dimension'),
('curated', 'fact_cost', 'Fact Cost', 'Hecho de costos', NULL, 'fact')
ON CONFLICT (schema_name, table_name) DO NOTHING;

-- ============================================================
-- Columnas de cada tabla
-- ============================================================
DROP TABLE IF EXISTS metadata.columns CASCADE;
CREATE TABLE metadata.columns (
    column_id           SERIAL PRIMARY KEY,
    table_id            INTEGER REFERENCES metadata.tables(table_id),
    column_name         TEXT NOT NULL,
    data_type           TEXT NOT NULL,
    is_nullable         BOOLEAN DEFAULT TRUE,
    is_primary_key      BOOLEAN DEFAULT FALSE,
    is_foreign_key      BOOLEAN DEFAULT FALSE,
    foreign_key_table   TEXT,
    foreign_key_column  TEXT,
    description         TEXT,
    business_rule       TEXT,
    created_at          TIMESTAMP DEFAULT NOW()
);

-- ============================================================
-- Configuración ETL
-- ============================================================
DROP TABLE IF EXISTS metadata.etl_configuration CASCADE;
CREATE TABLE metadata.etl_configuration (
    config_id           SERIAL PRIMARY KEY,
    config_key          TEXT UNIQUE NOT NULL,
    config_value        TEXT NOT NULL,
    config_type         TEXT DEFAULT 'string',
    description         TEXT,
    is_active           BOOLEAN DEFAULT TRUE,
    created_at          TIMESTAMP DEFAULT NOW(),
    updated_at          TIMESTAMP DEFAULT NOW()
);

INSERT INTO metadata.etl_configuration (config_key, config_value, description) VALUES
('staging_cleanup_strategy', 'delete_by_source', 'Estrategia de limpieza de staging: delete_by_source o truncate'),
('max_batch_size', '10000', 'Tamaño máximo de lote para inserciones'),
('parallel_ingestion', 'false', 'Permitir ingesta paralela de fuentes'),
('record_hash_algorithm', 'md5', 'Algoritmo para calcular hash de registros'),
('incremental_default_days', '7', 'Días por defecto para sincronización incremental');

-- ============================================================
-- Reglas de negocio
-- ============================================================
DROP TABLE IF EXISTS metadata.business_rules CASCADE;
CREATE TABLE metadata.business_rules (
    rule_id             SERIAL PRIMARY KEY,
    rule_name           TEXT NOT NULL,
    rule_description    TEXT,
    source_table        TEXT,
    target_table        TEXT,
    rule_sql            TEXT,
    severity            TEXT DEFAULT 'ERROR',
    is_enabled          BOOLEAN DEFAULT TRUE,
    created_at          TIMESTAMP DEFAULT NOW()
);

INSERT INTO metadata.business_rules (rule_name, rule_description, source_table, target_table, rule_sql, severity) VALUES
('valid_project_status', 'Project status must be Active, Completed, On Hold, or Cancelled', 'staging.projects', 'trusted.project', 'status IN (''Active'', ''Completed'', ''On Hold'', ''Cancelled'')', 'ERROR'),
('positive_budget', 'Budget must be positive', 'staging.projects', 'trusted.project', 'budget > 0', 'ERROR'),
('valid_probability', 'Probability must be between 0 and 1', 'staging.risks', 'trusted.risk', 'probability BETWEEN 0 AND 1', 'WARNING'),
('valid_severity', 'Severity must be between 1 and 10', 'staging.risks', 'trusted.risk', 'severity BETWEEN 1 AND 10', 'WARNING');

COMMENT ON SCHEMA metadata IS 'Catálogo auto-descriptivo del data warehouse: fuentes, tablas, columnas, configuración ETL y reglas de negocio.';
