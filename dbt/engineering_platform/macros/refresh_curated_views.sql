{% macro refresh_curated_project_views() %}
CREATE OR REPLACE VIEW curated.v_project_dashboard AS
SELECT
    mp.project_key,
    mp.project_id,
    mp.project_name,
    mp.project_type,
    mp.status,
    mp.budget,
    mp.total_planned_cost,
    mp.total_actual_cost,
    mp.total_cost_variance,
    mp.avg_spi,
    mp.latest_actual_progress,
    mp.latest_planned_progress,
    mp.performance_status,
    mp.earned_value,
    mp.cost_variance_evm,
    mp.cpi,
    mp.eac,
    mp.etc,
    mp.vac,
    mp.tcpi,
    mp.budget_utilization_pct,
    mp.location_city,
    mp.location_country,
    mp.start_date,
    mp.planned_end_date
FROM curated.mart_project_performance mp;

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
{% endmacro %}
