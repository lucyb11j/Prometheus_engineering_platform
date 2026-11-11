{% macro calc_cpi(planned_col, actual_col) -%}
    CASE
        WHEN COALESCE({{ actual_col }}, 0) > 0
            THEN ROUND((COALESCE({{ planned_col }}, 0) / {{ actual_col }})::numeric, 4)
        ELSE 1.0
    END
{%- endmacro %}

{% macro calc_budget_remaining_pct(budget_col, actual_col) -%}
    CASE
        WHEN COALESCE({{ budget_col }}, 0) > 0
            THEN (({{ budget_col }} - COALESCE({{ actual_col }}, 0)) / {{ budget_col }}) * 100
        ELSE NULL
    END
{%- endmacro %}

{% macro calc_cost_overrun_pct(actual_col, planned_col) -%}
    CASE
        WHEN COALESCE({{ planned_col }}, 0) > 0
            THEN (COALESCE({{ actual_col }}, 0) / {{ planned_col }}) * 100
        ELSE NULL
    END
{%- endmacro %}

{% macro classify_spi_status(spi_col) -%}
    CASE
        WHEN COALESCE({{ spi_col }}, 1.0) >= 0.95 THEN 'On Track'
        WHEN COALESCE({{ spi_col }}, 1.0) >= 0.85 THEN 'At Risk'
        ELSE 'Critical'
    END
{%- endmacro %}

