SELECT
    total_projects,
    active_projects,
    completed_projects
FROM {{ ref('mart_executive_dashboard') }}
WHERE total_projects < active_projects
   OR total_projects < completed_projects
   OR total_budget < 0

