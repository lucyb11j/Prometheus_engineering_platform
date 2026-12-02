import React, { useCallback, useEffect, useState } from "react";
import { ArrowRight, Clock, Eye, GitBranch, Play, PlugZap, Plus, ShieldAlert } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiRequest } from "../api/client";
import { ColumnDef, DataTable } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { Modal } from "../components/ui/Modal";
import { RoleGuard } from "../components/ui/RoleGuard";
import { StatusBadge } from "../components/ui/StatusBadge";
import {
  ConnectionTestResult,
  DataQualityLogOut,
  DataSourceOut,
  EtlDlqEntryOut,
  EtlExecutionOut,
  EtlObservabilityOut,
  SourcePreviewResult,
  SyncStateOut,
} from "../types/api";
import { DesignTokens, ThemeColors } from "../theme";

export const SourcesEtlPage: React.FC = () => {
  const [sources, setSources] = useState<DataSourceOut[]>([]);
  const [syncState, setSyncState] = useState<SyncStateOut[]>([]);
  const [history, setHistory] = useState<EtlExecutionOut[]>([]);
  const [quality, setQuality] = useState<DataQualityLogOut[]>([]);
  const [obs, setObs] = useState<EtlObservabilityOut | null>(null);
  const [dlq, setDlq] = useState<EtlDlqEntryOut[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [preview, setPreview] = useState<SourcePreviewResult | null>(null);
  const [showRegisterModal, setShowRegisterModal] = useState(false);

  const [name, setName] = useState("");
  const [sourceType, setSourceType] = useState("csv");
  const [configPath, setConfigPath] = useState("");
  const [targetTable, setTargetTable] = useState("");
  const [schedName, setSchedName] = useState("");
  const [schedCron, setSchedCron] = useState("0 5 * * *");

  const refresh = useCallback(() => {
    Promise.all([
      apiRequest<DataSourceOut[]>("/sources"),
      apiRequest<SyncStateOut[]>("/etl/sync-state"),
      apiRequest<EtlExecutionOut[]>("/etl/history?limit=25"),
      apiRequest<DataQualityLogOut[]>("/etl/quality?limit=25"),
      apiRequest<EtlObservabilityOut>("/etl/observability"),
      apiRequest<EtlDlqEntryOut[]>("/etl/dlq?limit=30"),
    ])
      .then(([s, sy, h, q, ob, dlqRows]) => {
        setSources(s);
        setSyncState(sy);
        setHistory(h);
        setQuality(q);
        setObs(ob);
        setDlq(dlqRows);
      })
      .catch((err) => setError(err.message));
  }, []);

  const handleRetryDlq = async (dlqId: number) => {
    setError(null);
    try {
      const res = await apiRequest<EtlDlqEntryOut>(`/etl/dlq/${dlqId}/retry`, { method: "POST" });
      setMessage(`DLQ #${dlqId} reprocesado -> estado: ${res.status} (reintento ${res.retry_count}/${res.max_retries}).`);
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error reintentando DLQ");
    }
  };

  const handleSyncDlq = async () => {
    setError(null);
    try {
      const res = await apiRequest<{ imported_count: number }>("/etl/dlq/sync-quarantine", { method: "POST" });
      setMessage(`Sincronizados ${res.imported_count} registros desde cuarentena a la DLQ.`);
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error sincronizando cuarentena");
    }
  };

  const handleCreateSchedule = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/etl/schedules", {
        method: "POST",
        body: JSON.stringify({ name: schedName, cron_expression: schedCron, mode: "api", sla_deadline: "06:00" }),
      });
      setSchedName("");
      setSchedCron("0 5 * * *");
      setMessage("Schedule Cron registrado correctamente.");
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error creando schedule");
    }
  };

  const handleToggleSchedule = async (scheduleId: number) => {
    try {
      await apiRequest(`/etl/schedules/${scheduleId}/toggle`, { method: "PATCH" });
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error actualizando schedule");
    }
  };

  useEffect(() => {
    refresh();
  }, [refresh]);

  const handleRegisterSource = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setMessage(null);

    const connection_config: Record<string, string> =
      sourceType === "postgres"
        ? { connection_url: configPath }
        : sourceType === "rest_api"
        ? { base_url: configPath }
        : { file_path: configPath };
    if (targetTable) {
      connection_config.target_table = targetTable;
    }

    try {
      await apiRequest<DataSourceOut>("/sources", {
        method: "POST",
        body: JSON.stringify({ name, source_type: sourceType, connection_config }),
      });
      setName("");
      setConfigPath("");
      setTargetTable("");
      setShowRegisterModal(false);
      setMessage("Fuente registrada correctamente");
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error registrando fuente");
    }
  };

  const handleTest = async (sourceId: number) => {
    setError(null);
    try {
      const res = await apiRequest<ConnectionTestResult>(`/sources/${sourceId}/test-connection`, { method: "POST" });
      setMessage(`[${res.source_name}] ${res.ok ? "ONLINE" : "ERROR"} (${res.latency_ms} ms): ${res.detail}`);
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error probando conexión");
    }
  };

  const handlePreview = async (sourceId: number) => {
    setError(null);
    try {
      const res = await apiRequest<SourcePreviewResult>(`/sources/${sourceId}/preview?limit=10`, { method: "POST" });
      setPreview(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo previsualizar la fuente");
    }
  };

  const handleRunEtl = async () => {
    setError(null);
    try {
      const job = await apiRequest<{ job_id: string }>("/etl/run", {
        method: "POST",
        body: JSON.stringify({ mode: "api" }),
      });
      setMessage(`Pipeline ETL lanzado en segundo plano (Job: ${job.job_id})`);
      setTimeout(refresh, 2500);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error al lanzar ETL");
    }
  };

  const sourceCols: ColumnDef<DataSourceOut>[] = [
    { key: "name", header: "Fuente", render: (r) => <strong>{r.name}</strong> },
    { key: "type", header: "Conector", render: (r) => r.source_type },
    { key: "status", header: "Estado", render: (r) => <StatusBadge value={r.last_status} /> },
    {
      key: "actions",
      header: "Acciones",
      render: (r) => (
        <RoleGuard permission="sources:write" fallback={<span style={{ color: "var(--text-muted)" }}>Solo lectura</span>}>
          <div style={{ display: "flex", gap: 6 }}>
            <button className="btn" onClick={() => handleTest(r.source_id)}>
              <PlugZap size={13} /> Probar
            </button>
            {["csv", "excel", "postgres", "rest_api", "primavera_xer"].includes(r.source_type) && (
              <button className="btn" onClick={() => handlePreview(r.source_id)}>
                <Eye size={13} /> Preview
              </button>
            )}
          </div>
        </RoleGuard>
      ),
    },
  ];

  const etlCols: ColumnDef<EtlExecutionOut>[] = [
    { key: "stage", header: "Etapa", render: (r) => <strong>{r.stage_name}</strong> },
    { key: "st", header: "Estado", render: (r) => <StatusBadge value={r.status} /> },
    { key: "proc", header: "Registros", render: (r) => r.records_processed.toLocaleString() },
    { key: "dur", header: "Duración", render: (r) => (r.duration_seconds != null ? `${r.duration_seconds}s` : "-") },
  ];

  const dqCols: ColumnDef<DataQualityLogOut>[] = [
    { key: "tbl", header: "Tabla", render: (r) => r.table_name },
    { key: "chk", header: "Regla", render: (r) => r.check_name },
    { key: "st", header: "Estado", render: (r) => <StatusBadge value={r.status} /> },
    { key: "rate", header: "Pass Rate", render: (r) => (r.pass_rate != null ? `${(r.pass_rate * 100).toFixed(1)}%` : "-") },
  ];

  const totalSynced = syncState.reduce((acc, s) => acc + Number(s.records_synced || 0), 0);

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16, flexWrap: "wrap", gap: 12 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 22 }}>Fuentes de Datos Reales y Orquestación ETL</h1>
          <p style={{ margin: "3px 0 0", fontSize: 13, color: "var(--text-muted)" }}>
            Conectores activos, volumen sincronizado al Data Warehouse y auditoría de calidad de datos
          </p>
        </div>

        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <RoleGuard permission="sources:write">
            <button className="btn" onClick={() => setShowRegisterModal(true)}>
              <Plus size={15} /> Registrar Nueva Fuente
            </button>
          </RoleGuard>
          <RoleGuard permission="etl:run">
            <button className="btn btn-primary" onClick={handleRunEtl}>
              <Play size={15} /> Ejecutar Pipeline ETL
            </button>
          </RoleGuard>
        </div>
      </div>

      {message && <div className="card" style={{ borderColor: "var(--success)", color: "var(--success)", marginBottom: 14 }}>{message}</div>}
      {error && <div className="card" style={{ borderColor: "var(--danger)", color: "var(--danger)", marginBottom: 14 }}>{error}</div>}

      <div className="kpi-grid">
        <KpiCard
          label="Fuentes Conectadas"
          value={String(sources.length)}
          hint={`${sources.filter((s) => s.is_enabled).length} habilitadas`}
          tone="primary"
        />
        <KpiCard
          label="Registros Sincronizados"
          value={totalSynced.toLocaleString()}
          hint={`${syncState.length} sistemas origen`}
          tone="success"
        />
        <KpiCard
          label="Última Etapa ETL"
          value={history[0]?.status || "N/A"}
          hint={history[0]?.stage_name || "Sin ejecuciones"}
          tone={history[0]?.status === "SUCCESS" ? "success" : "warning"}
        />
        <KpiCard
          label="Reglas Calidad (DQ)"
          value={`${quality.filter((q) => q.status === "PASS").length} / ${quality.length} PASS`}
          tone={quality.some((q) => q.status !== "PASS") ? "warning" : "success"}
        />
        {obs && (
          <>
            <KpiCard
              label="Tasa de Rechazo (SLA < 1.5%)"
              value={`${obs.rejection_summary.rejection_rate_pct.toFixed(2)}%`}
              hint={`${obs.rejection_summary.total_rejected} rechazados / ${obs.quarantine_count} en cuarentena`}
              tone={obs.rejection_summary.within_sla ? "success" : "danger"}
            />
            <KpiCard
              label="Frescura Datos (SLA 06:00 AM)"
              value={`${obs.freshness.filter((f) => f.within_sla).length} / ${obs.freshness.length} en SLA`}
              hint={`${obs.schedules.filter((sc) => sc.is_enabled).length} schedules Cron activos`}
              tone={obs.freshness.every((f) => f.within_sla) ? "success" : "warning"}
            />
          </>
        )}
      </div>

      {/* Linaje Medallion Visual & dbt Docs */}
      {obs && obs.lineage_layers.length > 0 && (
        <div className="card" style={{ marginBottom: 18 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10, flexWrap: "wrap", gap: 8 }}>
            <h3 className="card-title" style={{ margin: 0, display: "inline-flex", alignItems: "center", gap: 6 }}>
              <GitBranch size={16} color={ThemeColors.brand.primary} /> Linaje de Datos Medallion &amp; dbt Docs
            </h3>
            <code style={{ fontSize: 11, background: ThemeColors.surface.muted, padding: "4px 8px", borderRadius: 6 }}>
              {obs.dbt_docs_command}
            </code>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
            {obs.lineage_layers.map((layer, idx) => (
              <React.Fragment key={layer.layer}>
                <div
                  style={{
                    flex: "1 1 180px",
                    padding: "10px 12px",
                    borderRadius: 8,
                    background: ThemeColors.surface.muted,
                    border: `1px solid ${ThemeColors.status.neutral.border}`,
                  }}
                >
                  <div style={{ fontSize: 12, fontWeight: 700, color: ThemeColors.brand.primary }}>{layer.label}</div>
                  <div style={{ fontSize: 18, fontWeight: 700, margin: "2px 0" }}>{layer.objects} objetos</div>
                  <div style={{ fontSize: 11, color: "var(--text-muted)" }}>{layer.description}</div>
                </div>
                {idx < obs.lineage_layers.length - 1 && <ArrowRight size={16} color={ThemeColors.text.muted} />}
              </React.Fragment>
            ))}
          </div>
        </div>
      )}

      {/* Primera vista: Gráfico de volumen sincronizado + Fuentes Registradas */}
      <div className="charts-grid-2">
        <div className="card">
          <h3 className="card-title">Registros Sincronizados por Sistema Origen</h3>
          <div style={{ width: "100%", height: 245 }}>
            <ResponsiveContainer>
              <BarChart data={syncState}>
                <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                <XAxis dataKey="source_system" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="records_synced" name="Registros Sincronizados" fill={ThemeColors.brand.primary} maxBarSize={DesignTokens.charts.maxBarSize} radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <h3 className="card-title">Catálogo de Conectores Registrados ({sources.length})</h3>
          <DataTable
            rows={sources}
            columns={sourceCols}
            keyExtractor={(r) => r.source_id}
            maxRows={6}
            modalTitle="Todas las Fuentes de Datos Registradas"
            emptyText="No hay fuentes registradas aún"
          />
        </div>
      </div>

      <div className="charts-grid-2">
        <div className="card">
          <h3 className="card-title">Historial de Ejecuciones ETL</h3>
          <DataTable
            rows={history}
            columns={etlCols}
            keyExtractor={(r) => r.execution_id}
            maxRows={6}
            modalTitle="Historial Completo de Ejecuciones ETL"
          />
        </div>
        <div className="card">
          <h3 className="card-title">Reglas de Calidad de Datos (DQ)</h3>
          <DataTable
            rows={quality}
            columns={dqCols}
            keyExtractor={(r) => r.check_id}
            maxRows={6}
            modalTitle="Detalle Completo de Reglas de Calidad (DQ)"
          />
        </div>
      </div>

      {/* Frescura vs SLA 06:00 AM, Cuarentena (audit.rejected_records) y Schedules Cron */}
      {obs && (
        <div className="charts-grid-2" style={{ marginTop: 18 }}>
          <div className="card">
            <h3 className="card-title" style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
              <Clock size={15} color={ThemeColors.brand.primary} /> Frescura de Datos por Tabla / Sistema (SLA 06:00 AM)
            </h3>
            <DataTable
              rows={obs.freshness}
              columns={[
                { key: "sys", header: "Sistema Origen", render: (r) => <strong>{r.source_system}</strong> },
                { key: "rec", header: "Registros", render: (r) => r.records_synced.toLocaleString() },
                { key: "age", header: "Antigüedad", render: (r) => (r.age_hours != null ? `${r.age_hours} h` : "N/A") },
                { key: "sla", header: "SLA 06:00", render: (r) => <StatusBadge value={r.within_sla ? "ONLINE" : "AT RISK"} /> },
              ]}
              keyExtractor={(r) => r.source_system}
              maxRows={6}
            />
          </div>

          <div className="card">
            <h3 className="card-title" style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
              <ShieldAlert size={15} color={ThemeColors.status.warning.main} /> Registros en Cuarentena (audit.rejected_records)
            </h3>
            <DataTable
              rows={obs.quarantined_records}
              columns={[
                { key: "tbl", header: "Tabla", render: (r) => <strong>{r.source_table}</strong> },
                { key: "rid", header: "ID Registro", render: (r) => r.record_id || "-" },
                { key: "rsn", header: "Motivo Rechazo", render: (r) => r.rejection_reason },
                { key: "dt", header: "Fecha", render: (r) => String(r.rejected_at).slice(0, 16) },
              ]}
              keyExtractor={(r) => r.rejection_id}
              maxRows={6}
              emptyText="0 registros en cuarentena (100% limpios dentro del SLA)"
            />
          </div>

          <div className="card" style={{ gridColumn: "1 / -1" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10, flexWrap: "wrap", gap: 10 }}>
              <h3 className="card-title" style={{ margin: 0 }}>Programación de Schedules ETL (Cron)</h3>
              <RoleGuard permission="etl:run">
                <form onSubmit={handleCreateSchedule} style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  <input
                    className="input"
                    style={{ maxWidth: 220 }}
                    placeholder="Nombre del schedule..."
                    value={schedName}
                    onChange={(e) => setSchedName(e.target.value)}
                    required
                  />
                  <input
                    className="input"
                    style={{ maxWidth: 130 }}
                    placeholder="0 5 * * *"
                    value={schedCron}
                    onChange={(e) => setSchedCron(e.target.value)}
                    required
                  />
                  <button className="btn btn-primary" type="submit">
                    <Plus size={14} /> Programar Cron
                  </button>
                </form>
              </RoleGuard>
            </div>
            <DataTable
              rows={obs.schedules}
              columns={[
                { key: "nm", header: "Schedule", render: (r) => <strong>{r.name}</strong> },
                { key: "cr", header: "Expresión Cron", render: (r) => <code>{r.cron_expression}</code> },
                { key: "md", header: "Modo", render: (r) => r.mode },
                { key: "sla", header: "SLA Objetivo", render: (r) => r.sla_deadline },
                { key: "st", header: "Estado", render: (r) => <StatusBadge value={r.is_enabled ? "ONLINE" : "INACTIVE"} /> },
                {
                  key: "act",
                  header: "Acción",
                  render: (r) => (
                    <RoleGuard permission="etl:run" fallback={<span style={{ color: "var(--text-muted)" }}>-</span>}>
                      <button className="btn" style={{ padding: "2px 10px", fontSize: 11 }} onClick={() => handleToggleSchedule(r.schedule_id)}>
                        {r.is_enabled ? "Pausar" : "Activar"}
                      </button>
                    </RoleGuard>
                  ),
                },
              ]}
              keyExtractor={(r) => r.schedule_id}
            />
          </div>

          <div className="card" style={{ gridColumn: "1 / -1" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10, flexWrap: "wrap", gap: 10 }}>
              <h3 className="card-title" style={{ margin: 0 }}>Dead-Letter Queue (DLQ) &amp; Reintentos Exponenciales ({dlq.length})</h3>
              <RoleGuard permission="etl:run">
                <button className="btn" type="button" onClick={handleSyncDlq}>
                  Importar desde Cuarentena
                </button>
              </RoleGuard>
            </div>
            <DataTable
              rows={dlq}
              columns={[
                { key: "id", header: "DLQ #", render: (r) => <strong>#{r.dlq_id}</strong> },
                { key: "src", header: "Sistema / Entidad", render: (r) => `${r.source_system} · ${r.entity_type}` },
                { key: "err", header: "Error", render: (r) => r.error_message },
                { key: "ret", header: "Reintentos", render: (r) => `${r.retry_count} / ${r.max_retries}` },
                { key: "st", header: "Estado", render: (r) => <StatusBadge value={r.status === "RESOLVED" ? "ONLINE" : r.status === "DEAD" ? "ERROR" : "AT RISK"} /> },
                {
                  key: "act",
                  header: "Acción",
                  render: (r) =>
                    r.status !== "RESOLVED" && r.status !== "DEAD" ? (
                      <RoleGuard permission="etl:run" fallback={<span style={{ color: "var(--text-muted)" }}>-</span>}>
                        <button className="btn" style={{ padding: "2px 10px", fontSize: 11 }} onClick={() => handleRetryDlq(r.dlq_id)}>
                          Reintentar
                        </button>
                      </RoleGuard>
                    ) : (
                      <span style={{ fontSize: 11, color: "var(--text-muted)" }}>{r.status}</span>
                    ),
                },
              ]}
              keyExtractor={(r) => r.dlq_id}
              maxRows={6}
              emptyText="Cola DLQ vacía — sin registros fallidos pendientes de reprocesamiento"
            />
          </div>
        </div>
      )}

      {/* Modal unificado para registrar nueva fuente */}
      <Modal
        open={showRegisterModal}
        title="Registrar Nueva Fuente de Datos"
        maxWidth={560}
        onClose={() => setShowRegisterModal(false)}
      >
        <form onSubmit={handleRegisterSource} style={{ display: "grid", gap: 12 }}>
          <div>
            <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 4 }}>Nombre de la fuente</label>
            <input className="input" placeholder="Ej. Primavera P6 Obra Norte" value={name} onChange={(e) => setName(e.target.value)} required />
          </div>
          <div>
            <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 4 }}>Tipo de conector real</label>
            <select className="select" value={sourceType} onChange={(e) => setSourceType(e.target.value)}>
              <option value="csv">CSV</option>
              <option value="excel">Excel (.xlsx)</option>
              <option value="primavera_xer">Primavera P6 (.XER)</option>
              <option value="postgres">PostgreSQL Externo</option>
              <option value="rest_api">REST API Externa</option>
            </select>
          </div>
          <div>
            <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 4 }}>Ruta o URL de conexión</label>
            <input
              className="input"
              placeholder={sourceType === "postgres" ? "postgresql+psycopg2://user:pass@host:5432/db" : sourceType === "rest_api" ? "https://api.empresa.com" : "/ruta/archivo"}
              value={configPath}
              onChange={(e) => setConfigPath(e.target.value)}
              required
            />
          </div>
          <div>
            <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 4 }}>Tabla Staging destino (opcional para ingesta automática)</label>
            <select className="select" value={targetTable} onChange={(e) => setTargetTable(e.target.value)}>
              <option value="">Solo prueba y preview</option>
              <option value="staging.erp_transactions">staging.erp_transactions</option>
              <option value="staging.primavera_projects">staging.primavera_projects</option>
              <option value="staging.primavera_activities">staging.primavera_activities</option>
              <option value="staging.primavera_risks">staging.primavera_risks</option>
              <option value="staging.maintenance_orders">staging.maintenance_orders</option>
              <option value="staging.hr_attendance">staging.hr_attendance</option>
            </select>
          </div>
          <div style={{ display: "flex", justifyContent: "flex-end", gap: 8, marginTop: 6 }}>
            <button type="button" className="btn" onClick={() => setShowRegisterModal(false)}>Cancelar</button>
            <button className="btn btn-primary" type="submit">
              <Plus size={15} /> Guardar Fuente
            </button>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(preview)}
        title={preview ? `Preview: ${preview.source_name} (${preview.row_count} filas)` : ""}
        maxWidth={760}
        onClose={() => setPreview(null)}
      >
        {preview && (
          <pre style={{ background: ThemeColors.brand.navy, color: ThemeColors.border.default, padding: 14, borderRadius: 8, overflowX: "auto", fontSize: 12 }}>
            {JSON.stringify(preview.records, null, 2)}
          </pre>
        )}
      </Modal>
    </div>
  );
};
export default SourcesEtlPage;
