# Guía Técnica de Migración, Despliegue y Configuración Paso a Paso

> **Plataforma:** Prometheus Engineering Analytics Platform  
> **Ámbito:** Despliegue Local (Bare-Metal/WSL), Contenedores Docker, Variables de Entorno y Producción en Nube

---

## 1. Requisitos Previos del Entorno

### Requisitos Mínimos de Sistema:
- **Sistema Operativo:** Ubuntu 22.04 / 24.04 LTS (o Windows 11 con WSL2).
- **Procesador:** 4 Cores x86_64 o ARM64.
- **Memoria RAM:** 8 GB mínimo (16 GB recomendado para dbt + compilación Vite).
- **Almacenamiento:** 25 GB de espacio libre en disco SSD.
- **Herramientas de Software:**
  - Python 3.12+ con `venv` y `pip`.
  - Node.js 20.x+ con `npm`.
  - PostgreSQL 16+ con extensión `uuid-ossp`.
  - Docker & Docker Compose v2 (opcional para orquestación en contenedores).

---

## 2. Variables de Entorno del Sistema

Cree o configure el archivo `.env` en la raíz del proyecto `/home/ingen/engineering_platform/.env`:

```ini
# ==============================================================================
# CONFIGURACIÓN GENERAL DEL SERVIDOR
# ==============================================================================
APP_ENV=production
DEBUG=false
SECRET_KEY=clave_criptografica_super_segura_para_firmar_jwt_de_minimo_32_caracteres
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=480

# ==============================================================================
# BASE DE DATOS TRANSACCIONAL Y DATA WAREHOUSE (PostgreSQL)
# ==============================================================================
DB_HOST=localhost
DB_PORT=5432
DB_USER=admin
DB_PASSWORD=tu_password_secreto
DB_NAME=analytics_db
DATABASE_URL=postgresql+psycopg2://admin:tu_password_secreto@localhost:5432/analytics_db

# ==============================================================================
# USUARIO ADMINISTRADOR POR DEFECTO
# ==============================================================================
DEFAULT_ADMIN_USER=admin
DEFAULT_ADMIN_PASSWORD=Admin123!
DEFAULT_ADMIN_ROLE=Admin

# ==============================================================================
# SIMULADORES Y FUENTES DE DATOS INDUSTRIALES (Release 1 - 7)
# ==============================================================================
SOURCE_APIS_URL=http://localhost:8000
BACKEND_CORE_URL=http://localhost:8001
FRONTEND_PORT=5173
STREAMLIT_PORT=8501
DBT_DOCS_PORT=8080

# ==============================================================================
# SERVICIOS DE NUBE Y MIGRACIÓN (Opcional - Google Cloud / MongoDB)
# ==============================================================================
GCP_PROJECT_ID=prometheus-engineering-prod
GCS_BUCKET_NAME=prometheus-artifacts-prod
GOOGLE_APPLICATION_CREDENTIALS=/home/ingen/engineering_platform/config/gcp-service-account.json
MONGO_URI=mongodb+srv://prometheus_admin:SuperMongoPass@cluster0.abcde.mongodb.net/prometheus_docs?retryWrites=true&w=majority
```

---

## 3. Despliegue Paso a Paso en Entorno Local / WSL

### Paso 1: Configurar la Base de Datos PostgreSQL
```bash
# Iniciar servicio PostgreSQL si no está activo
sudo service postgresql status || sudo service postgresql start

# Crear usuario y base de datos analítica
sudo -u postgres psql -c "CREATE USER admin WITH PASSWORD 'tu_password_secreto' SUPERUSER;"
sudo -u postgres psql -c "CREATE DATABASE analytics_db OWNER admin;"
```

### Paso 2: Configurar el Entorno Virtual Python y Dependencias
```bash
cd /home/ingen/engineering_platform

# Crear entorno virtual si no existe
python3 -m venv venv
source venv/bin/activate

# Instalar requerimientos del core backend, dbt y ciencia de datos
pip install -r requirements.txt
```

### Paso 3: Inicializar Esquemas y Pipeline ETL Inicial
```bash
source venv/bin/activate

# Ejecutar script de inicialización de esquemas (raw, curated, app, audit)
python -m backend.main --init-only

# Ejecutar pipeline dbt para compilar modelos analíticos y marts
cd /home/ingen/engineering_platform/dbt/engineering_platform
dbt run --profiles-dir /home/ingen/.dbt
cd /home/ingen/engineering_platform
```

### Paso 4: Instalar y Compilar el Frontend React
```bash
cd /home/ingen/engineering_platform/frontend
npm install
npm run build
cd ..
```

### Paso 5: Levantamiento Integral de la Plataforma
Utilice el script automatizado o levante los demonios en sus respectivos puertos:

```bash
# 1. API de Simuladores Industriales (Puerto 8000)
source venv/bin/activate
nohup python -m source_apis.main > logs_source_apis.log 2>&1 &

# 2. Core API FastAPI (Puerto 8001)
nohup python -m backend.main > logs_backend.log 2>&1 &

# 3. Documentación y Linaje dbt (Puerto 8080)
nohup dbt docs serve --project-dir /home/ingen/engineering_platform/dbt/engineering_platform --profiles-dir /home/ingen/.dbt --port 8080 --no-browser > logs_dbt.log 2>&1 &

# 4. Dashboard Analítico Streamlit (Puerto 8501)
nohup streamlit run /home/ingen/engineering_platform/analytics/dashboard.py --server.port 8501 --server.headless true > logs_streamlit.log 2>&1 &

# 5. Frontend Web React (Puerto 5173)
cd /home/ingen/engineering_platform/frontend
nohup npm run dev -- --host 0.0.0.0 --port 5173 > logs_frontend.log 2>&1 &
```

---

## 4. Despliegue con Docker y Docker Compose

La plataforma cuenta con archivos `Dockerfile` optimizados para despliegue en contenedores:

```bash
cd /home/ingen/engineering_platform

# Construir y levantar todo el ecosistema de microservicios
docker compose up -d --build

# Verificar estado de contenedores
docker compose ps
```

### Servicios orquestados por Docker Compose:
- **`postgres`:** Base de datos relacional y Data Warehouse (`:5432`).
- **`source_apis`:** Ingesta y simuladores SCADA/P6/ERP (`:8000`).
- **`backend`:** API FastAPI con autenticación y modelos ML (`:8001`).
- **`frontend`:** Servidor Nginx con el bundle compilado de React (`:5173`).
- **`streamlit`:** Panel exploratorio de datos de ingeniería (`:8501`).

---

## 5. Verificación de Salud de los Servicios

Una vez desplegada la plataforma, ejecute las siguientes comprobaciones de estado:

```bash
# 1. Verificar puertos escuchando
ss -tulpn | grep -E ':(5173|8000|8001|8080|8501|5432)'

# 2. Comprobar salud del Core API
curl -s http://localhost:8001/api/v1/health | jq .

# 3. Validar autenticación de administrador
curl -s -X POST http://localhost:8001/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"Admin123!"}' | jq .
```

---

## 6. Procedimiento de Reversión (Rollback)

En caso de fallo crítico durante una actualización:
1. **Frontend:** Ejecute `git checkout main -- frontend/src/` y recompile con `npm run build`.
2. **Base de Datos:** Restaure el snapshot previo desde la carpeta de backups:
   ```bash
   PGPASSWORD=tu_password_secreto pg_restore -h localhost -U admin -d analytics_db --clean backup_pre_migration.dump
   ```
3. **Servicios:** Reinicie los demonios ejecutando `pkill -f "python -m backend.main"` y volviendo a lanzar el proceso.
