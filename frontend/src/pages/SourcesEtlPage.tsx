import React, { useCallback, useEffect, useState } from "react";
import { Play, PlugZap, Plus, Eye } from "lucide-react";
import { apiRequest } from "../api/client";
import { ColumnDef, DataTable } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { RoleGuard } from "../components/ui/RoleGuard";
import { StatusBadge } from "../components/ui/StatusBadge";
import {
  ConnectionTestResult,
  DataQualityLogOut,
  DataSourceOut,
  EtlExecutionOut,
  SourcePreviewResult,
} from "../types/api";

export const SourcesEtlPage: React.FC = () => {
  const [sources, setSources] = useState<DataSourceOut[]>([]);
  const [history, setHistory] = useState<EtlExecutionOut[]>([]);
  const [quality, setQuality] = useState<DataQualityLogOut[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [preview, setPreview] = useState<SourcePreviewResult | null>(null);

  // Formulario mínimo unificado de registro de fuente real
  const [name, setName] = useState("");
  const [sourceType, setSourceType] = useState("csv");
  const [configPath, setConfigPath] = useState("");
  const [targetTable, setTargetTable] = useState("");

  const refresh = useCallback(() => {
    Promise.all([
      apiRequest<DataSourceOut[]>("/sources"),
      apiRequest<EtlExecutionOut[]>("/etl/history?limit=15"),
      apiRequest<DataQualityLogOut[]>("/etl/quality?limit=15"),
    ])
      .then(([s, h, q]) => {
        setSources(s);
        setHistory(h);
        setQuality(q);
      })
      .catch((err) => setError(err.message));
  }, []);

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
      setMessage(`[${res.source_name}] ${res.ok ? "OK" : "ERROR"} (${res.latency_ms} ms): ${res.detail}`);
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
    { key: "name", header: "Nombre", render: (r) => <strong>{r.name}</strong> },
    { key: "type", header: "Conector", render: (r) => r.source_type },
    { key: "status", header: "Estado", render: (r) => <StatusBadge value={r.last_status} /> },
    { key: "by", header: "Creado por", render: (r) => r.created_by },
    {
      key: "actions",
      header: "Acciones",
      render: (r) => (
        <RoleGuard permission="sources:write" fallback={<span style={{ color: "var(--text-muted)" }}>Solo lectura</span>}>
          <div style={{ display: "flex", gap: 6 }}>
            <button className="btn" onClick={() => handleTest(r.source_id)}>
              <PlugZap size={13} /> Probar
            </button>
            <button className="btn" onClick={() => handlePreview(r.source_id)}>
              <Eye size={13} /> Preview
            </button>
          </div>
        </RoleGuard>
      ),
    },
  ];

  const etlCols: ColumnDef<EtlExecutionOut>[] = [
    { key: "stage", header: "Etapa", render: (r) => <strong>{r.stage_name}</strong> },
    { key: "src", header: "Origen", render: (r) => r.source_system || "-" },
    { key: "st", header: "Estado", render: (r) => <StatusBadge value={r.status} /> },
    { key: "proc", header: "Procesados", render: (r) => r.records_processed },
    { key: "dur", header: "Duración", render: (r) => (r.duration_seconds != null ? `${r.duration_seconds}s` : "-") },
  ];

  const dqCols: ColumnDef<DataQualityLogOut>[] = [
    { key: "tbl", header: "Tabla", render: (r) => r.table_name },
    { key: "chk", header: "Regla", render: (r) => r.check_name },
    { key: "st", header: "Estado", render: (r) => <StatusBadge value={r.status} /> },
    { key: "rate", header: "Pass Rate", render: (r) => (r.pass_rate != null ? `${(r.pass_rate * 100).toFixed(1)}%` : "-") },
  ];

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20, flexWrap: "wrap", gap: 12 }}>
        <h1 style={{ margin: 0, fontSize: 22 }}>Fuentes de Datos Reales y Orquestación ETL</h1>
        <RoleGuard permission="etl:run">
          <button className="btn btn-primary" onClick={handleRunEtl}>
            <Play size={15} /> Ejecutar Pipeline ETL
          </button>
        </RoleGuard>
      </div>

      {message && <div className="card" style={{ borderColor: "var(--success)", color: "var(--success)", marginBottom: 14 }}>{message}</div>}
      {error && <div className="card" style={{ borderColor: "var(--danger)", color: "var(--danger)", marginBottom: 14 }}>{error}</div>}

      <div className="kpi-grid">
        <KpiCard
          label="Fuentes Registradas"
          value={String(sources.length)}
          hint={`${sources.filter((s) => s.is_enabled).length} habilitadas`}
          tone="primary"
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
      </div>

      <RoleGuard permission="sources:write">
        <form className="card" onSubmit={handleRegisterSource} style={{ marginBottom: 20 }}>
          <h3 className="card-title">Registrar Nueva Fuente (E03)</h3>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 160px 1.6fr 1.2fr auto", gap: 10 }}>
            <input className="input" placeholder="Nombre (ej. Primavera P6 Obra Norte)" value={name} onChange={(e) => setName(e.target.value)} required />
            <select className="select" value={sourceType} onChange={(e) => setSourceType(e.target.value)}>
              <option value="csv">CSV</option>
              <option value="excel">Excel (.xlsx)</option>
              <option value="primavera_xer">Primavera (.XER)</option>
              <option value="postgres">PostgreSQL Externo</option>
              <option value="rest_api">REST API Externa</option>
            </select>
            <input
              className="input"
              placeholder={sourceType === "postgres" ? "postgresql+psycopg2://user:pass@host:5432/db" : sourceType === "rest_api" ? "https://api.empresa.com" : "/ruta/archivo"}
              value={configPath}
              onChange={(e) => setConfigPath(e.target.value)}
              required
            />
            <select className="select" value={targetTable} onChange={(e) => setTargetTable(e.target.value)}>
              <option value="">Staging destino (opcional)</option>
              <option value="staging.erp_transactions">staging.erp_transactions</option>
              <option value="staging.primavera_projects">staging.primavera_projects</option>
              <option value="staging.primavera_activities">staging.primavera_activities</option>
              <option value="staging.primavera_risks">staging.primavera_risks</option>
              <option value="staging.maintenance_orders">staging.maintenance_orders</option>
              <option value="staging.hr_attendance">staging.hr_attendance</option>
            </select>
            <button className="btn btn-primary" type="submit">
              <Plus size={15} /> Registrar
            </button>
          </div>
        </form>
      </RoleGuard>

      <div className="card" style={{ marginBottom: 20 }}>
        <h3 className="card-title">Fuentes Registradas</h3>
        <DataTable rows={sources} columns={sourceCols} keyExtractor={(r) => r.source_id} emptyText="No hay fuentes registradas aún" />
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(420px, 1fr))", gap: 20 }}>
        <div className="card">
          <h3 className="card-title">Historial de Ejecuciones ETL</h3>
          <DataTable rows={history} columns={etlCols} keyExtractor={(r) => r.execution_id} />
        </div>
        <div className="card">
          <h3 className="card-title">Reglas de Calidad de Datos (DQ)</h3>
          <DataTable rows={quality} columns={dqCols} keyExtractor={(r) => r.check_id} />
        </div>
      </div>

      {preview && (
        <div className="modal-backdrop" onClick={() => setPreview(null)}>
          <div className="modal-panel" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
              <h3 style={{ margin: 0 }}>Preview: {preview.source_name} ({preview.row_count} filas)</h3>
              <button className="btn" onClick={() => setPreview(null)}>Cerrar</button>
            </div>
            <pre style={{ background: "#0f172a", color: "#e2e8f0", padding: 14, borderRadius: 8, overflowX: "auto", fontSize: 12 }}>
              {JSON.stringify(preview.records, null, 2)}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
};
export default SourcesEtlPage;

