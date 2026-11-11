{{ config(materialized='table') }}

WITH maintenance_base AS (
    SELECT
        fm.date_key,
        dd.year,
        dd.month,
        dd.month_name,
        fm.equipment_key,
        de.equipment_id,
        de.equipment_name,
        de.equipment_type,
        de.equipment_status,
        fm.maintenance_type,
        fm.downtime_hours,
        fm.maintenance_cost,
        de.manufacturer
    FROM {{ ref('stg_maintenance') }} fm
    INNER JOIN {{ ref('stg_date') }} dd ON fm.date_key = dd.date_key
    INNER JOIN {{ ref('stg_equipment') }} de ON fm.equipment_key = de.equipment_key
),

equipment_summary AS (
    SELECT
        equipment_key,
        equipment_id,
        equipment_name,
        equipment_type,
        manufacturer,
        COUNT(*) AS maintenance_events,
        SUM(downtime_hours) AS total_downtime,
        AVG(downtime_hours) AS avg_downtime_per_event,
        SUM(maintenance_cost) AS total_maintenance_cost,
        AVG(maintenance_cost) AS avg_cost_per_event,
        SUM(CASE WHEN maintenance_type = 'Emergency' THEN 1 ELSE 0 END) AS emergency_count,
        SUM(CASE WHEN maintenance_type = 'Preventive' THEN 1 ELSE 0 END) AS preventive_count
    FROM maintenance_base
    GROUP BY equipment_key, equipment_id, equipment_name, equipment_type, manufacturer
),

monthly_trend AS (
    SELECT
        year,
        month,
        month_name,
        COUNT(*) AS event_count,
        SUM(downtime_hours) AS total_downtime_hours,
        SUM(maintenance_cost) AS total_cost,
        COUNT(DISTINCT equipment_key) AS equipment_affected
    FROM maintenance_base
    GROUP BY year, month, month_name
),

maintenance_type_summary AS (
    SELECT
        maintenance_type,
        COUNT(*) AS event_count,
        SUM(downtime_hours) AS total_downtime,
        SUM(maintenance_cost) AS total_cost,
        AVG(downtime_hours) AS avg_downtime,
        AVG(maintenance_cost) AS avg_cost
    FROM maintenance_base
    GROUP BY maintenance_type
)

SELECT
    'equipment' AS dimension_type,
    es.equipment_key::bigint AS dimension_key,
    es.equipment_id::text AS dimension_id,
    es.equipment_name::text AS dimension_name,
    es.equipment_type::text AS dimension_category,
    es.manufacturer::text AS manufacturer,
    es.maintenance_events::bigint AS maintenance_events,
    es.total_downtime::numeric AS total_downtime,
    es.avg_downtime_per_event::numeric AS avg_downtime_per_event,
    es.total_maintenance_cost::numeric AS total_maintenance_cost,
    es.avg_cost_per_event::numeric AS avg_cost_per_event,
    es.emergency_count::bigint AS emergency_count,
    es.preventive_count::bigint AS preventive_count,
    NULL::smallint AS year,
    NULL::smallint AS month,
    NULL::text AS month_name
FROM equipment_summary es

UNION ALL

SELECT
    'monthly' AS dimension_type,
    NULL::bigint AS dimension_key,
    NULL::text AS dimension_id,
    NULL::text AS dimension_name,
    NULL::text AS dimension_category,
    NULL::text AS manufacturer,
    mt.event_count::bigint AS maintenance_events,
    mt.total_downtime_hours::numeric AS total_downtime,
    NULL::numeric AS avg_downtime_per_event,
    mt.total_cost::numeric AS total_maintenance_cost,
    NULL::numeric AS avg_cost_per_event,
    NULL::bigint AS emergency_count,
    NULL::bigint AS preventive_count,
    mt.year::smallint AS year,
    mt.month::smallint AS month,
    mt.month_name::text AS month_name
FROM monthly_trend mt

UNION ALL

SELECT
    'maintenance_type' AS dimension_type,
    NULL::bigint AS dimension_key,
    NULL::text AS dimension_id,
    mts.maintenance_type::text AS dimension_name,
    NULL::text AS dimension_category,
    NULL::text AS manufacturer,
    mts.event_count::bigint AS maintenance_events,
    mts.total_downtime::numeric AS total_downtime,
    mts.avg_downtime::numeric AS avg_downtime_per_event,
    mts.total_cost::numeric AS total_maintenance_cost,
    mts.avg_cost::numeric AS avg_cost_per_event,
    NULL::bigint AS emergency_count,
    NULL::bigint AS preventive_count,
    NULL::smallint AS year,
    NULL::smallint AS month,
    NULL::text AS month_name
FROM maintenance_type_summary mts
