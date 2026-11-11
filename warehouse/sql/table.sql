-- ============================================================================
-- ANALYTICAL VIEWS — curated schema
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
sched_agg AS (
    SELECT
        project_key,
        ROUND(SUM(actual_progress) / NULLIF(SUM(planned_progress), 0), 4) AS avg_spi,
        ROUND(AVG(actual_progress), 2) AS latest_actual_progress,
        ROUND(AVG(planned_progress), 2) AS latest_planned_progress
    FROM curated.fact_schedule
    GROUP BY project_key
)
SELECT
    dp.project_key,
    dp.project_id,
    dp.project_name,
    dp.project_type,
    dp.status,
    dp.budget,
    COALESCE(ca.total_planned_cost, 0) AS total_planned_cost,
    COALESCE(ca.total_actual_cost, 0) AS total_actual_cost,
    COALESCE(ca.total_cost_variance, 0) AS total_cost_variance,
    COALESCE(sa.avg_spi, 1.0) AS avg_spi,
    COALESCE(sa.latest_actual_progress, 0) AS latest_actual_progress,
    COALESCE(sa.latest_planned_progress, 0) AS latest_planned_progress,
    CASE
        WHEN COALESCE(sa.avg_spi, 1.0) >= 0.95 THEN 'On Track'
        WHEN COALESCE(sa.avg_spi, 1.0) >= 0.85 THEN 'At Risk'
        ELSE 'Critical'
    END AS performance_status
FROM curated.dim_project dp
LEFT JOIN cost_agg ca ON ca.project_key = dp.project_key
LEFT JOIN sched_agg sa ON sa.project_key = dp.project_key
WHERE dp.is_current = TRUE;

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
    fw.productivity_score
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
SELECT
    CURRENT_DATE AS snapshot_date,
    (SELECT COUNT(DISTINCT project_id) FROM curated.dim_project WHERE is_current = TRUE) AS total_projects,
    (SELECT COUNT(DISTINCT project_id) FROM curated.dim_project WHERE is_current = TRUE AND status = 'Active') AS active_projects,
    (SELECT COALESCE(SUM(budget), 0) FROM curated.dim_project WHERE is_current = TRUE) AS total_budget,
    (SELECT COALESCE(SUM(actual_cost), 0) FROM curated.fact_cost) AS total_actual_cost,
    (SELECT COALESCE(SUM(planned_cost), 0) FROM curated.fact_cost) AS total_planned_cost,
    (SELECT COALESCE(ROUND(SUM(actual_progress) / NULLIF(SUM(planned_progress), 0), 4), 1.0) FROM curated.fact_schedule) AS avg_spi,
    (SELECT COALESCE(AVG(risk_score), 0) FROM curated.fact_risk) AS avg_risk_score,
    (SELECT COALESCE(SUM(hours_worked), 0) FROM curated.fact_workforce) AS total_hours_worked,
    (SELECT COALESCE(SUM(maintenance_cost), 0) FROM curated.fact_maintenance) AS total_maintenance_cost;

