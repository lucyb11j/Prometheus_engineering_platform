# Power BI Setup Guide — Project Control Tower

## Step 1: Install Requirements

1. **Power BI Desktop** — Download from Microsoft Store
2. **Npgsql PostgreSQL Driver** — Download from https://www.postgresql.org/download/windows/
3. **.NET 6+ Runtime** — Required by Npgsql

## Step 2: Connect to PostgreSQL

1. Open Power BI Desktop
2. Click **Get Data** → **More...**
3. Search **PostgreSQL** → Select **PostgreSQL database**
4. Enter:
   - Server: `localhost:5432`
   - Database: `analytics_db`
   - Check **Import** mode
5. Click **OK**
6. Enter credentials:
   - Username: `admin`
   - Password: `tu_password_secreto`
7. Select these views/tables from `curated` schema:
   - `v_executive_summary`
   - `v_cost_dashboard`
   - `v_project_dashboard`
   - `v_risk_dashboard`
   - `v_workforce_dashboard`
   - `v_maintenance_dashboard`
   - `dim_date`
   - `dim_project`
   - `dim_risk`
   - `dim_equipment`
   - `dim_employee`
   - `dim_vendor`
   - `dim_location`
   - `fact_cost`
   - `fact_schedule`
   - `fact_risk`
   - `fact_workforce`
   - `fact_maintenance`
8. Click **Load**

## Step 3: Create Relationships

In **Model View**, create these relationships:

| From              | To            | Cardinality |
|-------------------|---------------|-------------|
| fact_cost         | dim_date      | Many:1      |
| fact_cost         | dim_project   | Many:1      |
| fact_cost         | dim_vendor    | Many:1      |
| fact_schedule     | dim_date      | Many:1      |
| fact_schedule     | dim_project   | Many:1      |
| fact_risk         | dim_date      | Many:1      |
| fact_risk         | dim_project   | Many:1      |
| fact_risk         | dim_risk      | Many:1      |
| fact_workforce    | dim_date      | Many:1      |
| fact_workforce    | dim_project   | Many:1      |
| fact_workforce    | dim_employee  | Many:1      |
| fact_maintenance  | dim_date      | Many:1      |
| fact_maintenance  | dim_equipment | Many:1      |
| fact_maintenance  | dim_project   | Many:1      |
| dim_project       | dim_location  | Many:1      |

## Step 4: Create DAX Measures

Copy all measures from `dax_measures_final.md` into Power BI using **New Measure** button (or run `tabular_editor_script.cs`).

## Step 5: Create 6 Pages

### Page 1: Executive Dashboard
- Title: "Project Control Tower"
- KPIs row: Total Projects, Active, Delayed, Completed
- Gauge cards: Budget, Actual Cost, CPI, SPI
- Line chart: Monthly Cost Trend (fact_cost by dim_date)
- Bar chart: Projects by Status
- Table: Top 10 Projects with Issues (filtered by SPI < 0.95)

### Page 2: Cost Management
- KPIs: Budget, Actual, Variance, CPI
- Stacked bar: Budget vs Actual by Project
- Pie chart: Cost by Vendor
- Line chart: Cost Trend over Time
- Table: Top 10 Most Expensive Projects
- Pareto chart: 80/20 cost distribution

### Page 3: Project Performance
- KPIs: On Time, Delayed, Avg SPI, Completion %
- Gantt-like chart: Planned vs Actual Progress
- Scatter: SPI by Project
- Bar chart: Projects by Performance Status
- Table: Projects requiring attention (SPI < 0.90)

### Page 4: Risk Monitoring
- KPIs: Total Risks, Critical, High, Avg Score
- Matrix: Risk Probability vs Severity (heat map)
- Bar chart: Risks by Category
- Bar chart: Risks by Level
- Table: Top 10 Risks by Score
- Treemap: Risk distribution

### Page 5: Workforce Analytics
- KPIs: Total Employees, Total Hours, Overtime %, Productivity
- Bar chart: Employees by Project
- Bar chart: Hours by Department
- Line chart: Productivity Trend
- Table: Top/Bottom Performers

### Page 6: Maintenance Analytics
- KPIs: Availability, MTBF, MTTR, Cost
- Donut chart: Equipment by Status
- Bar chart: Maintenance by Type
- Bar chart: Top Equipment by Downtime
- Line chart: Maintenance Cost Trend
- Table: Equipment requiring attention

## Step 6: Global Filters (Slicers)

Add to ALL pages:
1. **Date** slicer (Year/Month from dim_date)
2. **Project** slicer (Project Name from dim_project)
3. **Location** slicer (Region/City from dim_location)
4. **Status** slicer (Status from dim_project)
5. **Vendor** slicer (Vendor Name from dim_vendor)
6. **Risk Level** slicer (Risk Level from dim_risk)

## Step 7: Conditional Formatting

### SPI Color Scale
- < 0.90: Red (#DC2626)
- 0.90 - 1.00: Yellow (#FBBF24)
- > 1.00: Green (#16A34A)

### Budget Variance
- Negative: Red
- Positive: Green

### Risk Level
- High: Red
- Medium: Yellow
- Low: Green

## Step 8: Publish

1. Save as `ProjectControlTower.pbix`
2. (Optional) Publish to Power BI Service for sharing
