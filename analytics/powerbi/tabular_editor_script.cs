// ============================================
// Project Control Tower — All DAX Measures
// Paste this in Tabular Editor > Script Editor
// ============================================

// --- Executive ---
Measures.Add("Total Projects", "COUNTROWS(DISTINCT(''curated dim_project''[project_id]))");
Measures.Add("Active Projects", "CALCULATE(COUNTROWS(DISTINCT(''curated dim_project''[project_id])), ''curated dim_project''[status] = \"Active\")");
Measures.Add("Completed Projects", "CALCULATE(COUNTROWS(DISTINCT(''curated dim_project''[project_id])), ''curated dim_project''[status] = \"Completed\")");
Measures.Add("Delayed Projects", "CALCULATE(COUNTROWS(DISTINCT(''curated dim_project''[project_id])), ''curated dim_project''[status] IN {\"Delayed\", \"On Hold\"})");
Measures.Add("Total Budget", "SUM(''curated dim_project''[budget])");
Measures.Add("Total Actual Cost", "SUM(''curated fact_cost''[actual_cost])");
Measures.Add("Total Planned Cost", "SUM(''curated fact_cost''[planned_cost])");
Measures.Add("Cost Variance", "[Total Budget] - [Total Actual Cost]");
Measures.Add("Variance %", "DIVIDE([Cost Variance], [Total Budget], 0)");

// --- Cost ---
Measures.Add("CPI", "DIVIDE(SUM(''curated fact_cost''[earned_value]), SUM(''curated fact_cost''[actual_cost]), 0)");
Measures.Add("Budget Utilization %", "DIVIDE([Total Actual Cost], [Total Budget], 0)");
Measures.Add("Monthly Cost Trend", "CALCULATE(SUM(''curated fact_cost''[actual_cost]), DATESMTD(''curated dim_date''[full_date]))");
Measures.Add("Cumulative Cost", "CALCULATE(SUM(''curated fact_cost''[actual_cost]), FILTER(ALL(''curated dim_date''), ''curated dim_date''[full_date] <= MAX(''curated dim_date''[full_date])))");

// --- Schedule ---
Measures.Add("SPI", "AVERAGE(''curated fact_schedule''[spi])");
Measures.Add("Completion %", "AVERAGE(''curated fact_schedule''[actual_progress])");
Measures.Add("Schedule Variance", "SUM(''curated fact_schedule''[schedule_variance])");
Measures.Add("Avg SPI", "AVERAGE(''curated fact_schedule''[spi])");
Measures.Add("On Time Projects", "CALCULATE(COUNTROWS(DISTINCT(''curated v_project_dashboard''[project_id])), ''curated v_project_dashboard''[performance_status] = \"On Track\")");
Measures.Add("Critical Projects", "CALCULATE(COUNTROWS(DISTINCT(''curated v_project_dashboard''[project_id])), ''curated v_project_dashboard''[performance_status] = \"Critical\")");
Measures.Add("At Risk Projects", "CALCULATE(COUNTROWS(DISTINCT(''curated v_project_dashboard''[project_id])), ''curated v_project_dashboard''[performance_status] = \"At Risk\")");

// --- Risk ---
Measures.Add("High Risks", "CALCULATE(COUNTROWS(''curated dim_risk''), ''curated dim_risk''[risk_level] = \"High\")");
Measures.Add("Total Risks", "COUNTROWS(''curated fact_risk'')");
Measures.Add("Critical Risks", "CALCULATE(COUNTROWS(''curated fact_risk''), ''curated v_risk_dashboard''[computed_risk_level] = \"Critical\")");
Measures.Add("Avg Risk Score", "AVERAGE(''curated fact_risk''[risk_score])");
Measures.Add("Total Impact Cost", "SUM(''curated fact_risk''[impact_cost])");

// --- Workforce ---
Measures.Add("Total Employees", "DISTINCTCOUNT(''curated fact_workforce''[employee_key])");
Measures.Add("Total Hours Worked", "SUM(''curated fact_workforce''[hours_worked])");
Measures.Add("Avg Hours Per Employee", "DIVIDE([Total Hours Worked], [Total Employees], 0)");
Measures.Add("Total Overtime", "SUM(''curated fact_workforce''[overtime_hours])");
Measures.Add("Overtime %", "DIVIDE([Total Overtime], [Total Hours Worked], 0)");
Measures.Add("Avg Productivity", "AVERAGE(''curated fact_workforce''[productivity_score])");
Measures.Add("Attendance Rate", "DIVIDE(CALCULATE(COUNTROWS(''curated fact_workforce''), ''curated fact_workforce''[attendance_flag] = TRUE()), COUNTROWS(''curated fact_workforce''), 0)");

// --- Maintenance ---
Measures.Add("Avg Availability", "AVERAGE(''curated fact_maintenance''[availability_pct])");
Measures.Add("Total Downtime", "SUM(''curated fact_maintenance''[downtime_hours])");
Measures.Add("Total Maintenance Cost", "SUM(''curated fact_maintenance''[maintenance_cost])");
Measures.Add("Preventive Count", "CALCULATE(COUNTROWS(''curated fact_maintenance''), ''curated fact_maintenance''[maintenance_type] = \"Preventive\")");
Measures.Add("Corrective Count", "CALCULATE(COUNTROWS(''curated fact_maintenance''), ''curated fact_maintenance''[maintenance_type] = \"Corrective\")");
Measures.Add("MTBF", "DIVIDE(SUM(''curated fact_maintenance''[running_hours]), COUNTROWS(''curated fact_maintenance''), 0)");
Measures.Add("MTTR", "DIVIDE(SUM(''curated fact_maintenance''[downtime_hours]), COUNTROWS(''curated fact_maintenance''), 0)");
