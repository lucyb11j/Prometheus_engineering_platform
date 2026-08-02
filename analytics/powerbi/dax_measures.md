# Power BI DAX Measures — Project Control Tower

## Connection Settings
- Server: `localhost:5432`
- Database: `analytics_db`
- Username: `admin`
- Password: `tu_password_secreto`
- Import Mode: **Import**

---

## PAGE 1: Executive Dashboard

Copia y pega una por una usando el botón **New Measure**:

**1.**
```
Total Projects = COUNTROWS(DISTINCT('curated dim_project'[project_id]))
```

**2.**
```
Active Projects = CALCULATE(COUNTROWS(DISTINCT('curated dim_project'[project_id])), 'curated dim_project'[status] = "Active")
```

**3.**
```
Delayed Projects = CALCULATE(COUNTROWS(DISTINCT('curated dim_project'[project_id])), 'curated dim_project'[status] IN {"Delayed", "On Hold"})
```

**4.**
```
Completed Projects = CALCULATE(COUNTROWS(DISTINCT('curated dim_project'[project_id])), 'curated dim_project'[status] = "Completed")
```

**5.**
```
Total Budget = SUM('curated dim_project'[budget])
```

**6.**
```
Total Actual Cost = SUM('curated fact_cost'[actual_cost])
```

**7.**
```
Total Planned Cost = SUM('curated fact_cost'[planned_cost])
```

**8.**
```
Cost Variance = [Total Budget] - [Total Actual Cost]
```

**9.**
```
Variance % = DIVIDE([Cost Variance], [Total Budget], 0)
```

**10.**
```
CPI = DIVIDE(SUM('curated fact_cost'[earned_value]), SUM('curated fact_cost'[actual_cost]), 0)
```

**11.**
```
SPI = AVERAGE('curated fact_schedule'[spi])
```

**12.**
```
Completion % = AVERAGE('curated fact_schedule'[actual_progress])
```

**13.**
```
High Risks = CALCULATE(COUNTROWS('curated dim_risk'), 'curated dim_risk'[risk_level] = "High")
```

**14.**
```
Total Employees = DISTINCTCOUNT('curated fact_workforce'[employee_key])
```

**15.**
```
Equipment Availability = AVERAGE('curated fact_maintenance'[availability_pct])
```

---

## PAGE 2: Cost Management

**16.**
```
Budget Utilization % = DIVIDE([Total Actual Cost], [Total Budget], 0)
```

**17.**
```
Monthly Cost Trend = CALCULATE(SUM('curated fact_cost'[actual_cost]), DATESMTD('curated dim_date'[full_date]))
```

**18.**
```
Cumulative Cost = CALCULATE(SUM('curated fact_cost'[actual_cost]), FILTER(ALL('curated dim_date'), 'curated dim_date'[full_date] <= MAX('curated dim_date'[full_date])))
```

---

## PAGE 3: Project Performance

**19.**
```
On Time Projects = CALCULATE(COUNTROWS(DISTINCT('curated v_project_dashboard'[project_id])), 'curated v_project_dashboard'[performance_status] = "On Track")
```

**20.**
```
Critical Projects = CALCULATE(COUNTROWS(DISTINCT('curated v_project_dashboard'[project_id])), 'curated v_project_dashboard'[performance_status] = "Critical")
```

**21.**
```
At Risk Projects = CALCULATE(COUNTROWS(DISTINCT('curated v_project_dashboard'[project_id])), 'curated v_project_dashboard'[performance_status] = "At Risk")
```

**22.**
```
Avg SPI = AVERAGE('curated fact_schedule'[spi])
```

**23.**
```
Avg Completion = AVERAGE('curated fact_schedule'[actual_progress])
```

**24.**
```
Schedule Variance = SUM('curated fact_schedule'[schedule_variance])
```

---

## PAGE 4: Risk Monitoring

**25.**
```
Total Risks = COUNTROWS('curated fact_risk')
```

**26.**
```
Critical Risks = CALCULATE(COUNTROWS('curated fact_risk'), 'curated v_risk_dashboard'[computed_risk_level] = "Critical")
```

**27.**
```
High Risks Count = CALCULATE(COUNTROWS('curated fact_risk'), 'curated v_risk_dashboard'[computed_risk_level] = "High")
```

**28.**
```
Avg Risk Score = AVERAGE('curated fact_risk'[risk_score])
```

**29.**
```
Total Impact Cost = SUM('curated fact_risk'[impact_cost])
```

---

## PAGE 5: Workforce Analytics

**30.**
```
Total Workforce = DISTINCTCOUNT('curated fact_workforce'[employee_key])
```

**31.**
```
Total Hours Worked = SUM('curated fact_workforce'[hours_worked])
```

**32.**
```
Avg Hours Per Employee = DIVIDE([Total Hours Worked], [Total Workforce], 0)
```

**33.**
```
Total Overtime = SUM('curated fact_workforce'[overtime_hours])
```

**34.**
```
Overtime % = DIVIDE([Total Overtime], [Total Hours Worked], 0)
```

**35.**
```
Avg Productivity = AVERAGE('curated fact_workforce'[productivity_score])
```

**36.**
```
Attendance Rate = DIVIDE(CALCULATE(COUNTROWS('curated fact_workforce'), 'curated fact_workforce'[attendance_flag] = TRUE()), COUNTROWS('curated fact_workforce'), 0)
```

---

## PAGE 6: Maintenance Analytics

**37.**
```
Avg Availability = AVERAGE('curated fact_maintenance'[availability_pct])
```

**38.**
```
Total Downtime = SUM('curated fact_maintenance'[downtime_hours])
```

**39.**
```
Total Maintenance Cost = SUM('curated fact_maintenance'[maintenance_cost])
```

**40.**
```
Preventive Count = CALCULATE(COUNTROWS('curated fact_maintenance'), 'curated fact_maintenance'[maintenance_type] = "Preventive")
```

**41.**
```
Corrective Count = CALCULATE(COUNTROWS('curated fact_maintenance'), 'curated fact_maintenance'[maintenance_type] = "Corrective")
```

**42.**
```
MTBF = DIVIDE(SUM('curated fact_maintenance'[running_hours]), COUNTROWS('curated fact_maintenance'), 0)
```

**43.**
```
MTTR = DIVIDE(SUM('curated fact_maintenance'[downtime_hours]), COUNTROWS('curated fact_maintenance'), 0)
```

---

## Color Palette

| Color       | Hex       | Use                    |
|-------------|-----------|------------------------|
| Green       | #16A34A   | On Track, positive     |
| Blue        | #2563EB   | Neutral, primary       |
| Yellow      | #FBBF24   | Warning, at risk       |
| Red         | #DC2626   | Critical, negative     |
| Gray        | #F5F5F5   | Background             |
