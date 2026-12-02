{{ config(materialized='table', post_hook="{{ refresh_curated_project_views() }}") }}

WITH project_base AS (
    SELECT
        dp.project_key,
        dp.project_id,
        dp.project_name,
        dp.project_type,
        dp.status,
        dp.budget,
        dp.start_date,
        dp.planned_end_date,
        dl.city AS location_city,
        dl.country AS location_country
    FROM {{ ref('stg_project') }} dp
    LEFT JOIN {{ ref('stg_location') }} dl ON dp.location_key = dl.location_key
),

cost_agg AS (
    SELECT
        project_key,
        SUM(planned_cost) AS total_planned_cost,
        SUM(actual_cost) AS total_actual_cost,
        SUM(cost_variance) AS total_cost_variance,
        MAX(forecast_cost) AS latest_forecast_cost
    FROM {{ ref('stg_cost') }}
    GROUP BY project_key
),

-- Cada fila de fact_schedule representa una actividad WBS del proyecto (Primavera P6),
-- por lo que el avance físico consolidado del proyecto es el avance promedio de sus actividades
-- y SPI = SUM(actual_progress) / SUM(planned_progress), garantizando EV = PV * SPI.
schedule_agg AS (
    SELECT
        project_key,
        ROUND(SUM(actual_progress) / NULLIF(SUM(planned_progress), 0), 4) AS avg_spi,
        MIN(spi) AS min_spi,
        SUM(schedule_variance) AS total_schedule_variance,
        ROUND(AVG(actual_progress)::numeric, 2) AS latest_actual_progress,
        ROUND(AVG(planned_progress)::numeric, 2) AS latest_planned_progress
    FROM {{ ref('stg_schedule') }}
    GROUP BY project_key
),

risk_agg AS (
    SELECT
        project_key,
        COUNT(*) AS risk_count,
        MAX(risk_score) AS max_risk_score,
        AVG(risk_score) AS avg_risk_score,
        SUM(impact_cost) AS total_risk_impact_cost
    FROM {{ ref('stg_risk_fact') }}
    GROUP BY project_key
),

workforce_agg AS (
    SELECT
        project_key,
        COUNT(DISTINCT employee_key) AS employee_count,
        SUM(hours_worked) AS total_hours_worked,
        AVG(productivity_score) AS avg_productivity
    FROM {{ ref('stg_workforce') }}
    GROUP BY project_key
),

evm_base AS (
    SELECT
        pb.*,
        COALESCE(ca.total_planned_cost, 0) AS total_planned_cost,
        COALESCE(ca.total_actual_cost, 0) AS total_actual_cost,
        COALESCE(ca.total_cost_variance, 0) AS total_cost_variance,
        ca.latest_forecast_cost,
        COALESCE(sa.avg_spi, 1.0) AS avg_spi,
        COALESCE(sa.min_spi, 1.0) AS min_spi,
        COALESCE(sa.total_schedule_variance, 0) AS total_schedule_variance,
        COALESCE(sa.latest_actual_progress, 0) AS latest_actual_progress,
        COALESCE(sa.latest_planned_progress, 0) AS latest_planned_progress,
        COALESCE(ra.risk_count, 0) AS risk_count,
        ra.max_risk_score,
        ra.avg_risk_score,
        COALESCE(ra.total_risk_impact_cost, 0) AS total_risk_impact_cost,
        COALESCE(wa.employee_count, 0) AS employee_count,
        COALESCE(wa.total_hours_worked, 0) AS total_hours_worked,
        wa.avg_productivity,
        {{ calc_earned_value('ca.total_planned_cost', 'sa.avg_spi') }} AS earned_value
    FROM project_base pb
    LEFT JOIN cost_agg ca ON pb.project_key = ca.project_key
    LEFT JOIN schedule_agg sa ON pb.project_key = sa.project_key
    LEFT JOIN risk_agg ra ON pb.project_key = ra.project_key
    LEFT JOIN workforce_agg wa ON pb.project_key = wa.project_key
),

evm_indices AS (
    SELECT
        eb.*,
        ROUND((eb.earned_value - eb.total_actual_cost)::numeric, 2) AS cost_variance_evm,
        {{ calc_cpi('eb.earned_value', 'eb.total_actual_cost') }} AS cpi
    FROM evm_base eb
)

SELECT
    ei.*,
    {{ calc_eac('ei.budget', 'ei.cpi', 'ei.total_actual_cost') }} AS eac,
    GREATEST(ROUND(({{ calc_eac('ei.budget', 'ei.cpi', 'ei.total_actual_cost') }} - ei.total_actual_cost)::numeric, 2), 0) AS etc,
    ROUND((ei.budget - {{ calc_eac('ei.budget', 'ei.cpi', 'ei.total_actual_cost') }})::numeric, 2) AS vac,
    {{ calc_tcpi('ei.budget', 'ei.earned_value', 'ei.total_actual_cost') }} AS tcpi,
    CASE WHEN COALESCE(ei.budget, 0) > 0
        THEN ROUND(((ei.total_actual_cost / ei.budget) * 100)::numeric, 2)
        ELSE 0.0
    END AS budget_utilization_pct,
    {{ classify_project_status('ei.avg_spi', 'ei.cpi') }} AS performance_status,
    {{ calc_budget_remaining_pct('ei.budget', 'ei.total_actual_cost') }} AS budget_remaining_pct,
    {{ calc_cost_overrun_pct('ei.total_actual_cost', 'ei.total_planned_cost') }} AS cost_overrun_pct
FROM evm_indices ei
