# User Manual

## Prometheus Analytics Platform (PAP)

### Enterprise Infrastructure Predictive Control Tower

---

# Document Information

| Field | Value |
|---------|---------|
| Project | Prometheus Analytics Platform |
| Document | User Manual |
| Version | 2.0 (Aligned with Implemented UI & RBAC) |
| Audience | `SuperAdmin`, `Admin`, `Executive`, `Director`, `Analyst`, `Engineer` |
| Status | Implemented & Verified (2026-12-01) |

---

# 1. Introduction

Welcome to the Prometheus Analytics Platform (PAP).

This platform enables construction, engineering, industrial and infrastructure organizations to:

- Monitor project performance
- Track costs and budgets
- Monitor equipment utilization
- Analyze workforce productivity
- Forecast delays and overruns
- Manage operational risks

---

# 2. System Access

## Login

Navigate to:

https://platform.company.com

Enter:

- Email
- Password

Click:

Login

---

## Multi-Factor Authentication

If enabled:

1. Enter verification code.
2. Click Verify.

---

# 3. Home Dashboard

The Executive Dashboard displays:

- Active Projects
- Budget Performance
- Cost Variance
- Schedule Performance
- Risk Indicators
- Forecast Alerts

---

# 4. Navigation Menu (Implemented Routes & Role Visibility)

Main Sections (`frontend/src/config/rbac.ts`):

- **Resumen Ejecutivo** (`/dashboard`) & **Ficha 360°** (`/projects/:projectId`) — All roles (RLS applied)
- **Costos & Riesgos** (`/operations`) — `SuperAdmin`, `Admin`, `Director`, `Analyst`, `Engineer`
- **Activos & Personal** (`/assets`) — `SuperAdmin`, `Admin`, `Director`, `Analyst`, `Engineer`
- **Analítica Predictiva (ML)** (`/forecasting`) — All roles (ML retrain restricted to `SuperAdmin`)
- **Simulación & Copilot AI** (`/advanced`) — `SuperAdmin`, `Admin`, `Executive`, `Director`, `Analyst`
- **Gemelo Digital SCADA** (`/digital-twin`) — `SuperAdmin`, `Admin`, `Engineer` (Leaflet map, WebSocket Live, Offline IndexedDB Queue; IoT/Alert actions restricted to `SuperAdmin`)
- **Fuentes, ETL & DLQ** (`/sources-etl`) — `SuperAdmin` (RW), `Admin`/`Analyst`/`Engineer` (Read)
- **Usuarios (Multi-Admin)** (`/users`) — `SuperAdmin` (global, all roles) & `Admin` (own organization subordinates only)
- **Consola SuperAdmin** (`/superadmin`) — **`SuperAdmin` exclusive** (file upload-ingest, data verification dates, platform failures & execution timings, ML/Twin control, org hierarchy)
- **Topbar Controls:** Light / Dark Control Room theme toggle, Alerts Center modal, MFA TOTP setup & Profile.

---

# 5. Dashboard Usage

Dashboard cards display:

- Current KPI
- Trend
- Variance
- Alert Status

Users may:

- Filter
- Sort
- Export

---

# 6. Filters

Available filters:

- Date Range
- Project
- Region
- Client
- Equipment Type
- Department

Apply filters using the top filter bar.

---

# 7. Project Module

Purpose:

Monitor project performance.

---

Available Metrics

- SPI
- CPI
- Completion %
- Earned Value
- Budget Variance

---

# 8. Viewing Project Details

Steps:

1. Open Projects.
2. Select a project.
3. Click View Details.

Available Information:

- Timeline
- Milestones
- Budget
- Resources
- Risks

---

# 9. Financial Module

Purpose:

Monitor costs and profitability.

---

Available Metrics

- Actual Cost
- Planned Cost
- Forecast Cost
- Cost Variance
- Vendor Expenses

---

# 10. Equipment Module

Purpose:

Monitor fleet performance.

---

Metrics:

- Utilization
- Availability
- MTBF
- MTTR
- Fuel Consumption

---

# 11. Workforce Module

Purpose:

Analyze workforce performance.

---

Metrics:

- Attendance
- Productivity
- Labor Cost
- Overtime

---

# 12. Risk Module

Purpose:

Monitor project risk exposure.

---

Features:

- Risk Heatmap
- Critical Risks
- Risk Trends
- Mitigation Tracking

---

# 13. Forecasting Module

Purpose:

Predict future outcomes.

---

Forecast Types:

- Cost Forecast
- Schedule Forecast
- Equipment Failure Forecast

---

# 14. Running a Forecast

Steps:

1. Open Forecasting.
2. Select Forecast Type.
3. Select Project.
4. Click Run Forecast.

---

# 15. Understanding Predictions

Displayed Information:

- Predicted Value
- Confidence Level
- Trend Direction
- Risk Level

---

# 16. Alerts

Alert Types:

- Cost Alert
- Delay Alert
- Equipment Alert
- Risk Alert

---

Alert Levels:

- Low
- Medium
- High
- Critical

---

# 17. Reports

Available Reports:

- Executive Report
- Project Report
- Financial Report
- Equipment Report
- Risk Report

---

# 18. Exporting Reports

Supported Formats:

- PDF
- Excel
- CSV

Steps:

1. Open Report.
2. Click Export.
3. Select Format.

---

# 19. Search Function

Searchable Objects:

- Projects
- Equipment
- Vendors
- Employees

---

# 20. Notifications

Notification Types:

- System Alerts
- Forecast Alerts
- Report Notifications

---

# 21. User Profile

Users can:

- Change Password
- Configure Preferences
- Enable MFA

---

# 22. Dashboard Personalization

Users can:

- Rearrange Widgets
- Save Layouts
- Set Favorites

---

# 23. Accessibility Features

Supported:

- Keyboard Navigation
- Screen Readers
- High Contrast Mode

---

# 24. Troubleshooting

Issue:

Cannot Login

Solution:

- Verify credentials
- Reset password
- Contact administrator

---

Issue:

Dashboard not loading

Solution:

- Refresh page
- Verify internet connection

---

# 25. Support

Contact:

support@company.com

Help Desk Hours:

Monday-Friday

08:00 - 18:00

---

# End of User Manual