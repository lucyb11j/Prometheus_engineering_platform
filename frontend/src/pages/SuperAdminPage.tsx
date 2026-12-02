import React, { useCallback, useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiRequest } from "../api/client";
import { ColumnDef, DataTable } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { LoadingState } from "../components/ui/LoadingState";
import { StatusBadge } from "../components/ui/StatusBadge";
import { AppIcons, DesignTokens, ThemeColors } from "../theme";
import { SuperAdminOverviewOut } from "../types/api";
import { formatModelMetrics } from "../utils/format";

type SuperAdminTab = "ingest" | "failures_timings" | "ml_dt" | "orgs";

export const SuperAdminPage: React.FC = () => {
  const [tab, setTab] = useState<SuperAdminTab>("ingest");
  const [data, setData] = useState<SuperAdminOverviewOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyAction, setBusyAction] = useState<string | null>(null);

  // Estado para subida directa de archivos CSV/Excel/XER
  const [uploadName, setUploadName] = useState("");
  const [uploadType, setUploadType] = useState("csv");
  const [uploadTarget, setUploadTarget] = useState("staging.erp_transactions");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  const loadOverview = useCallback(() => {
    setError(null);
    apiRequest<SuperAdminOverviewOut>("/superadmin/overview")
      .then((res) => setData(res))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  const handleFileUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      setError("Selecciona un archivo (.csv, .xlsx, .xer o .json)");
      return;
    }
    setBusyAction("upload");
    setError(null);
    setMessage(null);
    try {
      const b64 = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => {
          const raw = String(reader.result || "");
          const comma = raw.indexOf(",");
          resolve(comma >= 0 ? raw.slice(comma + 1) : raw);
        };
        reader.onerror = () => reject(new Error("No se pudo leer el archivo"));
        reader.readAsDataURL(selectedFile);
      });

      const res = await apiRequest<{ name: string; size_bytes: number; estimated_rows: number; uploaded_at: string }>(
        "/superadmin/upload-ingest",
        {
          method: "POST",
          body: JSON.stringify({
            name: uploadName || selectedFile.name,
            filename: selectedFile.name,
            source_type: uploadType,
            target_table: uploadTarget || null,
            content_base64: b64,
          }),
        }
      );
      setMessage(
        `Archivo '${res.name}' subido (${(res.size_bytes / 1024).toFixed(1)} KB, ~${res.estimated_rows} filas) y registrado el ${new Date(res.uploaded_at).toLocaleString()}.`
      );
      setUploadName("");
      setSelectedFile(null);
      loadOverview();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error subiendo archivo");
    } finally {
      setBusyAction(null);
    }
  };

  const handleRunEtl = async () => {
    setBusyAction("etl");
    setError(null);
    setMessage(null);
    try {
      const job = await apiRequest<{ job_id: string }>("/etl/run", {
        method: "POST",
        body: JSON.stringify({ mode: "api" }),
      });
      setMessage(`Pipeline ETL Medallion lanzado (Job ${job.job_id}).`);
      setTimeout(loadOverview, 2500);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error lanzando ETL");
    } finally {
      setBusyAction(null);
    }
  };

  const handleRetrainMl = async () => {
    setBusyAction("ml");
    setError(null);
    setMessage(null);
    try {
      const res = await apiRequest<{ execution_seconds: number }>("/superadmin/ml/retrain", { method: "POST" });
      setMessage(`Modelos Machine Learning (Champion/Challenger) reentrenados en ${res.execution_seconds}s.`);
      loadOverview();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error reentrenando modelos ML");
    } finally {
      setBusyAction(null);
    }
  };

  if (loading && !data) {
    return <LoadingState label="Cargando telemetría de plataforma SuperAdmin..." />;
  }

  const s = data?.summary;
  const RefreshIcon = AppIcons.actions.refresh;
  const PlayIcon = AppIcons.actions.play;

  const dataVerCols: ColumnDef<SuperAdminOverviewOut["data_verification"][number]>[] = [
    { key: "sys", header: "Sistema / Tabla Origen", render: (r) => <strong>{r.source_system}</strong> },
    { key: "rec", header: "Registros Cargados", render: (r) => r.records_synced.toLocaleString() },
    {
      key: "up",
      header: "Fecha Última Subida",
      render: (r) => (r.last_upload_at ? new Date(r.last_upload_at).toLocaleString() : "Sin registro"),
    },
    {
      key: "mod",
      header: "Última Modificación",
      render: (r) => (r.last_modified_at ? new Date(r.last_modified_at).toLocaleString() : "Sin registro"),
    },
    { key: "age", header: "Antigüedad", render: (r) => (r.age_hours != null ? `${r.age_hours} h` : "-") },
    { key: "st", header: "Estado", render: (r) => <StatusBadge value={r.status || "ONLINE"} /> },
  ];

  const sourceAuditCols: ColumnDef<SuperAdminOverviewOut["sources_audit"][number]>[] = [
    { key: "nm", header: "Fuente", render: (r) => <strong>{r.name}</strong> },
    { key: "tp", header: "Tipo", render: (r) => r.source_type },
    { key: "by", header: "Creado por", render: (r) => r.created_by },
    { key: "cr", header: "Fecha Creación", render: (r) => (r.created_at ? new Date(r.created_at).toLocaleString() : "-") },
    { key: "up", header: "Última Modificación", render: (r) => (r.updated_at ? new Date(r.updated_at).toLocaleString() : "-") },
    { key: "st", header: "Estado", render: (r) => <StatusBadge value={r.last_status || "ACTIVE"} /> },
  ];

  const orgCols: ColumnDef<SuperAdminOverviewOut["organizations_hierarchy"][number]>[] = [
    { key: "org", header: "Organización / Unidad", render: (r) => <strong>{r.organization}</strong> },
    {
      key: "adm",
      header: "Admins Asignados",
      render: (r) => (r.admins.length > 0 ? r.admins.join(", ") : "Sin Admin"),
    },
    { key: "tot", header: "Total Usuarios", render: (r) => `${r.active_users} / ${r.total_users} activos` },
    { key: "exec", header: "Executive", render: (r) => r.by_role.Executive || 0 },
    { key: "dir", header: "Director", render: (r) => r.by_role.Director || 0 },
    { key: "ana", header: "Analyst", render: (r) => r.by_role.Analyst || 0 },
    { key: "eng", header: "Engineer", render: (r) => r.by_role.Engineer || 0 },
    { key: "mfa", header: "Con MFA", render: (r) => r.mfa_enabled_users },
  ];

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16, flexWrap: "wrap", gap: 12 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 22 }}>Consola SuperAdmin — Plataforma, Ingesta, ML &amp; Gemelo Digital</h1>
          <p style={{ margin: "4px 0 0", fontSize: 13, color: "var(--text-muted)" }}>
            Gobernanza exclusiva SuperAdmin: verificación de fechas de carga/modificación, fallos, tiempos de ejecución y jerarquía Multi-Admin
          </p>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button className="btn" onClick={loadOverview}>
            <RefreshIcon size={14} /> Refrescar Telemetría
          </button>
          <button className="btn btn-primary" disabled={busyAction !== null} onClick={handleRunEtl}>
            <PlayIcon size={14} /> {busyAction === "etl" ? "Ejecutando ETL..." : "Ejecutar ETL Medallion"}
          </button>
        </div>
      </div>

      {message && <div className="card" style={{ borderColor: "var(--success)", color: "var(--success)", marginBottom: 14 }}>{message}</div>}
      {error && <div className="card" style={{ borderColor: "var(--danger)", color: "var(--danger)", marginBottom: 14 }}>{error}</div>}

      {s && (
        <div className="kpi-grid">
          <KpiCard
            label="Organizaciones & Admins"
            value={`${s.total_organizations} Orgs · ${s.total_admins} Admins`}
            hint={`${s.total_users} usuarios totales en plataforma`}
            tone="primary"
          />
          <KpiCard
            label="Incidencias de Plataforma"
            value={String(s.total_platform_issues)}
            hint={`DLQ: ${data?.platform_failures.dlq_unresolved ?? 0} · Cuarentena: ${data?.platform_failures.quarantined_records ?? 0}`}
            tone={s.total_platform_issues > 0 ? "danger" : "success"}
          />
          <KpiCard
            label="Tiempo Promedio ETL"
            value={`${s.avg_etl_duration_sec} s`}
            hint={`${s.active_cron_schedules} schedules Cron activos`}
            tone="primary"
          />
          <KpiCard
            label="Latencia ML (Drift Check)"
            value={`${s.ml_check_ms} ms`}
            hint={`Estado Drift: ${data?.ml_monitoring.drift_status || "HEALTHY"} (${data?.ml_monitoring.models_count ?? 0} modelos)`}
            tone={data?.ml_monitoring.drift_status === "HEALTHY" ? "success" : "warning"}
          />
          <KpiCard
            label="Gemelo Digital (Cómputo)"
            value={`${s.dt_compute_ms} ms`}
            hint={`Sensores Online: ${data?.digital_twin_monitoring.online_sensors ?? 0}/${data?.digital_twin_monitoring.total_assets ?? 0} · Latencia ${data?.digital_twin_monitoring.avg_latency_ms ?? 0}ms`}
            tone={(data?.digital_twin_monitoring.critical_assets ?? 0) > 0 ? "warning" : "success"}
          />
          <KpiCard
            label="Fallos Auth / Seguridad"
            value={String(data?.platform_failures.recent_auth_failures ?? 0)}
            hint="Intentos fallidos de login o MFA recientes"
            tone={(data?.platform_failures.recent_auth_failures ?? 0) > 5 ? "warning" : "success"}
          />
        </div>
      )}

      {/* Pestañas internas de la Consola SuperAdmin */}
      <div style={{ display: "flex", gap: 8, marginBottom: 16, flexWrap: "wrap" }}>
        <button className={`btn ${tab === "ingest" ? "btn-primary" : ""}`} onClick={() => setTab("ingest")}>
          1. Ingesta &amp; Fechas de Data
        </button>
        <button className={`btn ${tab === "failures_timings" ? "btn-primary" : ""}`} onClick={() => setTab("failures_timings")}>
          2. Fallos &amp; Tiempos ETL
        </button>
        <button className={`btn ${tab === "ml_dt" ? "btn-primary" : ""}`} onClick={() => setTab("ml_dt")}>
          3. Control Exclusivo ML &amp; Gemelo Digital
        </button>
        <button className={`btn ${tab === "orgs" ? "btn-primary" : ""}`} onClick={() => setTab("orgs")}>
          4. Jerarquía Multi-Admin &amp; Organizaciones
        </button>
      </div>

      {tab === "ingest" && data && (
        <div style={{ display: "grid", gap: 18 }}>
          <form className="card" onSubmit={handleFileUpload}>
            <h3 className="card-title">Subida Directa de Archivo e Ingesta (CSV / Excel / Primavera .XER / JSON)</h3>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: 10, alignItems: "end" }}>
              <div>
                <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 4 }}>Nombre de la carga</label>
                <input
                  className="input"
                  placeholder="Ej. Costos ERP Dic 2026"
                  value={uploadName}
                  onChange={(e) => setUploadName(e.target.value)}
                  required
                />
              </div>
              <div>
                <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 4 }}>Formato</label>
                <select className="select" value={uploadType} onChange={(e) => setUploadType(e.target.value)}>
                  <option value="csv">CSV</option>
                  <option value="excel">Excel (.xlsx)</option>
                  <option value="primavera_xer">Primavera P6 (.xer)</option>
                </select>
              </div>
              <div>
                <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 4 }}>Tabla Staging Destino</label>
                <select className="select" value={uploadTarget} onChange={(e) => setUploadTarget(e.target.value)}>
                  <option value="staging.erp_transactions">staging.erp_transactions</option>
                  <option value="staging.primavera_projects">staging.primavera_projects</option>
                  <option value="staging.primavera_activities">staging.primavera_activities</option>
                  <option value="staging.primavera_risks">staging.primavera_risks</option>
                  <option value="staging.maintenance_orders">staging.maintenance_orders</option>
                  <option value="staging.hr_attendance">staging.hr_attendance</option>
                </select>
              </div>
              <div>
                <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 4 }}>Archivo local</label>
                <input
                  className="input"
                  type="file"
                  accept=".csv,.xlsx,.xls,.xer,.json"
                  onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
                  required
                />
              </div>
              <button className="btn btn-primary" type="submit" disabled={busyAction !== null}>
                {busyAction === "upload" ? "Subiendo..." : "Subir e Ingestar"}
              </button>
            </div>
          </form>

          <div className="card">
            <h3 className="card-title">Verificación de Data — Fechas de Última Subida y Modificación por Sistema</h3>
            <DataTable rows={data.data_verification} columns={dataVerCols} keyExtractor={(r) => r.source_system} />
          </div>

          <div className="card">
            <h3 className="card-title">Auditoría de Fuentes Registradas (Autor, Creación y Modificación)</h3>
            <DataTable rows={data.sources_audit} columns={sourceAuditCols} keyExtractor={(r) => r.source_id} maxRows={8} />
          </div>
        </div>
      )}

      {tab === "failures_timings" && data && (
        <div style={{ display: "grid", gap: 18 }}>
          <div className="card">
            <h3 className="card-title">Tiempos de Ejecución por Etapa ETL (Segundos)</h3>
            <div style={{ width: "100%", height: 240 }}>
              <ResponsiveContainer>
                <BarChart data={data.etl_timings.slice(0, 12).reverse()} barCategoryGap={DesignTokens.charts.barCategoryGap}>
                  <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                  <XAxis dataKey="stage_name" tick={{ fontSize: 10 }} />
                  <YAxis unit="s" tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="duration_seconds" name="Duración (s)" fill={ThemeColors.brand.primary} maxBarSize={DesignTokens.charts.maxBarSize} radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="charts-grid-2">
            <div className="card">
              <h3 className="card-title">Fallos ETL &amp; Jobs Interrumpidos</h3>
              <DataTable
                rows={data.platform_failures.job_errors}
                columns={[
                  { key: "id", header: "Job", render: (r) => <strong>{String(r.job_id).slice(0, 14)}</strong> },
                  { key: "st", header: "Estado", render: (r) => <StatusBadge value={String(r.status)} /> },
                  { key: "by", header: "Actor", render: (r) => String(r.triggered_by || "-") },
                  { key: "err", header: "Detalle", render: (r) => String(r.error_message || "Interrumpido") },
                ]}
                keyExtractor={(r, idx) => String(r.job_id || idx)}
                emptyText="0 jobs fallidos o interrumpidos"
              />
            </div>

            <div className="card">
              <h3 className="card-title">Incidencias Recientes de Seguridad / Login</h3>
              <DataTable
                rows={data.platform_failures.auth_errors}
                columns={[
                  { key: "u", header: "Usuario", render: (r) => <strong>{r.username}</strong> },
                  { key: "a", header: "Evento", render: (r) => <StatusBadge value={r.action || "ERROR"} /> },
                  { key: "d", header: "Motivo", render: (r) => r.details || r.action },
                  { key: "t", header: "Fecha", render: (r) => (r.created_at ? new Date(r.created_at).toLocaleString() : "-") },
                ]}
                keyExtractor={(r) => r.audit_id}
                emptyText="0 incidencias de autenticación"
              />
            </div>
          </div>
        </div>
      )}

      {tab === "ml_dt" && data && (
        <div style={{ display: "grid", gap: 18 }}>
          <div className="card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12, flexWrap: "wrap", gap: 10 }}>
              <div>
                <h3 className="card-title" style={{ margin: 0 }}>Control de Modelos Machine Learning &amp; Historial de Runs</h3>
                <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
                  Latencia check drift: {data.ml_monitoring.inference_check_ms} ms · Drift score: {data.ml_monitoring.avg_drift_score}
                </span>
              </div>
              <button className="btn btn-primary" disabled={busyAction !== null} onClick={handleRetrainMl}>
                <RefreshIcon size={14} /> {busyAction === "ml" ? "Reentrenando ML..." : "Reentrenar Modelos ML (Solo SuperAdmin)"}
              </button>
            </div>
            <DataTable
              rows={data.ml_monitoring.run_history}
              columns={[
                { key: "id", header: "Run ID", render: (r) => <strong>{r.run_id}</strong> },
                { key: "alg", header: "Algoritmo Ganador", render: (r) => r.algorithm },
                { key: "n", header: "Muestras", render: (r) => r.sample_count },
                { key: "m", header: "Métricas Out-of-Sample", render: (r) => formatModelMetrics(r.metrics) },
                { key: "dt", header: "Entrenado", render: (r) => new Date(r.trained_at).toLocaleString() },
              ]}
              keyExtractor={(r, idx) => `${r.run_id}-${idx}`}
              maxRows={8}
            />
          </div>

          <div className="card">
            <h3 className="card-title">Telemetría Técnica del Gemelo Digital SCADA (Exclusivo SuperAdmin)</h3>
            <div className="kpi-grid" style={{ marginBottom: 0 }}>
              <KpiCard label="Tiempo Cómputo Snapshot" value={`${data.digital_twin_monitoring.snapshot_compute_ms} ms`} tone="primary" />
              <KpiCard label="Salud Media Gemelo" value={`${data.digital_twin_monitoring.avg_twin_health}%`} tone="success" />
              <KpiCard
                label="Alertas SCADA / Reconocidas"
                value={`${data.digital_twin_monitoring.active_scada_alerts} / ${data.digital_twin_monitoring.acknowledged_alerts}`}
                tone="warning"
              />
              <KpiCard label="Sitios GPS Activos" value={String(data.digital_twin_monitoring.connected_sites)} tone="primary" />
            </div>
          </div>
        </div>
      )}

      {tab === "orgs" && data && (
        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12, flexWrap: "wrap", gap: 10 }}>
            <div>
              <h3 className="card-title" style={{ margin: 0 }}>Mapa Jerárquico Multi-Admin por Organización</h3>
              <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
                Cada Admin administra únicamente los usuarios subordinados (Executive, Director, Analyst, Engineer) de su organización.
              </span>
            </div>
          </div>
          <DataTable rows={data.organizations_hierarchy} columns={orgCols} keyExtractor={(r) => r.organization} />
        </div>
      )}
    </div>
  );
};
export default SuperAdminPage;
