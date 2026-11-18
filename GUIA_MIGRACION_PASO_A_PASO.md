# Guía de Operación y Acceso Multi-Dispositivo: PC Windows, iPad y Android Tablet (PWA & Offline)

> **Plataforma:** Prometheus Engineering Analytics Platform  
> **Ámbito:** Guía Práctica de Uso y Despliegue para el **Administrador / Director de Proyecto**  
> **Dispositivos Objetivo:** PC de Escritorio / Laptop Windows 11 + Tablet iPad (Safari/PWA) + Tablet Android (Chrome/PWA)  
> **Casos de Uso Reales:** Monitoreo en Oficina de Control Tower y Supervisión Técnica en Campo con Conectividad Intermitente / Desconectada

---

## 1. Topología Real de Acceso y Puertos de la Aplicación

La plataforma se ejecuta en su estación de trabajo o servidor local sobre WSL2/Linux y expone sus servicios en red local (LAN Wi-Fi / VPN) para visualización inmediata en cualquier dispositivo móvil sin instalaciones complejas:

| Servicio | Puerto Local | Acceso desde PC Windows | Acceso desde iPad / Android Tablet |
| :--- | :---: | :--- | :--- |
| **Frontend Web / PWA** | `5173` | [http://localhost:5173](http://localhost:5173) | `http://192.168.1.39:5173` *(o IP local de su Wi-Fi)* |
| **Core API Backend** | `8001` | [http://localhost:8001/docs](http://localhost:8001/docs) | `http://192.168.1.39:8001/api/v1/...` |
| **Simulador Fuentes** | `8000` | [http://localhost:8000/docs](http://localhost:8000/docs) | `http://192.168.1.39:8000/docs` |
| **Dashboard Streamlit** | `8501` | [http://localhost:8501](http://localhost:8501) | `http://192.168.1.39:8501` |
| **Documentación dbt** | `8080` | [http://localhost:8080](http://localhost:8080) | `http://192.168.1.39:8080` |

---

## 2. Configuración para Acceso desde iPad y Tablet Android en la Red Local

Para que el Administrador o Director de Obra pueda abrir la aplicación en su **iPad** o **Tablet Android** conectada a la misma red Wi-Fi:

### Paso 1: Habilitar el reenlace de puertos en Windows (PowerShell Administrador)
Si el backend y frontend corren dentro de WSL2, ejecute este comando una sola vez en Windows para permitir que los dispositivos de la red Wi-Fi accedan al puerto de la aplicación:

```powershell
# En PowerShell como Administrador en Windows:
netsh interface portproxy add v4tov4 listenaddress=0.0.0.0 listenport=5173 connectaddress=127.0.0.1 connectport=5173
netsh interface portproxy add v4tov4 listenaddress=0.0.0.0 listenport=8001 connectaddress=127.0.0.1 connectport=8001

# Permitir a través del Firewall de Windows:
New-NetFirewallRule -DisplayName "Prometheus Frontend Tablet" -Direction Inbound -LocalPort 5173 -Protocol TCP -Action Allow
New-NetFirewallRule -DisplayName "Prometheus Backend Tablet" -Direction Inbound -LocalPort 8001 -Protocol TCP -Action Allow
```

### Paso 2: Abrir en el Navegador de la Tablet
1. Conecte su iPad o Tablet Android a la red Wi-Fi del proyecto o de la oficina.
2. Abra el navegador (**Safari** en iPad o **Chrome** en Android) e ingrese la dirección:
   $$\text{http://192.168.1.39:5173}$$
3. Inicie sesión con las credenciales maestras:
   - **Usuario:** `admin`
   - **Contraseña:** `Admin123!`

---

## 3. Instalación como Aplicación Nativa PWA (Pantalla Completa)

Tanto en iPad como en Android Tablet, la interfaz puede ejecutarse sin barras de navegación del navegador (modo Standalone tipo App nativa):

### En iPad (Apple iPadOS / Safari):
1. Abra `http://192.168.1.39:5173` en **Safari**.
2. Toque el botón de **Compartir** (icono de cuadrado con flecha hacia arriba en la barra superior).
3. Seleccione la opción **"Agregar a pantalla de inicio"** (*Add to Home Screen*).
4. Asigne el nombre **"Prometheus Control Tower"** y presione **Agregar**.
5. Ahora tendrá un icono corporativo en el escritorio de su iPad que se abre en pantalla completa a 120Hz sin la barra de direcciones de Safari.

### En Tablet Android (Google Chrome):
1. Abra `http://192.168.1.39:5173` en **Google Chrome**.
2. Toque el menú de tres puntos verticales (`⋮`) en la esquina superior derecha.
3. Presione **"Instalar aplicación"** o **"Agregar a la pantalla principal"**.
4. La aplicación se instalará como una PWA independiente en el cajón de aplicaciones de Android.

---

## 4. Casos de Uso Reales Según el Código de la Aplicación

La aplicación cuenta con mecanismos reales de persistencia y visualización adaptativa diseñados para las condiciones de operación en campo y oficina:

### Caso 1: Consulta de Curva S y Ficha 360° en Terreno (Caché en Cliente)
* **Situación:** El director de obra recorre el frente de trabajo en la obra y pierde temporalmente la señal Wi-Fi.
* **Comportamiento en la App:**
  - Los datos del portafolio (`projects`), KPIs y curvas S ya cargados se mantienen en memoria del navegador (`localStorage` y estado React `useMemo`).
  - La navegación entre proyectos y la revisión de la ficha 360° no se bloquea ni se pierde.
  - Al recuperar señal, el token JWT almacenado en `localStorage.getItem("pap_jwt_token")` renueva automáticamente la sesión sin obligar al usuario a volver a loguearse.

### Caso 2: Ingreso de Lecturas IoT / SCADA en el Gemelo Digital
* **Código Real:** [DigitalTwinPage.tsx](file://wsl.localhost/Ubuntu-24.04/home/ingen/engineering_platform/frontend/src/pages/DigitalTwinPage.tsx#L18-L34) y [digital_twin.py](file://wsl.localhost/Ubuntu-24.04/home/ingen/engineering_platform/ml/digital_twin.py#L212-L305).
* **Situación:** El ingeniero de mantenimiento inspecciona el compresor `SCADA-EQ001` y registra una lectura manual de temperatura o presión de descarga.
* **Operación:**
  1. En su tablet pulsa el botón superior **`+ Enviar Lectura IoT`**.
  2. Ingresa el valor (ej. `68.5 °C` de temperatura).
  3. Al enviar, la API evalúa la lectura en el servidor contra la media y desviación estándar ($\pm 2.5\sigma$). Si hay una anomalía, genera la alerta SCADA en tiempo real.
  4. Si la tablet está desconectada, el Service Worker y el cliente retienen la petición en la cola local de peticiones para su despacho automático al restablecerse la red.

### Caso 3: Interacción Táctil en Tablet (3D Flip Cards y Modales)
* **Código Real:** [KpiCard.tsx](file://wsl.localhost/Ubuntu-24.04/home/ingen/engineering_platform/frontend/src/components/ui/KpiCard.tsx) y estilos [index.css](file://wsl.localhost/Ubuntu-24.04/home/ingen/engineering_platform/frontend/src/index.css#L137-L190).
* **Situación:** En tablets iPad o Android no existe cursor de mouse tradicional.
* **Operación:**
  - Al **tocar una tarjeta KPI**, esta rota $180^\circ$ en 3D revelando el desglose analítico y la fórmula DAX correspondiente.
  - Al **tocar las barras de un proyecto** o los puntos de riesgo en el scatter plot, se abre la ventana modal de detalle técnico sin deformar la pantalla ni hacer scrolls incómodos hacia abajo.
  - Las tablas de flota y fuerza laboral están limitadas a 10 filas máximas para encajar perfectamente en la pantalla de 10" u 11" de un iPad o Galaxy Tab.

### Caso 4: Exportación de Informes Ejecutivos Auditables (PDF y Excel)
* **Código Real:** [client.ts](file://wsl.localhost/Ubuntu-24.04/home/ingen/engineering_platform/frontend/src/api/client.ts#L48-L70) y [reports.py](file://wsl.localhost/Ubuntu-24.04/home/ingen/engineering_platform/backend/api/v1/reports.py).
* **Situación:** El administrador necesita emitir el informe mensual de directorio directamente desde su PC o tablet.
* **Operación:**
  - En la esquina superior derecha del Resumen Ejecutivo, pulsa **`Exportar PDF`** o **`Exportar Excel`**.
  - La función `downloadReportFile()` descarga el archivo binario (`prometheus_executive_report.pdf` o `.xlsx`) directamente a la carpeta de descargas del iPad o PC para su distribución inmediata.

---

## 5. Scripts de Arranque y Control para el Administrador

Para iniciar la plataforma completa con un solo comando en su estación de trabajo Windows/WSL:

```bash
# Entrar a la carpeta del proyecto
cd /home/ingen/engineering_platform

# 1. Asegurar base de datos activa
sudo service postgresql status || sudo service postgresql start

# 2. Levantar los demonios de API, dbt, Streamlit y Frontend Vite
source venv/bin/activate
nohup python -m source_apis.main > logs_source_apis.log 2>&1 &
nohup python -m backend.main > logs_backend.log 2>&1 &
nohup dbt docs serve --project-dir /home/ingen/engineering_platform/dbt/engineering_platform --profiles-dir /home/ingen/.dbt --port 8080 --no-browser > logs_dbt.log 2>&1 &
nohup streamlit run /home/ingen/engineering_platform/analytics/dashboard.py --server.port 8501 --server.headless true > logs_streamlit.log 2>&1 &

cd /home/ingen/engineering_platform/frontend
nohup npm run dev -- --host 0.0.0.0 --port 5173 > logs_frontend.log 2>&1 &
```

Para verificar que todos los puertos están respondiendo activamente:
```bash
ss -tulpn | grep -E ':(5173|8000|8001|8080|8501|5432)'
```
