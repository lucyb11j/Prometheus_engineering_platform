# Observabilidad & SRE — Prometheus Analytics Platform

- **Métricas Backend (`:8001/metrics`):**
  - `pap_http_requests_total` (conteo por método, ruta y código HTTP)
  - `pap_http_request_duration_seconds` (histograma de latencia para SLA `< 3s`)
- **Reglas de Alertamiento (`observability/alerts.yml`):**
  - `PapBackendDown`
  - `PapHighApiLatency` (p95 > 2.5s)
  - `PapApi5xxErrors`
- **Configuración Prometheus:** [`prometheus.yml`](../prometheus.yml)

