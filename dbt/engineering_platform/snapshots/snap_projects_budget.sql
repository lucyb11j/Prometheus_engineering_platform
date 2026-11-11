{% snapshot snap_projects_budget %}

{{
    config(
        target_schema='curated',
        unique_key='project_id',
        strategy='check',
        check_cols=['status', 'budget', 'location_key', 'planned_end_date']
    )
}}

SELECT
    project_id,
    project_name,
    project_type,
    status,
    budget,
    location_key,
    start_date,
    planned_end_date
FROM {{ source('curated', 'dim_project') }}
WHERE is_current = TRUE

{% endsnapshot %}

