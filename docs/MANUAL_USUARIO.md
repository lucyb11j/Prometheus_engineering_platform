# Manual de Usuario — Prometheus Analytics Platform (PAP)

> **Entregable PMBOK:** D-08 (Manuales y Transición Operativa)  
> **Versión:** 2.0 · **Fecha:** 2026-12-01  
> **Audiencia:** SuperAdmins, Administradores por Organización, Ejecutivos (C-Level), Directores de Obra, Analistas PMO e Ingenieros de Confiabilidad/SCADA.

---

## 1. Acceso, Autenticación y Seguridad (JWT + MFA + RBAC Multi-Admin + RLS)

1. Ingrese a la URL del portal web (entorno local: `http://localhost:5173`).
2. Autentíquese con su **usuario** y **contraseña** en `/login`:
   - Si su cuenta tiene **MFA TOTP (FR-001 / RFC 6238)** activo, ingrese el código temporal de 6 dígitos de su aplicación autenticadora (Google/Microsoft Authenticator).
   - La sesión utiliza un **Access Token** de 60 minutos y un **Refresh Token** de 7 días en cookie `HttpOnly` con rotación automática.
3. En la barra superior puede alternar entre **Modo Claro** y **Modo Oscuro (Control Room)**, revisar el **Centro de Alertas** y gestionar su perfil/MFA.
4. Al finalizar, pulse **Cerrar sesión**: sus tokens se revocan inmediatamente en `app.revoked_tokens`.

### Matriz de Permisos por Rol (RBAC), Organización y RLS

| Rol | Organización / RLS | Dashboards EVM, Operac., ML & Twin | Exportación PDF/Excel/CSV | Fuentes, ETL, Reentrenar ML & Controles SCADA | Gestión de Usuarios | Consola SuperAdmin (`/superadmin`) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **`SuperAdmin`** | **Global** (`Platform Global`) | Acceso global | Sí | **Sí (exclusivo UI)** — Subida de archivos, ETL, DLQ, Reentrenar ML, Ingesta IoT y Cierre Alertas | **Sí (Global)** — Crea/gestiona múltiples `Admin` por organización y todos los roles | **Sí (Exclusivo)** |
| **`Admin`** | **Solo su `organization`** | Acceso global de su organización | Sí | Lectura y monitoreo | **Sí (Solo su org)** — Crea/edita/desactiva `Executive`, `Director`, `Analyst` y `Engineer` + RLS. No puede crear `Admin`/`SuperAdmin` ni ver otras organizaciones. | No (`403`) |
| **`Executive`** | Proyectos asignados (RLS) o global | Resumen, Ficha 360°, ML, Simulación/Copilot | Sí | No | No | No |
| **`Director`** | Proyectos asignados (RLS) o global | Resumen, Ficha 360°, Operaciones, Activos, ML, Simulación | Sí | No | No | No |
| **`Analyst`** | Proyectos asignados (RLS) o global | Resumen, Ficha 360°, Operaciones, Activos, ML, Simulación | Sí | Lectura historial | No | No |
| **`Engineer`** | Proyectos asignados (RLS) o global | Resumen, Ficha 360°, Operaciones, Activos, ML, Gemelo Digital (lectura) | No | Lectura historial | No | No |

---

## 2. Guía de Módulos del Control Tower

### 2.1 Resumen Ejecutivo (`/dashboard`) y Ficha 360° (`/projects/:projectId`)
- **Tarjetas KPI 3D Interactivas:** Pase el cursor, haga clic o presione `Enter` sobre cualquier tarjeta para girar el reverso y auditar descripción, dato clave y fórmula EVM estándar PMI (sin desborde visual gracias al layout CSS Grid):
  - `EV = PV × SPI` · `CPI = EV / AC` · `CV = EV - AC`
  - `EAC = MAX(AC, BAC / CPI)` · `ETC = MAX(EAC - AC, 0)` · `VAC = BAC - EAC` · `TCPI = (BAC - EV) / (BAC - AC)`
- **Semáforo Compuesto:** Clasificado por `MIN(SPI, CPI)` — **On Track** (`>= 0.95`), **At Risk** (`0.85–0.94`), **Critical** (`< 0.85`).
- **Drill-Down 360°:** Haga clic en cualquier barra de *Presupuesto vs Costo Real* para abrir la **Ficha 360°** (`/projects/:projectId`) con Curva S, costos mensuales, proveedores, riesgos y personal.
- **Exportación (FR-070):** Botones **Exportar CSV**, **Exportar Excel (.xlsx)** y **Exportar PDF** respetando los filtros globales activos.

### 2.2 Operaciones: Costos & Riesgos (`/operations`)
- **Pestaña Costos:** Comparativa Planificado vs Real por proveedor/contratista, **gráfico divergente de Varianza de Costo por Paquete WBS** (`/api/v1/analytics/wbs-costs`) y resumen de Cash-Flow (`/api/v1/analytics/cashflow`).
- **Pestaña Riesgos:** **Matriz Heatmap 5×5 (Probabilidad × Severidad ISO 31000)** y gráfico de dispersión (Días de retraso vs Impacto financiero) con modal interactivo.

### 2.3 Activos, Mantenimiento & Fuerza Laboral (`/assets`)
- **Mantenimiento (ISO 14224):** Disponibilidad real, **MTTR**, **MTBF**, ratio Preventivo/Correctivo (PM/CM), intervenciones coloreadas por severidad, costos O&M y estimación de horómetro/combustible.
- **Fuerza Laboral:** Colaboradores activos, tasa de utilización, horas hombre, horas extra (`>160h/mes`), costo laboral estimado y productividad por departamento.

### 2.4 Analítica Predictiva & ML (`/forecasting`)
- Proyecciones EAC con **Holt-Winters Damped Trend** y bandas de confianza (95%), retraso estimado, fallas de equipos (**MTTR, MTBF y RUL estimado en días**), Risk Scoring EMV y monitoreo de modelos **AutoML Champion/Challenger (`RandomForest` vs `GradientBoosting`, K-Fold CV sin data leakage)** e **Isolation Forest SCADA** con historial persistente (`run_history`).
- **Exclusivo `SuperAdmin`:** Botón **Reentrenar ML** para recalibrar artefactos y registrar nueva corrida.

### 2.5 Simulación & AI Copilot (`/advanced`)
- **Monte Carlo (2,000 iteraciones):** Distribución estocástica P10/P50/P80/P90 y **Análisis Tornado de Sensibilidad** calculado sobre el costo remanente real (**ETC**).
- **What-If & Optimización Lineal (`scipy.linprog`):** Asignación óptima de presupuesto de contingencia hacia proyectos prioritarios.
- **Prometheus Copilot (TF-IDF RAG):** Consultas en lenguaje natural respaldadas por recuperación vectorial sobre hechos en vivo del Data Warehouse.

### 2.6 Gemelo Digital & Telemetría SCADA (`/digital-twin`)
- **Mapa Geográfico Interactivo (Leaflet):** Muestra los sitios operativos con coordenadas GPS nativas (`dim_location`), tiles adaptativos Claro/Oscuro, ajuste automático de zoom y popups con salud operativa.
- **Streaming WebSocket en Vivo (`WS LIVE`):** Actualización continua por WebSocket autenticado (`/api/v1/digital-twin/ws/telemetry`), simulador de estrés operativo (carga `%` y delta `°C`) y series multi-sensor por activo.
- **Exclusivo `SuperAdmin`:** Botones **Enviar Lectura IoT** y **Reconocer / Cerrar Alertas SCADA**.

### 2.7 Fuentes, ETL, Calidad & DLQ (`/sources-etl`)
- Catálogo de fuentes (CSV, Excel, Primavera XER, PostgreSQL, REST API) con cifrado Fernet, prueba de conectividad, previsualización, programación Cron, auditoría de calidad (`audit.data_quality_log`) y gestión de **Dead-Letter Queue (DLQ)** con reintentos. Las acciones de escritura y disparo ETL están reservadas a `SuperAdmin`.

### 2.8 Gestión de Usuarios Multi-Admin (`/users`)
- Visualiza **Organización**, **Admin / Gestor**, rol RBAC, proyectos permitidos (RLS), estado MFA y bitácora de auditoría.
- **`SuperAdmin`** puede crear `Admin` y `SuperAdmin` asignando cualquier organización.
- **`Admin`** gestiona únicamente a los usuarios subordinados (`Executive`, `Director`, `Analyst`, `Engineer`) de su propia organización.

### 2.9 Consola SuperAdmin (`/superadmin` — Exclusivo `SuperAdmin`)
1. **Ingesta & Verificación de Data:** Subida directa de archivos `.csv`, `.xlsx`, `.xls`, `.xer` y `.json` + auditoría de fechas de última subida, última modificación y conteo de registros por fuente.
2. **Fallos & Tiempos ETL:** Seguimiento de etapas fallidas, jobs interrumpidos, cuarentena, DLQ, errores de autenticación y tiempos de ejecución.
3. **ML & Gemelo Digital:** Latencias en milisegundos (`ml_check_ms`, `dt_compute_ms`), drift de modelos, reentrenamiento cronometrado y estado de sensores/alertas SCADA.
4. **Jerarquía Multi-Admin:** Resumen consolidado por organización (administradores asignados, cobertura MFA y distribución por tipo de usuario).

---

## 3. Aplicación PWA y Modo Offline en Campo

En Chrome/Edge/Safari seleccione **"Instalar aplicación" / "Añadir a pantalla de inicio"**:
- El Service Worker ([sw.js](file:///home/ingen/engineering_platform/frontend/public/sw.js)) almacena en caché los recursos estáticos y las respuestas analíticas recientes.
- Si pierde señal al enviar telemetría IoT, la **Cola Offline IndexedDB** ([offlineQueue.ts](file:///home/ingen/engineering_platform/frontend/src/utils/offlineQueue.ts)) encola las lecturas localmente y las sincroniza automáticamente al reconectarse.
