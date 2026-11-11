SELECT
    project_key,
    project_id,
    budget,
    total_actual_cost
FROM {{ ref('mart_project_performance') }}
WHERE budget <= 0
   OR total_actual_cost < 0

