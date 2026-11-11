#!/usr/bin/env bash
# ==============================================================================
# PROMETHEUS ANALYTICS PLATFORM - QUICK LAUNCHER (RELEASES 1 - 3)
# ==============================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=========================================================="
echo "⚡ PROMETHEUS ANALYTICS PLATFORM - INICIANDO SERVICIOS"
echo "=========================================================="

# 1. PostgreSQL
echo "[1/6] Verificando PostgreSQL 16..."
if ! sudo -u postgres /usr/lib/postgresql/16/bin/pg_isready -q; then
    sudo service postgresql start
fi
echo "✓ PostgreSQL activo en puerto 5432."

# 2. Source APIs (Port 8000)
echo "[2/6] Verificando Simulador de Fuentes Industriales (Port 8000)..."
if ! curl -s http://localhost:8000/health > /dev/null 2>&1; then
    nohup ./venv/bin/python -m source_apis.main > /tmp/source_apis.log 2>&1 &
    sleep 2
fi
echo "✓ Source APIs: http://localhost:8000/docs"

# 3. Backend API (Port 8001)
echo "[3/6] Verificando Backend REST API & RBAC (Port 8001)..."
if ! curl -s http://localhost:8001/health > /dev/null 2>&1; then
    nohup ./venv/bin/python -m backend.main > /tmp/backend_api.log 2>&1 &
    sleep 2
fi
echo "✓ Backend API: http://localhost:8001/docs (Métricas: /metrics)"

# 4. dbt Docs (Port 8080)
echo "[4/6] Verificando dbt Docs & Lineage (Port 8080)..."
if ! curl -s http://localhost:8080 > /dev/null 2>&1; then
    ./venv/bin/dbt docs generate --project-dir dbt/engineering_platform --profiles-dir ~/.dbt > /dev/null 2>&1
    nohup ./venv/bin/dbt docs serve --project-dir dbt/engineering_platform --profiles-dir ~/.dbt --port 8080 --no-browser > /tmp/dbt_docs.log 2>&1 &
    sleep 2
fi
echo "✓ dbt Docs: http://localhost:8080"

# 5. Streamlit Quick Demo (Port 8501)
echo "[5/6] Verificando Dashboard Demo Streamlit (Port 8501)..."
if ! curl -s http://localhost:8501 > /dev/null 2>&1; then
    nohup ./venv/bin/streamlit run analytics/dashboard.py --server.port 8501 --server.headless true > /tmp/streamlit.log 2>&1 &
    sleep 2
fi
echo "✓ Streamlit Demo: http://localhost:8501"

# 6. Frontend React + TypeScript (Port 5173)
echo "[6/6] Verificando Frontend Web React + TS (Port 5173)..."
if ! curl -s http://localhost:5173 > /dev/null 2>&1; then
    (cd frontend && nohup npm run dev > /tmp/frontend_vite.log 2>&1 &)
    sleep 2
fi
echo "✓ Frontend Web: http://localhost:5173"

echo ""
echo "=========================================================="
echo "🎉 PLATAFORMA COMPLETA LISTA (RELEASES 1 - 3):"
echo "----------------------------------------------------------"
echo "• App Web Corporativa (React + RBAC) : http://localhost:5173"
echo "• Backend REST API (Swagger/OpenAPI) : http://localhost:8001/docs"
echo "• Métricas Prometheus Backend        : http://localhost:8001/metrics"
echo "• Linaje y Catálogo dbt              : http://localhost:8080"
echo "• Dashboard Demo Streamlit           : http://localhost:8501"
echo "• Simulador Fuentes (Swagger)        : http://localhost:8000/docs"
echo "=========================================================="
