{% snapshot snap_equipment_status %}

{{
    config(
        target_schema='curated',
        unique_key='equipment_id',
        strategy='check',
        check_cols=['status', 'equipment_type', 'equipment_name']
    )
}}

SELECT
    equipment_id,
    equipment_name,
    equipment_type,
    manufacturer,
    status
FROM {{ source('curated', 'dim_equipment') }}
WHERE is_current = TRUE

{% endsnapshot %}

