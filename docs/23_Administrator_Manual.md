# Administrator Manual

## Prometheus Analytics Platform (PAP)

### Enterprise Infrastructure Predictive Control Tower

---

# Document Information

| Field | Value |
|---------|---------|
| Project | Prometheus Analytics Platform |
| Document | Administrator Manual |
| Version | 2.0 (SuperAdmin & Multi-Admin Org Hierarchy) |
| Audience | `SuperAdmin` & Organization `Admin` Users |
| Status | Implemented & Verified (2026-12-01) |

---

# 1. Introduction

This document describes platform administration procedures under the implemented **two-tier administrative hierarchy** (`SuperAdmin` global + multiple isolated `Admin` accounts by `organization`).

Responsibilities include:

- Multi-Organization User & Role Management (`organization`, `managed_by`, `allowed_projects` RLS)
- Security Administration (JWT revocation, MFA TOTP RFC 6238, Fernet encryption)
- Platform Monitoring, Failure Auditing & Execution Timings (`/superadmin`)
- Data Ingestion, Direct File Uploads, ETL Scheduling & Dead-Letter Queue (DLQ)
- Exclusive ML Retraining & Digital Twin SCADA Operational Controls (`SuperAdmin`)
- Backup Management & Incident Response

---

# 2. Implemented Administrator Hierarchy

Two administrative roles govern the platform (`backend/services/auth_service.py` & `frontend/src/config/rbac.ts`):

- **`SuperAdmin` (Global Platform Owner — `Platform Global`):**
  - Exclusive access to **Consola SuperAdmin (`/superadmin`)** and `/api/v1/superadmin/*`.
  - Can create and manage multiple **`Admin`** accounts across distinct organizations (e.g., `Prometheus Corporate`, `Minera Sur`) as well as any subordinate role.
  - Exclusive UI control over direct file upload-ingest (`.csv/.xlsx/.xls/.xer/.json`), data source creation, ETL execution, DLQ retries, ML retraining (`ml:manage`), and SCADA IoT telemetry/alert closure (`digital_twin:manage`).
- **`Admin` (Organization Administrator — Multi-Admin Isolated):**
  - Scoped strictly to its own `organization`.
  - Can create, update (`PUT`/`PATCH`), assign RLS (`allowed_projects`), and disable **only** subordinate roles (`Executive`, `Director`, `Analyst`, `Engineer`) inside its own organization (`managed_by` recorded automatically).
  - Blocked (`403 Forbidden`) from accessing `/superadmin`, creating `Admin`/`SuperAdmin`, or viewing/modifying users in other organizations.

---

# 3. Administration Consoles

- **SuperAdmin Console (`/superadmin` — `SuperAdmin` only):**
  - Tab 1: Data Ingestion, Direct File Upload & Upload/Modification Date Verification (`audit.sync_state` + `app.data_sources`).
  - Tab 2: ETL Execution Timings, Failed Jobs, Quarantine, DLQ & Auth Error Audit.
  - Tab 3: Exclusive ML Monitoring/Retraining (`ml_check_ms`, drift, `run_history`) & Digital Twin SCADA Health (`dt_compute_ms`, sensors, alerts).
  - Tab 4: Multi-Admin Organization Hierarchy & Role Distribution.
- **Users Console (`/users` — `SuperAdmin` global / `Admin` own organization):**
  - Columns: User, Role, Organization, Admin/Manager (`managed_by`), RLS (`allowed_projects`), MFA status, Active state & Activity Audit Log.

---

# 4. User Management

- **`SuperAdmin`** can create/modify/disable users across all organizations and roles (`SuperAdmin`, `Admin`, `Executive`, `Director`, `Analyst`, `Engineer`).
- **`Admin`** can create/modify/disable subordinate users (`Executive`, `Director`, `Analyst`, `Engineer`) strictly within their own `organization`.

---

# 5. Creating a User

Steps:

1. Open **Usuarios (`/users`)**.
2. Click **Crear Usuario**.
3. Complete username, email, full name, password, and optional `allowed_projects` (RLS).
4. Assign role (and `organization` if logged in as `SuperAdmin`; for `Admin`, organization is automatically enforced to the admin's own organization).

---

# 6. Role Management

Implemented RBAC Roles (`backend/schemas/auth.py`):

- `SuperAdmin`
- `Admin`
- `Executive`
- `Director`
- `Analyst`
- `Engineer`

---

# 7. Permission Management

Implemented Frontend & API Permissions (`frontend/src/config/rbac.ts`):

- `platform:superadmin` (`SuperAdmin` only)
- `ml:manage` & `digital_twin:manage` (`SuperAdmin` only in UI)
- `sources:write` & `etl:run` (`SuperAdmin` only in UI)
- `users:manage` (`SuperAdmin` global, `Admin` own organization subordinates only)
- `reports:export` (`SuperAdmin`, `Admin`, `Executive`, `Director`, `Analyst`)
- `analytics:read` (all roles, filtered by `allowed_projects` RLS for non-admins)

---

# 8. Access Control

Hierarchical RBAC + Org Isolation + RLS Model:

`User (organization, managed_by, allowed_projects)` → `Role` → `Permission`

---

# 9. MFA Administration

Implemented RFC 6238 TOTP (`/api/v1/auth/mfa/setup`, `/verify`, `/disable`):

- Users enroll with Authenticator Apps (Google/Microsoft Authenticator) via `otpauth://totp/...` URI.
- MFA status is audited per organization inside `/superadmin` and `/users`.

---

# 10. Authentication Management

Implemented Providers:

- Local Authentication (JWT `HS256` Access + Rotating `HttpOnly` Refresh + `app.revoked_tokens` blacklist + MFA TOTP).
- Future Roadmap: Azure AD / Google OAuth / OIDC SSO.

---

# 11. Session Management

Capabilities:

- View Active Sessions
- Force Logout
- Revoke Tokens

---

# 12. Monitoring Dashboard

Monitor:

- CPU
- Memory
- Storage
- API Latency
- Database Health

---

# 13. Application Health

Health Indicators:

- Frontend Status
- Backend Status
- Database Status
- ETL Status
- Forecast Service Status

---

# 14. Data Source Management

Supported Sources:

- ERP
- Primavera P6
- MS Project
- IoT Devices
- CSV Files

---

# 15. ETL Monitoring

Administrators can:

- View Pipeline Status
- Restart Jobs
- Review Failures

---

# 16. Data Quality Dashboard

Monitor:

- Completeness
- Accuracy
- Timeliness
- Consistency

---

# 17. Backup Management

Backup Types:

- Database
- Configuration
- Reports

---

# 18. Backup Schedule

Daily Backup

02:00 AM

Weekly Backup

Sunday

Monthly Backup

First Day of Month

---

# 19. Restore Procedures

Steps:

1. Select Backup.
2. Validate Backup Integrity.
3. Execute Restore.
4. Verify System.

---

# 20. Security Dashboard

Monitor:

- Failed Logins
- Privilege Changes
- Export Activity
- Security Alerts

---

# 21. Audit Logs

Logged Events:

- Login
- Logout
- User Creation
- Permission Changes
- Report Exports

---

# 22. Report Administration

Administrators can:

- Publish Reports
- Archive Reports
- Schedule Reports

---

# 23. Forecast Administration

Administrators can:

- Enable Models
- Disable Models
- Review Model Health

---

# 24. Model Monitoring

Metrics:

- Accuracy
- Latency
- Drift

---

# 25. Notification Management

Channels:

- Email
- Teams
- Slack

---

# 26. System Configuration

Editable Parameters:

- Time Zone
- Retention Policies
- Alert Thresholds

---

# 27. Infrastructure Monitoring

Monitor:

- Containers
- Kubernetes Nodes
- Storage
- Network

---

# 28. Incident Management

Severity Levels:

- Critical
- High
- Medium
- Low

---

# 29. Emergency Procedures

Examples:

- Database Failure
- API Failure
- Authentication Failure

---

# 30. Disaster Recovery

Objectives:

RPO: 15 Minutes

RTO: 2 Hours

---

# 31. Capacity Management

Monitor:

- CPU Growth
- Memory Growth
- Storage Growth

---

# 32. Software Updates

Procedure:

1. Deploy to QA.
2. Validate.
3. Deploy to Staging.
4. Deploy to Production.

---

# 33. Release Validation

Verify:

- Application Health
- Database Health
- Monitoring Status

---

# 34. Security Policies

Requirements:

- MFA
- Password Rotation
- Least Privilege

---

# 35. Compliance

Supported Standards:

- ISO 27001
- SOC 2
- NIST

---

# 36. Administrator Checklist

Daily:

- Review Alerts
- Verify ETLs
- Verify Backups

Weekly:

- Review Logs
- Capacity Review

Monthly:

- Security Audit
- DR Validation

---

# 37. Support Escalation

Level 1

Operations Team

Level 2

Engineering Team

Level 3

Architecture Team

---

# 38. Useful Commands

Examples:

Restart Service

Check Logs

Verify Database Status

(Implementation specific)

---

# 39. Administrator KPIs

- Platform Availability
- Backup Success Rate
- Incident Resolution Time

---

# 40. Acceptance Criteria

- User Management Operational
- Security Controls Active
- Monitoring Active
- Backups Validated
- Disaster Recovery Ready

---

# End of Administrator Manual