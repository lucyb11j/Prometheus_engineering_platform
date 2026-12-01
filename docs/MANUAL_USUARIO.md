# Manual de Usuario — Prometheus Analytics Platform (PAP)

> **Entregable PMBOK:** D-08 (Manuales y Transición Operativa)  
> **Versión:** 1.2 · **Fecha:** 2026-12-01  
> **Audiencia:** Ejecutivos (C-Level), Directores de Obra, Analistas PMO, Ingenieros de Confiabilidad/SCADA y Administradores.

---

## 1. Acceso, Autenticación y Seguridad (JWT + MFA + RBAC/RLS)

1. Ingrese a la URL del portal web (entorno local: `http://localhost:5173`).
2. Autentíquese con su **usuario** y **contraseña**.
   - Si su cuenta tiene **MFA TOTP (FR-001)** activo, ingrese el código temporal de 6 dígitos de su aplicación autenticadora (Google/Microsoft Authenticator).
   - La sesión utiliza un **Access Token** de corta duración (60 min) y un **Refresh Token** en cookie `HttpOnly` con renovación automática.
3. Al finalizar, pulse **Cerrar sesión** en la parte inferior de la barra lateral: esto revoca inmediatamente sus tokens en la base de datos (`app.revoked_tokens`).

### Matriz de Permisos por Rol (RBAC) y Row-Level Security (RLS)
| Rol | Dashboards EVM / Operaciones / ML / Twin | Exportación PDF/Excel/CSV | Fuentes & ETL | Administración Usuarios |
| :--- | :---: | :---: | :---: | :---: |
| **Admin** | Acceso global | Sí | Sí (ejecutar y registrar) | Sí (CRUD + RLS) |
| **Executive / Director** | Acceso global (o proyectos asignados RLS) | Sí | Lectura historial | No |
| **Analyst** | Proyectos asignados (RLS) o globales | Sí | Lectura historial | No |
| **Engineer** | Proyectos asignados (RLS) + Ingesta SCADA | No | Sí (ejecutar y probar) | No |

---

## 2. Guía de Módulos del Control Tower

### 2.1 Resumen Ejecutivo (`#/dashboard`)
- **Tarjetas KPI 3D Interactivas:** Pase el cursor, haga clic o presione `Enter` sobre cualquier tarjeta para ver el desglose analítico y la fórmula EVM estándar PMI:
  - `EV = PV × SPI` (Valor Ganado)
  - `CPI = EV / AC` (Índice de Desempeño de Costos)
  - `CV = EV - AC` (Variación de Costo; negativo indica sobrecosto)
  - `EAC = MAX(AC, BAC / CPI)` (Estimación a la Conclusión)
  - `ETC = MAX(EAC - AC, 0)` · `VAC = BAC - EAC` · `TCPI = (BAC - EV) / (BAC - AC)`
- **Semáforo Compuesto:** Un proyecto se clasifica según `MIN(SPI, CPI)`:
  - **On Track (Verde):** ambos índices `>= 0.95`
  - **At Risk (Naranja):** mínimo entre `0.85` y `0.94`
  - **Critical (Rojo):** cualquiera `< 0.85`
- **Interactividad:** Haga clic en cualquier barra de *Presupuesto vs Costo Real* para abrir el resumen rápido y navegar a la **Ficha 360°** del proyecto (Curva S, costos mensuales, proveedores, riesgos y personal).
- **Exportación (FR-070):** Botones **Exportar CSV**, **Exportar Excel (.xlsx)** y **Exportar PDF** en la esquina superior derecha.

### 2.2 Operaciones: Costos & Riesgos (`#/operations`)
- **Pestaña Costos:** Comparativa Planificado vs Real por proveedor/contratista (clic en barra para detalle del contratista). También dispone de desglose WBS vía `/api/v1/analytics/wbs-costs` y Cash-Flow vía `/api/v1/analytics/cashflow`.
- **Pestaña Riesgos:** Incluye **Matriz Heatmap 5×5 (Probabilidad × Severidad ISO 31000)** y mapa de dispersión (Días de retraso vs Impacto financiero). Haga clic en cualquier punto para ver la ficha completa del riesgo.

### 2.3 Activos, Mantenimiento & Fuerza Laboral (`#/assets`)
- **Mantenimiento (ISO 14224):** Visualiza **Disponibilidad real** sobre la ventana observada, **MTTR**, **MTBF**, ratio Preventivo/Correctivo (PM/CM), costos O&M y estimación de horómetro/combustible.
- **Fuerza Laboral:** Visualiza colaboradores activos, **tasa de utilización**, horas hombre, **horas extra (>160h/mes)**, **costo laboral estimado** y productividad por departamento.

### 2.4 Analítica Predictiva & ML (`#/forecasting`)
- Proyecciones EAC con bandas de confianza superior e inferior (95%), retraso estimado con duración real de proyecto, tabla de fallas de equipos con **MTTR, MTBF y RUL estimado (días)**, Risk Scoring EMV y monitoreo de modelos **Random Forest (K-Fold CV sin data leakage)** e **Isolation Forest SCADA**.
- Roles `Admin`/`Engineer` pueden pulsar **Reentrenar ML** para recalibrar artefactos versionados.

### 2.5 Simulación & AI Copilot (`#/advanced`)
- **Monte Carlo (2,000 iteraciones):** Distribución estocástica P10/P50/P80/P90 y análisis Tornado de sensibilidad.
- **What-If & Optimización Lineal (`scipy.linprog`):** Asignación óptima de presupuesto de contingencia hacia los proyectos de mayor urgencia.
- **Prometheus Copilot:** Consultas en lenguaje natural respaldadas por consultas en vivo al Data Warehouse.

### 2.6 Gemelo Digital & Telemetría SCADA (`#/digital-twin`)
- Simulador de estrés operativo (carga `%` y delta de temperatura `°C`), series multi-sensor por activo, salud por sitio (ventana móvil de 30 días) e ingesta de lecturas IoT en vivo.

### 2.7 Fuentes, ETL & Calidad (`#/sources-etl`) y Usuarios (`#/users`)
- Registro de conectores (CSV, Excel, Primavera XER, PostgreSQL, REST API) con cifrado Fernet automático de credenciales, prueba de conectividad, previsualización de filas, disparo de pipelines ETL y auditoría de reglas de calidad (`audit.data_quality_log`).
- Administración de cuentas, roles RBAC, alcance de proyectos RLS (`allowed_projects`) y bitácora de actividad.

---

## 3. Instalación como Aplicación PWA (Tablet / Móvil en Campo)
En navegadores compatibles (Chrome/Edge/Safari), seleccione **"Instalar aplicación" / "Añadir a pantalla de inicio"**. El Service Worker almacena en caché los recursos estáticos y el último snapshot de consultas analíticas para consulta con conectividad intermitente.
