import React, { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import { apiRequest } from "../api/client";
import { ColumnDef, DataTable } from "../components/ui/DataTable";
import { StatusBadge } from "../components/ui/StatusBadge";
import { PaginatedRowsOut } from "../types/api";
import { formatUsd } from "../utils/format";

export const OperationsPage: React.FC = () => {
  const [tab, setTab] = useState<"costs" | "risks">("costs");
  const [projectId, setProjectId] = useState("");
  const [data, setData] = useState<PaginatedRowsOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const qs = projectId ? `?limit=40&project_id=${encodeURIComponent(projectId)}` : "?limit=40";
    apiRequest<PaginatedRowsOut>(`/analytics/${tab}${qs}`)
      .then((res) => active && setData(res))
      .catch((err) => active && setError(err.message));

    return () => {
      active = false;
    };
  }, [tab, projectId]);

  const vendorChartData = useMemo(() => {
    if (tab !== "costs" || !data?.items) return [];
    const grouped: Record<string, { vendor: string; planned: number; actual: number }> = {};
    for (const row of data.items) {
      const name = String(row.vendor_name || "Interno");
      if (!grouped[name]) grouped[name] = { vendor: name, planned: 0, actual: 0 };
      grouped[name].planned += Number(row.planned_cost || 0);
      grouped[name].actual += Number(row.actual_cost || 0);
    }
    return Object.values(grouped).slice(0, 8);
  }, [tab, data]);

  const riskScatterData = useMemo(() => {
    if (tab !== "risks" || !data?.items) return [];
    return data.items.map((r) => ({
      name: String(r.risk_name || ""),
      impact_days: Number(r.impact_days || 0),
      impact_cost: Number(r.impact_cost || 0),
      risk_score: Number(r.risk_score || 1),
    }));
  }, [tab, data]);

  const costCols: ColumnDef<Record<string, unknown>>[] = [
    { key: "date", header: "Fecha", render: (r) => String(r.full_date || "-") },
    { key: "proj", header: "Proyecto", render: (r) => `${r.project_id} — ${r.project_name}` },
    { key: "vendor", header: "Proveedor", render: (r) => String(r.vendor_name || "Interno") },
    { key: "planned", header: "Planificado", render: (r) => formatUsd(r.planned_cost as number) },
    { key: "actual", header: "Real", render: (r) => formatUsd(r.actual_cost as number) },
    { key: "var", header: "Variación", render: (r) => formatUsd(r.cost_variance as number) },
  ];

  const riskCols: ColumnDef<Record<string, unknown>>[] = [
    { key: "id", header: "ID", render: (r) => <strong>{String(r.risk_id)}</strong> },
    { key: "proj", header: "Proyecto", render: (r) => String(r.project_name) },
    { key: "name", header: "Riesgo", render: (r) => String(r.risk_name) },
    { key: "cat", header: "Categoría", render: (r) => String(r.risk_category) },
    { key: "imp", header: "Impacto ($)", render: (r) => formatUsd(r.impact_cost as number) },
    { key: "days", header: "Días", render: (r) => String(r.impact_days ?? 0) },
    { key: "lvl", header: "Nivel", render: (r) => <StatusBadge value={String(r.computed_risk_level)} /> },
  ];

  return (
    <div>
      <h1 style={{ margin: "0 0 16px", fontSize: 22 }}>Control de Costos (EVM) y Matriz de Riesgos</h1>

      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16, flexWrap: "wrap", gap: 12 }}>
        <div style={{ display: "flex", gap: 8 }}>
          <button className={`btn ${tab === "costs" ? "btn-primary" : ""}`} onClick={() => setTab("costs")}>
            Control de Costos
          </button>
          <button className={`btn ${tab === "risks" ? "btn-primary" : ""}`} onClick={() => setTab("risks")}>
            Matriz de Riesgos
          </button>
        </div>

        <input
          className="input"
          style={{ maxWidth: 240 }}
          placeholder="Filtrar por Project ID (ej. PRJ-001)"
          value={projectId}
          onChange={(e) => setProjectId(e.target.value)}
        />
      </div>

      {error && <div className="card" style={{ color: "var(--danger)", marginBottom: 12 }}>{error}</div>}

      <div className="card" style={{ marginBottom: 20 }}>
        <h3 className="card-title">
          {tab === "costs"
            ? "Comparativa Planificado vs Real por Proveedor / Contratista"
            : "Mapa de Impacto: Días de Retraso vs Impacto Financiero ($USD)"}
        </h3>
        <div style={{ width: "100%", height: 270 }}>
          <ResponsiveContainer>
            {tab === "costs" ? (
              <BarChart data={vendorChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="vendor" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="planned" name="Planificado" fill="#93c5fd" radius={[4, 4, 0, 0]} />
                <Bar dataKey="actual" name="Real" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
              </BarChart>
            ) : (
              <ScatterChart>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" dataKey="impact_days" name="Días" unit="d" tick={{ fontSize: 11 }} />
                <YAxis type="number" dataKey="impact_cost" name="Costo" unit="$" tick={{ fontSize: 11 }} />
                <ZAxis type="number" dataKey="risk_score" range={[60, 400]} name="Risk Score" />
                <Tooltip cursor={{ strokeDasharray: "3 3" }} />
                <Scatter name="Riesgos" data={riskScatterData} fill="#dc2626" />
              </ScatterChart>
            )}
          </ResponsiveContainer>
        </div>
      </div>

      <div className="card">
        <div style={{ marginBottom: 10, fontSize: 12, color: "var(--text-muted)" }}>
          Mostrando {data?.items.length || 0} de {data?.total || 0} registros
        </div>
        <DataTable
          rows={data?.items || []}
          columns={tab === "costs" ? costCols : riskCols}
          keyExtractor={(r, idx) => String(r.cost_key || r.risk_event_key || idx)}
        />
      </div>
    </div>
  );
};
export default OperationsPage;
