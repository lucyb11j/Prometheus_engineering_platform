{% macro calc_earned_value(planned_col, spi_col) -%}
    ROUND((COALESCE({{ planned_col }}, 0) * GREATEST(COALESCE({{ spi_col }}, 1.0), 0))::numeric, 2)
{%- endmacro %}

{% macro calc_cpi(earned_value_col, actual_col) -%}
    CASE
        WHEN COALESCE({{ actual_col }}, 0) > 0
            THEN ROUND((COALESCE({{ earned_value_col }}, 0) / {{ actual_col }})::numeric, 4)
        ELSE 1.0
    END
{%- endmacro %}

{% macro calc_eac(budget_col, cpi_col, actual_col) -%}
    GREATEST(
        COALESCE({{ actual_col }}, 0),
        CASE
            WHEN COALESCE({{ cpi_col }}, 0) > 0.05
                THEN ROUND((COALESCE({{ budget_col }}, 0) / {{ cpi_col }})::numeric, 2)
            ELSE COALESCE({{ actual_col }}, 0)
        END
    )
{%- endmacro %}

{% macro calc_tcpi(budget_col, ev_col, ac_col) -%}
    CASE
        WHEN (COALESCE({{ budget_col }}, 0) - COALESCE({{ ac_col }}, 0)) > 0
            THEN ROUND(((COALESCE({{ budget_col }}, 0) - COALESCE({{ ev_col }}, 0)) / (COALESCE({{ budget_col }}, 0) - COALESCE({{ ac_col }}, 0)))::numeric, 4)
        ELSE NULL
    END
{%- endmacro %}

{% macro calc_budget_remaining_pct(budget_col, actual_col) -%}
    CASE
        WHEN COALESCE({{ budget_col }}, 0) > 0
            THEN ROUND(((({{ budget_col }} - COALESCE({{ actual_col }}, 0)) / {{ budget_col }}) * 100)::numeric, 2)
        ELSE NULL
    END
{%- endmacro %}

{% macro calc_cost_overrun_pct(actual_col, planned_col) -%}
    CASE
        WHEN COALESCE({{ planned_col }}, 0) > 0
            THEN ROUND((((COALESCE({{ actual_col }}, 0) - {{ planned_col }}) / {{ planned_col }}) * 100)::numeric, 2)
        ELSE 0.0
    END
{%- endmacro %}

{% macro classify_project_status(spi_col, cpi_col) -%}
    CASE
        WHEN LEAST(COALESCE({{ spi_col }}, 1.0), COALESCE({{ cpi_col }}, 1.0)) >= 0.95 THEN 'On Track'
        WHEN LEAST(COALESCE({{ spi_col }}, 1.0), COALESCE({{ cpi_col }}, 1.0)) >= 0.85 THEN 'At Risk'
        ELSE 'Critical'
    END
{%- endmacro %}

{% macro classify_spi_status(spi_col) -%}
    CASE
        WHEN COALESCE({{ spi_col }}, 1.0) >= 0.95 THEN 'On Track'
        WHEN COALESCE({{ spi_col }}, 1.0) >= 0.85 THEN 'At Risk'
        ELSE 'Critical'
    END
{%- endmacro %}

