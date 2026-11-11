SELECT
    project_key,
    project_id,
    total_planned_cost,
    total_actual_cost,
    total_cost_variance
FROM {{ ref('mart_project_performance') }}
WHERE ABS(total_cost_variance - (total_actual_cost - total_planned_cost)) > 0.05

