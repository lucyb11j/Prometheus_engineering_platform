# Power BI DAX Measures — Copy/Paste Reference

## Executive

**Total Projects:**
```
Total Projects = COUNTROWS(DISTINCT('curated dim_project'[project_id]))
```

**Active Projects:**
```
Active Projects = CALCULATE(COUNTROWS(DISTINCT('curated dim_project'[project_id])), 'curated dim_project'[status] = "Active")
```

**Completed Projects:**
```
Completed Projects = CALCULATE(COUNTROWS(DISTINCT('curated dim_project'[project_id])), 'curated dim_project'[status] = "Completed")
```

**Delayed Projects:**
```
Delayed Projects = CALCULATE(COUNTROWS(DISTINCT('curated dim_project'[project_id])), 'curated dim_project'[status] IN {"Delayed", "On Hold"})
```

**Total Budget:**
```
Total Budget = SUM('curated dim_project'[budget])
```

**Total Actual Cost:**
```
Total Actual Cost = SUM('curated fact_cost'[actual_cost])
```

**Total Planned Cost:**
```
Total Planned Cost = SUM('curated fact_cost'[planned_cost])
```

**Cost Variance:**
```
Cost Variance = [Total Budget] - [Total Actual Cost]
```

**Variance %:**
```
Variance % = DIVIDE([Cost Variance], [Total Budget], 0)
```

---

## Cost

**CPI:**
```
CPI = DIVIDE(SUM('curated fact_cost'[earned_value]), SUM('curated fact_cost'[actual_cost]), 0)
```

**Budget Utilization %:**
```
Budget Utilization % = DIVIDE([Total Actual Cost], [Total Budget], 0)
```

**Monthly Cost Trend:**
```
Monthly Cost Trend = CALCULATE(SUM('curated fact_cost'[actual_cost]), DATESMTD('curated dim_date'[full_date]))
```

**Cumulative Cost:**
```
Cumulative Cost = CALCULATE(SUM('curated fact_cost'[actual_cost]), FILTER(ALL('curated dim_date'), 'curated dim_date'[full_date] <= MAX('curated dim_date'[full_date])))
```

---

## Schedule

**SPI:**
```
SPI = AVERAGE('curated fact_schedule'[spi])
```

**Completion %:**
```
Completion % = AVERAGE('curated fact_schedule'[actual_progress])
```

**Schedule Variance:**
```
Schedule Variance = SUM('curated fact_schedule'[schedule_variance])
```

**Avg SPI:**
```
Avg SPI = AVERAGE('curated fact_schedule'[spi])
```

**On Time Projects:**
```
On Time Projects = CALCULATE(COUNTROWS(DISTINCT('curated v_project_dashboard'[project_id])), 'curated v_project_dashboard'[performance_status] = "On Track")
```

**Critical Projects:**
```
Critical Projects = CALCULATE(COUNTROWS(DISTINCT('curated v_project_dashboard'[project_id])), 'curated v_project_dashboard'[performance_status] = "Critical")
```

**At Risk Projects:**
```
At Risk Projects = CALCULATE(COUNTROWS(DISTINCT('curated v_project_dashboard'[project_id])), 'curated v_project_dashboard'[performance_status] = "At Risk")
```

---

## Risk

**High Risks:**
```
High Risks = CALCULATE(COUNTROWS('curated dim_risk'), 'curated dim_risk'[risk_level] = "High")
```

**Total Risks:**
```
Total Risks = COUNTROWS('curated fact_risk')
```

**Critical Risks:**
```
Critical Risks = CALCULATE(COUNTROWS('curated fact_risk'), 'curated v_risk_dashboard'[computed_risk_level] = "Critical")
```

**Avg Risk Score:**
```
Avg Risk Score = AVERAGE('curated fact_risk'[risk_score])
```

**Total Impact Cost:**
```
Total Impact Cost = SUM('curated fact_risk'[impact_cost])
```

---

## Workforce

**Total Employees:**
```
Total Employees = DISTINCTCOUNT('curated fact_workforce'[employee_key])
```

**Total Hours Worked:**
```
Total Hours Worked = SUM('curated fact_workforce'[hours_worked])
```

**Avg Hours Per Employee:**
```
Avg Hours Per Employee = DIVIDE([Total Hours Worked], [Total Employees], 0)
```

**Total Overtime:**
```
Total Overtime = SUM('curated fact_workforce'[overtime_hours])
```

**Overtime %:**
```
Overtime % = DIVIDE([Total Overtime], [Total Hours Worked], 0)
```

**Avg Productivity:**
```
Avg Productivity = AVERAGE('curated fact_workforce'[productivity_score])
```

**Attendance Rate:**
```
Attendance Rate = DIVIDE(CALCULATE(COUNTROWS('curated fact_workforce'), 'curated fact_workforce'[attendance_flag] = TRUE()), COUNTROWS('curated fact_workforce'), 0)
```

---

## Maintenance

**Avg Availability:**
```
Avg Availability = AVERAGE('curated fact_maintenance'[availability_pct])
```

**Total Downtime:**
```
Total Downtime = SUM('curated fact_maintenance'[downtime_hours])
```

**Total Maintenance Cost:**
```
Total Maintenance Cost = SUM('curated fact_maintenance'[maintenance_cost])
```

**Preventive Count:**
```
Preventive Count = CALCULATE(COUNTROWS('curated fact_maintenance'), 'curated fact_maintenance'[maintenance_type] = "Preventive")
```

**Corrective Count:**
```
Corrective Count = CALCULATE(COUNTROWS('curated fact_maintenance'), 'curated fact_maintenance'[maintenance_type] = "Corrective")
```

**MTBF:**
```
MTBF = DIVIDE(SUM('curated fact_maintenance'[running_hours]), COUNTROWS('curated fact_maintenance'), 0)
```

**MTTR:**
```
MTTR = DIVIDE(SUM('curated fact_maintenance'[downtime_hours]), COUNTROWS('curated fact_maintenance'), 0)
```

---
