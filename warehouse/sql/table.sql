-- ============================================================================
-- ANALYTICAL VIEWS — curated schema (Alineado a PMI/PMBOK EVM v2)
-- Prometheus Analytics Platform (PAP)
-- ============================================================================

CREATE OR REPLACE VIEW curated.v_project_dashboard AS
WITH cost_agg AS (
    SELECT
        project_key,
        SUM(planned_cost) AS total_planned_cost,
        SUM(actual_cost) AS total_actual_cost,
        SUM(cost_variance) AS total_cost_variance
    FROM curated.fact_cost
    GROUP BY project_key
),
-- En fact_schedule cada fila corresponde a una actividad WBS de Primavera P6.
-- El avance fisico consolidado es el promedio de actividades WBS y EV = PV * SPI (identidad PMI).
sched_agg AS (
    SELECT
        project_key,
        ROUND(SUM(actual_progress) / NULLIF(SUM(planned_progress), 0), 4) AS avg_spi,
        ROUND(AVG(actual_progress)::numeric, 2) AS latest_actual_progress,
        ROUND(AVG(planned_progress)::numeric, 2) AS latest_planned_progress
    FROM curated.fact_schedule
    GROUP BY project_key
),
evm_base AS (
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
        dl.country AS location_country,
        COALESCE(ca.total_planned_cost, 0) AS total_planned_cost,
        COALESCE(ca.total_actual_cost, 0) AS total_actual_cost,
        COALESCE(ca.total_cost_variance, 0) AS total_cost_variance,
        COALESCE(sa.avg_spi, 1.0) AS avg_spi,
        COALESCE(sa.latest_actual_progress, 0) AS latest_actual_progress,
        COALESCE(sa.latest_planned_progress, 0) AS latest_planned_progress,
        ROUND((COALESCE(ca.total_planned_cost, 0) * GREATEST(COALESCE(sa.avg_spi, 1.0), 0))::numeric, 2) AS earned_value
    FROM curated.dim_project dp
    LEFT JOIN curated.dim_location dl ON dl.location_key = dp.location_key
    LEFT JOIN cost_agg ca ON ca.project_key = dp.project_key
    LEFT JOIN sched_agg sa ON sa.project_key = dp.project_key
    WHERE dp.is_current = TRUE
),
evm_calc AS (
    SELECT
        eb.*,
        ROUND((eb.earned_value - eb.total_actual_cost)::numeric, 2) AS cost_variance_evm,
        CASE
            WHEN eb.total_actual_cost > 0 THEN ROUND((eb.earned_value / eb.total_actual_cost)::numeric, 4)
            ELSE 1.0
        END AS cpi
    FROM evm_base eb
)
SELECT
    ec.project_key,
    ec.project_id,
    ec.project_name,
    ec.project_type,
    ec.status,
    ec.budget,
    ec.total_planned_cost,
    ec.total_actual_cost,
    ec.total_cost_variance,
    ec.avg_spi,
    ec.latest_actual_progress,
    ec.latest_planned_progress,
    CASE
        WHEN LEAST(COALESCE(ec.avg_spi, 1.0), COALESCE(ec.cpi, 1.0)) >= 0.95 THEN 'On Track'
        WHEN LEAST(COALESCE(ec.avg_spi, 1.0), COALESCE(ec.cpi, 1.0)) >= 0.85 THEN 'At Risk'
        ELSE 'Critical'
    END AS performance_status,
    ec.earned_value,
    ec.cost_variance_evm,
    ec.cpi,
    GREATEST(
        ec.total_actual_cost,
        CASE
            WHEN ec.cpi > 0.05 THEN ROUND((ec.budget / ec.cpi)::numeric, 2)
            ELSE ec.total_actual_cost
        END
    ) AS eac,
    GREATEST(
        ROUND((
            GREATEST(
                ec.total_actual_cost,
                CASE WHEN ec.cpi > 0.05 THEN ec.budget / ec.cpi ELSE ec.total_actual_cost END
            ) - ec.total_actual_cost
        )::numeric, 2),
        0
    ) AS etc,
    ROUND((
        ec.budget - GREATEST(
            ec.total_actual_cost,
            CASE WHEN ec.cpi > 0.05 THEN ec.budget / ec.cpi ELSE ec.total_actual_cost END
        )
    )::numeric, 2) AS vac,
    CASE
        WHEN (ec.budget - ec.total_actual_cost) > 0
            THEN ROUND(((ec.budget - ec.earned_value) / (ec.budget - ec.total_actual_cost))::numeric, 4)
        ELSE NULL
    END AS tcpi,
    CASE
        WHEN ec.budget > 0 THEN ROUND(((ec.total_actual_cost / ec.budget) * 100)::numeric, 2)
        ELSE 0.0
    END AS budget_utilization_pct,
    ec.location_city,
    ec.location_country,
    ec.start_date,
    ec.planned_end_date
FROM evm_calc ec;

CREATE OR REPLACE VIEW curated.v_risk_dashboard AS
SELECT
    fr.risk_event_key,
    fr.date_key,
    fr.project_key,
    dp.project_id,
    dp.project_name,
    fr.risk_key,
    dr.risk_id,
    dr.risk_name,
    dr.risk_category,
    fr.probability,
    fr.severity_score,
    fr.impact_cost,
    fr.impact_days,
    fr.risk_score,
    CASE
        WHEN fr.risk_score >= 7 THEN 'Critical'
        WHEN fr.risk_score >= 4 THEN 'High'
        WHEN fr.risk_score >= 2 THEN 'Medium'
        ELSE 'Low'
    END AS computed_risk_level
FROM curated.fact_risk fr
JOIN curated.dim_project dp ON dp.project_key = fr.project_key AND dp.is_current = TRUE
JOIN curated.dim_risk dr ON dr.risk_key = fr.risk_key;

CREATE OR REPLACE VIEW curated.v_cost_dashboard AS
SELECT
    fc.cost_key,
    fc.date_key,
    dd.full_date,
    dd.year,
    dd.month,
    dd.month_name,
    dp.project_id,
    dp.project_name,
    dp.project_type,
    dv.vendor_id,
    dv.vendor_name,
    dv.category AS vendor_category,
    fc.planned_cost,
    fc.actual_cost,
    fc.cost_variance,
    fc.forecast_cost
FROM curated.fact_cost fc
JOIN curated.dim_date dd ON dd.date_key = fc.date_key
JOIN curated.dim_project dp ON dp.project_key = fc.project_key AND dp.is_current = TRUE
LEFT JOIN curated.dim_vendor dv ON dv.vendor_key = fc.vendor_key;

CREATE OR REPLACE VIEW curated.v_workforce_dashboard AS
SELECT
    fw.workforce_key,
    fw.date_key,
    dd.full_date,
    dd.year,
    dd.month,
    de.employee_id,
    de.full_name,
    de.department,
    de.role,
    dp.project_id,
    dp.project_name,
    fw.hours_worked,
    fw.productivity_score,
    de.salary
FROM curated.fact_workforce fw
JOIN curated.dim_date dd ON dd.date_key = fw.date_key
JOIN curated.dim_employee de ON de.employee_key = fw.employee_key AND de.is_current = TRUE
JOIN curated.dim_project dp ON dp.project_key = fw.project_key AND dp.is_current = TRUE;

CREATE OR REPLACE VIEW curated.v_maintenance_dashboard AS
SELECT
    fm.maintenance_key,
    fm.date_key,
    dd.full_date,
    dd.year,
    dd.month,
    de.equipment_id,
    de.equipment_name,
    de.equipment_type,
    de.manufacturer,
    de.status AS equipment_status,
    fm.maintenance_type,
    fm.downtime_hours,
    fm.maintenance_cost
FROM curated.fact_maintenance fm
JOIN curated.dim_date dd ON dd.date_key = fm.date_key
JOIN curated.dim_equipment de ON de.equipment_key = fm.equipment_key AND de.is_current = TRUE;

CREATE OR REPLACE VIEW curated.v_executive_summary AS
WITH proj AS (
    SELECT
        COUNT(DISTINCT project_id) AS total_projects,
        COUNT(DISTINCT CASE WHEN status = 'Active' THEN project_id END) AS active_projects,
        COALESCE(SUM(budget), 0) AS total_budget,
        COALESCE(SUM(total_actual_cost), 0) AS total_actual_cost,
        COALESCE(SUM(total_planned_cost), 0) AS total_planned_cost,
        COALESCE(SUM(earned_value), 0) AS total_earned_value,
        COALESCE(SUM(eac), 0) AS total_eac,
        COALESCE(SUM(etc), 0) AS total_etc
    FROM curated.v_project_dashboard
)
SELECT
    CURRENT_DATE AS snapshot_date,
    p.total_projects,
    p.active_projects,
    p.total_budget,
    p.total_actual_cost,
    p.total_planned_cost,
    (SELECT COALESCE(ROUND(SUM(actual_progress) / NULLIF(SUM(planned_progress), 0), 4), 1.0) FROM curated.fact_schedule) AS avg_spi,
    (SELECT COALESCE(AVG(risk_score), 0) FROM curated.fact_risk) AS avg_risk_score,
    (SELECT COALESCE(SUM(hours_worked), 0) FROM curated.fact_workforce) AS total_hours_worked,
    (SELECT COALESCE(SUM(maintenance_cost), 0) FROM curated.fact_maintenance) AS total_maintenance_cost,
    p.total_earned_value,
    CASE WHEN p.total_actual_cost > 0 THEN ROUND((p.total_earned_value / p.total_actual_cost)::numeric, 4) ELSE 1.0 END AS avg_cpi,
    ROUND((p.total_earned_value - p.total_actual_cost)::numeric, 2) AS total_cost_variance_evm,
    ROUND(p.total_eac::numeric, 2) AS total_eac,
    ROUND(p.total_etc::numeric, 2) AS total_etc,
    ROUND((p.total_budget - p.total_eac)::numeric, 2) AS total_vac,
    CASE
        WHEN (p.total_budget - p.total_actual_cost) > 0
            THEN ROUND(((p.total_budget - p.total_earned_value) / (p.total_budget - p.total_actual_cost))::numeric, 4)
        ELSE NULL
    END AS global_tcpi,
    CASE
        WHEN p.total_budget > 0 THEN ROUND(((p.total_actual_cost / p.total_budget) * 100)::numeric, 2)
        ELSE 0.0
    END AS budget_utilization_pct
FROM proj p;

-- Vistas curadas SCADA para cumplimiento estricto de arquitectura Medallion (ML/API -> curated)
CREATE OR REPLACE VIEW curated.v_scada_readings AS
SELECT
    fsr.scada_reading_key AS reading_id,
    de.equipment_key,
    de.equipment_id,
    de.equipment_name,
    de.equipment_type,
    ds.sensor_key,
    ds.sensor_type,
    fsr.reading_value,
    COALESCE(ds.unit, '') AS unit,
    fsr.reading_timestamp,
    COALESCE(fsr.quality_flag, TRUE) AS quality_flag,
    COALESCE(de.manufacturer, 'Field Asset') AS location
FROM curated.fact_scada_readings fsr
JOIN curated.dim_equipment de ON de.equipment_key = fsr.equipment_key AND de.is_current = TRUE
JOIN curated.dim_sensor ds ON ds.sensor_key = fsr.sensor_key
WHERE fsr.reading_value IS NOT NULL;

CREATE OR REPLACE VIEW curated.v_scada_alerts AS
SELECT DISTINCT ON (sa.alert_id)
    sa.alert_id,
    de.equipment_key,
    de.equipment_id,
    de.equipment_name,
    sa.sensor_type,
    sa.alert_type,
    sa.threshold,
    sa.current_value,
    COALESCE(sa.unit, '') AS unit,
    CASE
        WHEN LOWER(COALESCE(sa.severity, '')) IN ('critical', 'high', 'medium', 'low')
            THEN INITCAP(LOWER(sa.severity))
        ELSE 'Medium'
    END AS severity,
    sa.alert_timestamp
FROM raw.scada_alerts sa
JOIN curated.dim_equipment de ON de.equipment_id = sa.equipment_id AND de.is_current = TRUE
WHERE sa.alert_id IS NOT NULL
ORDER BY sa.alert_id, sa.alert_timestamp DESC;

