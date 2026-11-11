from prometheus_client import Counter, Histogram

HTTP_REQUESTS_TOTAL = Counter(
    "pap_http_requests_total",
    "Total HTTP requests handled by Prometheus Analytics Platform API",
    ["method", "path", "status"],
)

HTTP_REQUEST_LATENCY = Histogram(
    "pap_http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
)

