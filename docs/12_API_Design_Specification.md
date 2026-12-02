# 12_API_Design_Specification.md

# API Design Specification

## Prometheus Analytics Platform (PAP)

### Prometheus Analytics Platform

---

# Document Information

| Field     | Value                                         |
| --------- | --------------------------------------------- |
| Project   | Prometheus Analytics Platform                 |
| Document  | API Design Specification                      |
| Version   | 2.0 (Verified against FastAPI OpenAPI 3.1)    |
| API Style | REST + WebSocket (SCADA Live Telemetry)       |
| Standard  | OpenAPI 3.1                                   |
| Status    | Implemented & Verified (2026-12-01)           |

---

# 1. Purpose

This document defines the API contract for the Prometheus Analytics Platform.

The API serves as the communication layer between:

* React Frontend
* Mobile Applications
* Data Services
* Analytics Services
* Forecast Services
* External Systems

---

# 2. API Principles

---

## API-001

API First Design

All business capabilities shall be exposed through APIs.

---

## API-002

Versioned APIs

Every endpoint shall be versioned.

Example:

```text
/api/v1/projects
```

---

## API-003

Stateless Communication

No server-side session storage.

---

## API-004

JSON Standard

All requests and responses use JSON.

---

## API-005

OpenAPI Compliance

Every endpoint documented through OpenAPI.

---

# 3. Base URL

Development (Core Backend API — `backend/main.py`)

```text
http://localhost:8001/api/v1
```

*(Note: `http://localhost:8000` hosts the 6 simulated source APIs in `source_apis/main.py`.)*

---

Testing

```text
https://test.eiap.company/api/v1
```

---

Production

```text
https://api.eiap.company/api/v1
```

---

# 4. Authentication

Authentication Method:

JWT Bearer Token (`HS256`, 60 min Access Token) + Rotating Refresh Token (`HttpOnly` cookie, 7 days) + Persistent Revocation (`app.revoked_tokens`) + Optional MFA TOTP (RFC 6238).

---

Login Flow

```text
User
 ↓
POST /api/v1/auth/login (+ optional mfa_code)
 ↓
JWT Access Token + Refresh Cookie
 ↓
Authenticated Requests (REST & WS ?token=...)
```

---

Authorization Header

```http
Authorization: Bearer <token>
```

---

# 5. User Roles (Implemented RBAC + Multi-Admin Org Isolation + RLS)

| Role           | Scope / Isolation                                  | Permissions                                                                                                                |
| -------------- | -------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| **SuperAdmin** | Global (`Platform Global`, no RLS limit)           | Exclusive `/api/v1/superadmin/*` console (direct file upload-ingest, platform overview, timed ML retrain), multi-org `Admin` management, `ml:manage`, `digital_twin:manage`, `sources:write`, `etl:run`, full access. |
| **Admin**      | Isolated to own `organization` (no internal RLS)   | Manage subordinate users (`Executive`, `Director`, `Analyst`, `Engineer`) inside own organization only (`403` across orgs or on `Admin`/`SuperAdmin`), full org analytics & exports. |
| **Executive**  | Scoped by `allowed_projects` (RLS)                 | Read Executive/Portfolio/Forecast/Copilot analytics & Export PDF/Excel/CSV.                                                |
| **Director**   | Scoped by `allowed_projects` (RLS)                 | Read Executive, Operations (Costs/WBS/Risks), Assets, Forecasts & Export PDF/Excel/CSV.                                    |
| **Analyst**    | Scoped by `allowed_projects` (RLS)                 | Read Analytics, Forecasts, Simulation/Copilot & Export PDF/Excel/CSV.                                                      |
| **Engineer**   | Scoped by `allowed_projects` (RLS)                 | Read Operations, Assets/Maintenance, Forecasts & Digital Twin telemetry monitoring.                                        |

### 5.1 Implemented API v1 Routers (Verified in Live OpenAPI)

| Prefix | Key Implemented Endpoints |
| :--- | :--- |
| `/api/v1/auth` | `POST /login`, `POST /refresh`, `POST /logout`, `GET /me`, `POST /change-password`, `POST /mfa/setup`, `POST /mfa/verify`, `POST /mfa/disable` |
| `/api/v1/superadmin` | `GET /overview`, `POST /upload-ingest`, `POST /ml/retrain` (**SuperAdmin only**) |
| `/api/v1/users` | `GET /`, `POST /`, `PUT /{user_id}`, `PATCH /{user_id}`, `DELETE /{user_id}`, `GET /audit` (Multi-Admin org isolated) |
| `/api/v1/analytics` | `GET /executive-summary`, `GET /projects`, `GET /projects/{id}`, `GET /portfolio-trends`, `GET /costs`, `GET /wbs-costs`, `GET /cashflow`, `GET /risks`, `GET /maintenance`, `GET /workforce` |
| `/api/v1/forecasts` | `GET /portfolio`, `GET /projects/{id}`, `GET /ml/status`, `POST /ml/train` |
| `/api/v1/advanced` | `POST /monte-carlo`, `POST /scenarios`, `POST /optimize-resources`, `POST /copilot` |
| `/api/v1/digital-twin` | `GET /overview`, `GET /assets/{id}`, `POST /telemetry`, `POST /alerts/{id}/acknowledge`, `WS /ws/telemetry` |
| `/api/v1/etl` | `GET /sync-state`, `GET /history`, `GET /quality`, `GET /observability`, `POST /run`, `GET /jobs/{id}`, `POST /schedules`, `PATCH /schedules/{id}/toggle`, `GET/POST /dlq`, `POST /dlq/{id}/retry`, `POST /dlq/sync-quarantine` |
| `/api/v1/sources` | `GET/POST /`, `PUT/DELETE /{id}`, `POST /{id}/test-connection`, `POST /{id}/preview` |
| `/api/v1/alerts` | `GET /`, `POST /evaluate` |
| `/api/v1/reports` | `GET /executive/pdf`, `GET /executive/excel`, `GET /executive/csv`, `GET /costs/csv`, `GET /risks/csv` |
| Root | `GET /health`, `GET /metrics` (Prometheus) |

---

# 6. Standard Response Format

Success

```json
{
  "success": true,
  "data": {},
  "message": "Operation successful"
}
```

---

Error

```json
{
  "success": false,
  "error_code": "PROJECT_NOT_FOUND",
  "message": "Project does not exist"
}
```

---

# 7. Authentication Endpoints

---

## Login

### POST

```http
/api/v1/auth/login
```

Request

```json
{
  "email": "user@company.com",
  "password": "password"
}
```

Response

```json
{
  "access_token": "jwt_token",
  "token_type": "bearer",
  "expires_in": 3600
}
```

---

## Refresh Token

### POST

```http
/api/v1/auth/refresh
```

---

## Logout

### POST

```http
/api/v1/auth/logout
```

---

# 8. User Management API

---

## Get Users

### GET

```http
/api/v1/users
```

---

## Get User

### GET

```http
/api/v1/users/{id}
```

---

## Create User

### POST

```http
/api/v1/users
```

---

## Update User

### PUT

```http
/api/v1/users/{id}
```

---

## Delete User

### DELETE

```http
/api/v1/users/{id}
```

---

# 9. Project Management API

---

## Get Projects

### GET

```http
/api/v1/projects
```

Query Parameters

| Parameter | Type    |
| --------- | ------- |
| page      | integer |
| limit     | integer |
| status    | string  |

---

Response

```json
{
  "items": [],
  "total": 100,
  "page": 1
}
```

---

## Get Project

### GET

```http
/api/v1/projects/{project_id}
```

---

## Create Project

### POST

```http
/api/v1/projects
```

---

## Update Project

### PUT

```http
/api/v1/projects/{project_id}
```

---

## Delete Project

### DELETE

```http
/api/v1/projects/{project_id}
```

---

# 10. Financial Analytics API

---

## Get Cost Summary

### GET

```http
/api/v1/costs/summary
```

Response

```json
{
  "budget": 1000000,
  "actual": 920000,
  "cpi": 1.08
}
```

---

## Get Cost Forecast

### GET

```http
/api/v1/costs/forecast
```

---

## Get Cost Variance

### GET

```http
/api/v1/costs/variance
```

---

# 11. Equipment Analytics API

---

## Get Equipment

### GET

```http
/api/v1/equipment
```

---

## Equipment Availability

### GET

```http
/api/v1/equipment/availability
```

---

## Equipment Utilization

### GET

```http
/api/v1/equipment/utilization
```

---

## Equipment Failures

### GET

```http
/api/v1/equipment/failures
```

---

# 12. Workforce Analytics API

---

## Get Workforce Metrics

### GET

```http
/api/v1/workforce
```

---

## Productivity Metrics

### GET

```http
/api/v1/workforce/productivity
```

---

## Attendance Metrics

### GET

```http
/api/v1/workforce/attendance
```

---

# 13. Forecast API

---

## Forecast Cost

### GET

```http
/api/v1/forecast/cost
```

---

## Forecast Delay

### GET

```http
/api/v1/forecast/delay
```

---

## Forecast Equipment Failure

### GET

```http
/api/v1/forecast/failure
```

---

Response

```json
{
  "prediction": 1250000,
  "confidence": 0.92,
  "model_version": "v2.1"
}
```

---

# 14. Risk Analytics API

---

## Risk Dashboard

### GET

```http
/api/v1/risk/dashboard
```

---

## Risk Heatmap

### GET

```http
/api/v1/risk/heatmap
```

---

## Risk Alerts

### GET

```http
/api/v1/risk/alerts
```

---

# 15. Executive Dashboard API

---

## Executive Summary

### GET

```http
/api/v1/dashboard/executive
```

---

Response

```json
{
  "active_projects": 52,
  "budget_execution": 87,
  "high_risk_projects": 4
}
```

---

# 16. Reporting API

---

## Generate Report

### POST

```http
/api/v1/reports/generate
```

Request

```json
{
  "report_type": "executive",
  "format": "pdf"
}
```

---

## Download Report

### GET

```http
/api/v1/reports/{report_id}
```

---

# 17. Alert API

---

## Get Alerts

### GET

```http
/api/v1/alerts
```

---

## Create Alert Rule

### POST

```http
/api/v1/alerts/rules
```

---

## Delete Alert Rule

### DELETE

```http
/api/v1/alerts/rules/{id}
```

---

# 18. Search API

---

## Global Search

### GET

```http
/api/v1/search
```

Parameters

```text
query
entity
page
```

---

# 19. Health Check API

---

## System Health

### GET

```http
/api/v1/health
```

Response

```json
{
  "status": "healthy",
  "database": "online",
  "api": "online"
}
```

---

# 20. Pagination Standard

Request

```http
?page=1&limit=50
```

Response

```json
{
  "items": [],
  "page": 1,
  "limit": 50,
  "total": 1000
}
```

---

# 21. Filtering Standard

Example

```http
/projects?status=active
```

---

```http
/projects?budget_gt=1000000
```

---

```http
/projects?city=lima
```

---

# 22. Sorting Standard

```http
/projects?sort=budget
```

---

```http
/projects?sort=-budget
```

Descending:

```text
-budget
```

---

# 23. Rate Limiting

Anonymous

```text
100 req/hour
```

---

Authenticated

```text
1000 req/hour
```

---

Admin

```text
10000 req/hour
```

---

# 24. Error Codes

| Code         | Description         |
| ------------ | ------------------- |
| AUTH_001     | Invalid Credentials |
| AUTH_002     | Token Expired       |
| USER_001     | User Not Found      |
| PROJECT_001  | Project Not Found   |
| COST_001     | Invalid Cost        |
| FORECAST_001 | Model Error         |
| REPORT_001   | Report Error        |

---

# 25. API Security

---

Authentication

JWT

---

Authorization

RBAC

---

Transport Security

TLS 1.3

---

Password Storage

Argon2

---

Audit Logging

Enabled

---

# 26. OpenAPI Structure

```yaml
openapi: 3.1.0

info:
  title: EIAP API
  version: 1.0.0

servers:
  - url: https://api.eiap.company
```

---

# 27. Future Microservices APIs

Future Independent Services

```text
forecast-service
```

Endpoints

```http
/api/v1/forecast/*
```

---

```text
alert-service
```

Endpoints

```http
/api/v1/alerts/*
```

---

```text
report-service
```

Endpoints

```http
/api/v1/reports/*
```

---

```text
risk-service
```

Endpoints

```http
/api/v1/risk/*
```

---

# 28. Future GraphQL Layer

Potential Endpoint

```http
/graphql
```

Benefits

* Reduced payloads
* Flexible querying
* Better frontend integration

---

# 29. API Roadmap

Version 1

REST API

---

Version 2

Forecast Service

---

Version 3

Event Driven APIs

---

Version 4

GraphQL

---

Version 5

Public Partner APIs

---

# 30. Acceptance Criteria

* OpenAPI 100% documented
* Swagger generated automatically
* JWT secured
* RBAC enforced
* Rate limiting enabled
* Monitoring integrated
* Future microservice extraction supported

---

# End of API Design Specification
