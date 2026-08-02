"""
Project Control Tower — Power BI DAX Measures Generator
Genera scripts para Tabular Editor que crean todas las medidas de golpe.
"""

# ============================================================================
# Estructura: Category -> Measure Name -> (DAX Expression, Description)
# ============================================================================

MEASURES = {
    "Executive": [
        (
            "Total Projects",
            "COUNTROWS(DISTINCT('curated dim_project'[project_id]))",
        ),
        (
            "Active Projects",
            'CALCULATE(COUNTROWS(DISTINCT(\'curated dim_project\'[project_id])), \'curated dim_project\'[status] = "Active")',
        ),
        (
            "Completed Projects",
            'CALCULATE(COUNTROWS(DISTINCT(\'curated dim_project\'[project_id])), \'curated dim_project\'[status] = "Completed")',
        ),
        (
            "Delayed Projects",
            'CALCULATE(COUNTROWS(DISTINCT(\'curated dim_project\'[project_id])), \'curated dim_project\'[status] IN {"Delayed", "On Hold"})',
        ),
        (
            "Total Budget",
            "SUM('curated dim_project'[budget])",
        ),
        (
            "Total Actual Cost",
            "SUM('curated fact_cost'[actual_cost])",
        ),
        (
            "Total Planned Cost",
            "SUM('curated fact_cost'[planned_cost])",
        ),
        (
            "Cost Variance",
            "[Total Budget] - [Total Actual Cost]",
        ),
        (
            "Variance %",
            "DIVIDE([Cost Variance], [Total Budget], 0)",
        ),
    ],
    "Cost": [
        (
            "CPI",
            "DIVIDE(SUM('curated fact_cost'[earned_value]), SUM('curated fact_cost'[actual_cost]), 0)",
        ),
        (
            "Budget Utilization %",
            "DIVIDE([Total Actual Cost], [Total Budget], 0)",
        ),
        (
            "Monthly Cost Trend",
            "CALCULATE(SUM('curated fact_cost'[actual_cost]), DATESMTD('curated dim_date'[full_date]))",
        ),
        (
            "Cumulative Cost",
            "CALCULATE(SUM('curated fact_cost'[actual_cost]), FILTER(ALL('curated dim_date'), 'curated dim_date'[full_date] <= MAX('curated dim_date'[full_date])))",
        ),
    ],
    "Schedule": [
        (
            "SPI",
            "AVERAGE('curated fact_schedule'[spi])",
        ),
        (
            "Completion %",
            "AVERAGE('curated fact_schedule'[actual_progress])",
        ),
        (
            "Schedule Variance",
            "SUM('curated fact_schedule'[schedule_variance])",
        ),
        (
            "Avg SPI",
            "AVERAGE('curated fact_schedule'[spi])",
        ),
        (
            "On Time Projects",
            'CALCULATE(COUNTROWS(DISTINCT(\'curated v_project_dashboard\'[project_id])), \'curated v_project_dashboard\'[performance_status] = "On Track")',
        ),
        (
            "Critical Projects",
            'CALCULATE(COUNTROWS(DISTINCT(\'curated v_project_dashboard\'[project_id])), \'curated v_project_dashboard\'[performance_status] = "Critical")',
        ),
        (
            "At Risk Projects",
            'CALCULATE(COUNTROWS(DISTINCT(\'curated v_project_dashboard\'[project_id])), \'curated v_project_dashboard\'[performance_status] = "At Risk")',
        ),
    ],
    "Risk": [
        (
            "High Risks",
            'CALCULATE(COUNTROWS(\'curated dim_risk\'), \'curated dim_risk\'[risk_level] = "High")',
        ),
        (
            "Total Risks",
            "COUNTROWS('curated fact_risk')",
        ),
        (
            "Critical Risks",
            'CALCULATE(COUNTROWS(\'curated fact_risk\'), \'curated v_risk_dashboard\'[computed_risk_level] = "Critical")',
        ),
        (
            "Avg Risk Score",
            "AVERAGE('curated fact_risk'[risk_score])",
        ),
        (
            "Total Impact Cost",
            "SUM('curated fact_risk'[impact_cost])",
        ),
    ],
    "Workforce": [
        (
            "Total Employees",
            "DISTINCTCOUNT('curated fact_workforce'[employee_key])",
        ),
        (
            "Total Hours Worked",
            "SUM('curated fact_workforce'[hours_worked])",
        ),
        (
            "Avg Hours Per Employee",
            "DIVIDE([Total Hours Worked], [Total Employees], 0)",
        ),
        (
            "Total Overtime",
            "SUM('curated fact_workforce'[overtime_hours])",
        ),
        (
            "Overtime %",
            "DIVIDE([Total Overtime], [Total Hours Worked], 0)",
        ),
        (
            "Avg Productivity",
            "AVERAGE('curated fact_workforce'[productivity_score])",
        ),
        (
            "Attendance Rate",
            "DIVIDE(CALCULATE(COUNTROWS('curated fact_workforce'), 'curated fact_workforce'[attendance_flag] = TRUE()), COUNTROWS('curated fact_workforce'), 0)",
        ),
    ],
    "Maintenance": [
        (
            "Avg Availability",
            "AVERAGE('curated fact_maintenance'[availability_pct])",
        ),
        (
            "Total Downtime",
            "SUM('curated fact_maintenance'[downtime_hours])",
        ),
        (
            "Total Maintenance Cost",
            "SUM('curated fact_maintenance'[maintenance_cost])",
        ),
        (
            "Preventive Count",
            'CALCULATE(COUNTROWS(\'curated fact_maintenance\'), \'curated fact_maintenance\'[maintenance_type] = "Preventive")',
        ),
        (
            "Corrective Count",
            'CALCULATE(COUNTROWS(\'curated fact_maintenance\'), \'curated fact_maintenance\'[maintenance_type] = "Corrective")',
        ),
        (
            "MTBF",
            "DIVIDE(SUM('curated fact_maintenance'[running_hours]), COUNTROWS('curated fact_maintenance'), 0)",
        ),
        (
            "MTTR",
            "DIVIDE(SUM('curated fact_maintenance'[downtime_hours]), COUNTROWS('curated fact_maintenance'), 0)",
        ),
    ],
}


def generate_tabular_editor_script():
    lines = []
    lines.append("// ============================================")
    lines.append("// Project Control Tower — All DAX Measures")
    lines.append("// Paste this in Tabular Editor > Script Editor")
    lines.append("// ============================================")
    lines.append("")

    for category, measures in MEASURES.items():
        lines.append(f"// --- {category} ---")
        for name, expression in measures:
            # Escape for C# string: single quotes -> '', double quotes -> \"
            expr_escaped = expression.replace("'", "''").replace('"', '\\"')
            lines.append(f'Measures.Add("{name}", "{expr_escaped}");')
        lines.append("")

    return "\n".join(lines)


def generate_power_shell_script():
    """Alternative: generates a TMSL script."""
    lines = []
    lines.append("// ============================================")
    lines.append("// TMSL Script — Paste in Tabular Editor")
    lines.append("// ============================================")
    lines.append("")

    for category, measures in MEASURES.items():
        lines.append(f"// --- {category} ---")
        for name, expression in measures:
            lines.append(f"// {name}")
            lines.append(f"// {expression}")
            lines.append("")
        lines.append("")

    return "\n".join(lines)


def generate_dax_reference():
    lines = []
    lines.append("# Power BI DAX Measures — Copy/Paste Reference")
    lines.append("")

    for category, measures in MEASURES.items():
        lines.append(f"## {category}")
        lines.append("")
        for i, (name, expression) in enumerate(measures, 1):
            lines.append(f"**{name}:**")
            lines.append(f"```")
            lines.append(f"{name} = {expression}")
            lines.append(f"```")
            lines.append("")
        lines.append("---")
        lines.append("")

    return "\n".join(lines)


def print_summary():
    print("=" * 50)
    print("PROJECT CONTROL TOWER — DAX MEASURES")
    print("=" * 50)

    total = 0
    for category, measures in MEASURES.items():
        print(f"\n  {category}: {len(measures)} measures")
        for name, _ in measures:
            print(f"    - {name}")
        total += len(measures)

    print(f"\n{'=' * 50}")
    print(f"  TOTAL: {total} measures")
    print(f"{'=' * 50}")


if __name__ == "__main__":
    print_summary()

    # Generate Tabular Editor script
    te_script = generate_tabular_editor_script()
    with open("tabular_editor_script.cs", "w", encoding="utf-8") as f:
        f.write(te_script)

    # Generate DAX reference
    dax_ref = generate_dax_reference()
    with open("dax_measures_final.md", "w", encoding="utf-8") as f:
        f.write(dax_ref)

    print("\nArchivos generados:")
    print("  1. tabular_editor_script.cs  -> Pegar en Tabular Editor")
    print("  2. dax_measures_final.md     -> Referencia DAX")
