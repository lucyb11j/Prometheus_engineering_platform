# 17_Security_Architecture_and_IAM.md

# Security Architecture & Identity Access Management (IAM)

## Prometheus Analytics Platform (PAP)

### Prometheus Analytics  Platform

---

# Document Information

| Field              | Value                                         |
| ------------------ | --------------------------------------------- |
| Project            | Prometheus Analytics Platform                 |
| Document           | Security Architecture & IAM                   |
| Version            | 2.0 (Aligned with Implemented Codebase)       |
| Status             | Implemented & Verified (2026-12-01)           |
| Security Framework | Zero Trust Architecture                       |
| IAM Model          | Hierarchical Multi-Admin RBAC + RLS (`allowed_projects`) + MFA TOTP |
| Compliance Targets | ISO 27001, SOC 2, NIST CSF                    |

---

# 1. Purpose

This document defines the security architecture, identity management strategy, access control framework, authentication mechanisms, authorization policies, audit controls, data protection standards, and future security roadmap for the Engineering Infrastructure Analytics Platform.

The objective is to ensure:

* Confidentiality
* Integrity
* Availability
* Traceability
* Regulatory Compliance
* Secure Scalability

---

# 2. Security Objectives

## SEC-001

Protect sensitive financial and operational data.

---

## SEC-002

Prevent unauthorized access.

---

## SEC-003

Provide complete auditability.

---

## SEC-004

Secure API communications.

---

## SEC-005

Support enterprise identity providers.

---

## SEC-006

Enable future multi-tenant deployments.

---

# 3. Security Architecture Principles

## Principle 1

Zero Trust

Never trust.

Always verify.

---

## Principle 2

Least Privilege

Users only receive minimum required permissions.

---

## Principle 3

Defense in Depth

Multiple security layers.

---

## Principle 4

Secure by Default

Security enabled automatically.

---

## Principle 5

Continuous Monitoring

All security events are monitored.

---

# 4. Security Architecture Overview

```text
Users
   |
Authentication Layer
   |
Authorization Layer
   |
API Gateway
   |
Application Services
   |
Database Layer
   |
Audit & Monitoring
```

---

# 5. Identity and Access Management (IAM)

The platform uses:

* Role-Based Access Control (RBAC)
* Attribute-Based Access Control (ABAC)
* Multi-Factor Authentication (MFA)
* Single Sign-On (SSO)

---

# 6. Authentication Architecture

Supported Methods:

## Local Authentication

Email + Password

---

## Enterprise Authentication

Azure Active Directory

---

## OAuth2

Google

Microsoft

GitHub

---

## Future

Okta

Auth0

Keycloak

---

# 7. Authentication Flow

```text
User
 |
Login Request
 |
Identity Provider
 |
Token Issuance
 |
JWT Access Token
 |
Application Access
```

---

# 8. Multi-Factor Authentication (MFA)

Supported Factors:

### Something You Know

Password

---

### Something You Have

Authenticator App

---

### Future

Hardware Security Keys (FIDO2)

---

Mandatory For:

* Administrators
* Security Officers
* Executive Users

---

# 9. Password Policy

Minimum Length

```text
12 characters
```

---

Requirements

* Uppercase
* Lowercase
* Number
* Special Character

---

Password Expiration

```text
90 days
```

---

Password History

```text
Last 12 passwords
```

---

# 10. JWT Security Design (Implemented in `backend/core/security.py`)

Access Token

```text
60 minutes (configurable via ACCESS_TOKEN_EXPIRE_MINUTES)
```

---

Refresh Token

```text
7 days (10080 minutes, rotated on every /auth/refresh and persisted in app.revoked_tokens on rotation/logout)
```

---

Token Signing

```text
HS256 (JWT_SECRET_KEY validated by validate_production_security(); RS256 planned for federated IdP SSO)
```

---

Storage & Credential Protection

```text
Refresh Token: HTTPOnly Cookie (COOKIE_SECURE=true in production)
Sensitive Source Secrets & MFA Secrets: Fernet AES-128-CBC + HMAC-SHA256 (CREDENTIAL_ENCRYPTION_KEY)
Passwords: PBKDF2-HMAC-SHA256 salted hashes
```

---

# 11. Session Management

Features (Implemented)

* Persistent Session Revocation (`app.revoked_tokens` checked by `jti`)
* Refresh Token Rotation (`/api/v1/auth/refresh`)
* MFA TOTP Enrollment, Verification & Disablement (RFC 6238 — `/api/v1/auth/mfa/*`)
* Login & Security Audit Trail (`app.user_activity_audit`, surfaced in `/superadmin`)

---

# 12. Authorization Model

Architecture:

```text
User (organization, managed_by, allowed_projects)
 |
Role (SuperAdmin | Admin | Executive | Director | Analyst | Engineer)
 |
Permissions (RBAC + Multi-Admin Org Isolation + Project RLS)
 |
Resources (REST API, WebSocket SCADA & Frontend Views)
```

---

# 13. Implemented RBAC Roles & Multi-Admin Hierarchy

## `SuperAdmin` (Global Platform Owner)
* Global scope (`organization = "Platform Global"`, unrestricted RLS).
* Exclusive access to **Consola SuperAdmin** (`/superadmin` & `/api/v1/superadmin/*`): direct file upload-ingest, data freshness/modification verification, platform failure & execution timing telemetry (ETL, ML, Digital Twin).
* Exclusive UI management of ML retraining (`ml:manage`), SCADA IoT/Alerts (`digital_twin:manage`), data source registration (`sources:write`) and ETL execution (`etl:run`).
* Only role allowed to create/manage `Admin` and `SuperAdmin` accounts across multiple organizations.

## `Admin` (Organization Administrator — Multi-Admin Isolated)
* Scoped strictly to its assigned `organization` (e.g., `Prometheus Corporate`, `Minera Sur`).
* Can list, create, update (`PUT`/`PATCH`) and disable **only** subordinate roles (`Executive`, `Director`, `Analyst`, `Engineer`) inside its own organization (`managed_by` tracked automatically).
* Receives `403 Forbidden` if attempting to access `/superadmin`, create `Admin`/`SuperAdmin`, or view/modify users from another organization.

## `Executive`
* Read Executive, Portfolio, Forecasts, Simulation/Copilot dashboards + Export PDF/Excel/CSV (subject to `allowed_projects` RLS).

## `Director`
* Read Executive, Operations (Costs/WBS/Risks), Assets/Workforce, Forecasts, Simulation/Copilot + Export PDF/Excel/CSV (subject to `allowed_projects` RLS).

## `Analyst`
* Read Analytics, Operations, Assets, Forecasts, Simulation/Copilot + Export PDF/Excel/CSV (subject to `allowed_projects` RLS).

## `Engineer`
* Read Operations, Assets/Maintenance (ISO 14224), Forecasts and Digital Twin telemetry monitoring (subject to `allowed_projects` RLS).

---

# 14. Permission Matrix (Implemented)

| Resource / Capability | SuperAdmin | Admin (Own Org) | Executive | Director | Analyst | Engineer |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Executive / Portfolio Dashboards | RW | R (Org) | R (RLS) | R (RLS) | R (RLS) | R (RLS) |
| Operations (Costs, WBS, Risks) | RW | R (Org) | - | R (RLS) | R (RLS) | R (RLS) |
| Assets, Maintenance & Workforce | RW | R (Org) | - | R (RLS) | R (RLS) | R (RLS) |
| Forecasts & AI Copilot / Simulation | RW + Retrain | R (Org) | R (RLS) | R (RLS) | R (RLS) | R (RLS) |
| Digital Twin SCADA (IoT / Ack Controls) | RW (Exclusive UI) | R (Org) | - | - | - | R (RLS) |
| Reports Export (PDF/Excel/CSV) | Yes | Yes | Yes | Yes | Yes | No |
| Sources, ETL Run, Cron & DLQ | RW (Exclusive UI) | R | - | - | R | R |
| User Management (`/users`) | Global (All Roles) | Own Org Subordinates Only | - | - | - | - |
| SuperAdmin Console (`/superadmin`) | **Exclusive** | `403` | `403` | `403` | `403` | `403` |

---

# 15. ABAC Extension

Future Conditions

Examples:

```text
Department = Finance
```

---

```text
Country = Peru
```

---

```text
Project Region = North
```

---

# 16. Single Sign-On (SSO)

Supported Standards

* SAML 2.0
* OAuth2
* OpenID Connect

---

Enterprise Providers

* Azure AD
* Okta
* Google Workspace

---

# 17. API Security

Authentication

JWT

---

Authorization

RBAC

---

Transport Security

TLS 1.3

---

Rate Limiting

Enabled

---

Request Validation

Enabled

---

# 18. API Rate Limiting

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

# 19. API Gateway Security

Responsibilities

* Authentication
* Rate Limiting
* Request Filtering
* Logging
* Threat Detection

---

Future Technologies

* Kong
* NGINX
* Traefik

---

# 20. Database Security

Controls

* Encryption at Rest
* Encryption in Transit
* RBAC
* Audit Logging

---

# 21. Encryption Standards

Data At Rest

```text
AES-256
```

---

Data In Transit

```text
TLS 1.3
```

---

Password Hashing

```text
Argon2
```

---

# 22. Secrets Management

Secrets Stored In:

* HashiCorp Vault
* Kubernetes Secrets

---

Examples

* Database Credentials
* API Keys
* OAuth Secrets
* JWT Keys

---

# 23. Audit Architecture

All critical events shall be logged.

---

Events

* Login
* Logout
* Report Generation
* Forecast Execution
* User Creation
* Permission Changes

---

# 24. Audit Log Structure

Fields

```text
event_id

user_id

timestamp

action

resource

ip_address

result
```

---

# 25. Security Monitoring

Monitored Events

* Failed Logins
* Privilege Escalation
* Token Abuse
* Data Export Activity

---

Tools

* Grafana
* Prometheus
* Loki

---

# 26. Security Incident Response

Severity Levels

## Critical

System compromise

---

## High

Privilege abuse

---

## Medium

Unauthorized attempts

---

## Low

Policy violations

---

# 27. Security Alerts

Trigger Examples

* 10 Failed Logins
* Unusual Data Export
* Suspicious API Calls
* New Admin Creation

---

# 28. Data Classification

## Public

Documentation

---

## Internal

Operational Data

---

## Confidential

Financial Data

---

## Restricted

Security Credentials

---

# 29. Privacy Controls

Data Minimization

Enabled

---

Access Logging

Enabled

---

Consent Tracking

Future Capability

---

# 30. Backup Security

Encrypted Backups

Required

---

Backup Retention

```text
90 days
```

---

# 31. Network Security

Controls

* Firewall
* Security Groups
* VPN Access
* Network Segmentation

---

# 32. Infrastructure Security

Container Security

* Image Scanning
* Vulnerability Assessment

---

Server Security

* Hardening
* Patch Management

---

# 33. DevSecOps Integration

Security Checks In CI/CD

* Dependency Scanning
* Secret Scanning
* SAST
* DAST

---

Tools

* SonarQube
* Trivy
* OWASP ZAP

---

# 34. Compliance Mapping

## ISO 27001

Supported

---

## SOC 2

Supported

---

## NIST Cybersecurity Framework

Supported

---

## OWASP Top 10

Mitigated

---

# 35. OWASP Controls

Protection Against

* Injection
* Broken Authentication
* Sensitive Data Exposure
* SSRF
* XSS
* CSRF

---

# 36. Security KPIs

| KPI                               | Target    |
| --------------------------------- | --------- |
| MFA Adoption                      | >95%      |
| Failed Login Detection            | <1 min    |
| Critical Vulnerability Resolution | <48 hours |
| Audit Coverage                    | 100%      |
| Encryption Coverage               | 100%      |

---

# 37. Multi-Tenant Security (Future)

Isolation Strategy

```text
tenant_id
```

---

Data Isolation

Logical Isolation

---

Future

Physical Isolation

---

# 38. Zero Trust Roadmap

Phase 1

RBAC

---

Phase 2

MFA

---

Phase 3

SSO

---

Phase 4

ABAC

---

Phase 5

Continuous Verification

---

# 39. Security Roadmap

Version 2

Vault Integration

---

Version 3

SSO

---

Version 4

ABAC

---

Version 5

Security Analytics

---

Version 6

Zero Trust Full Implementation

---

# 40. Acceptance Criteria

* MFA Enabled
* JWT Implemented
* RBAC Implemented
* Audit Logging Enabled
* Encryption Enabled
* Secrets Managed Securely
* Compliance Controls Defined
* Zero Trust Ready
* Multi-Tenant Ready
* Production Ready

---

# End of Security Architecture & IAM Specification
