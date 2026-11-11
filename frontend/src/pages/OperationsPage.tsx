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
import { KpiCard } from "../components/ui/KpiCard";
import { ProjectSelect } from "../components/ui/ProjectSelect";
import { StatusBadge } from "../components/ui/StatusBadge";
import { PaginatedRowsOut } from "../types/api";
import { formatCompactUsd, formatUsd } from "../utils/format";

export const OperationsPage: React.FC = () => {
  const [tab, setTab] = useState<"costs" | "risks">("costs");
  const [projectId, setProjectId] = useState("");
  const [data, setData] = useState<PaginatedRowsOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const qs = projectId ? `?limit=60&project_id=${encodeURIComponent(projectId)}` : "?limit=60";
    apiRequest<PaginatedRowsOut>(`/analytics/${tab}${qs}`)
      .then((res) => active && setData(res))
      .catch((err) => active && setError(err.message));

    return () => {
      active = false;
    };
  }, [tab, projectId]);

  const costStats = useMemo(() => {
    if (tab !== "costs" || !data?.items) return { planned: 0, actual: 0, variance: 0 };
    let planned = 0;
    let actual = 0;
    let variance = 0;
    for (const r of data.items) {
      planned += Number(r.planned_cost || 0);
      actual += Number(r.actual_cost || 0);
      variance += Number(r.cost_variance || 0);
    }
    return { planned, actual, variance };
  }, [tab, data]);

  const riskStats = useMemo(() => {
    if (tab !== "risks" || !data?.items) return { total: 0, criticalHigh: 0, totalImpact: 0, maxDays: 0 };
    let criticalHigh = 0;
    let totalImpact = 0;
    let maxDays = 0;
    for (const r of data.items) {
      const lvl = String(r.computed_risk_level || "");
      if (lvl === "Critical" || lvl === "High") criticalHigh += 1;
      totalImpact += Number(r.impact_cost || 0);
      maxDays = Math.max(maxDays, Number(r.impact_days || 0));
    }
    return { total: data.items.length, criticalHigh, totalImpact, maxDays };
  }, [tab, data]);

  const vendorChartData = useMemo(() => {
    if (tab !== "costs" || !data?.items) return [];
    const grouped: Record<string, { vendor: string; planned: number; actual: number }> = {};
    for (const row of data.items) {
      const name = String(row.vendor_name || "Interno");
      if (!grouped[name]) grouped[name] = { vendor: name, planned: 0, actual: 0 };
      grouped[name].planned += Number(row.planned_cost || 0);
      grouped[name].actual += Number(row.actual_cost || 0);
    }
    return Object.values(grouped).sort((a, b) => b.actual - a.actual).slice(0, 8);
  }, [tab, data]);

  const riskScatterData = useMemo(() => {
    if (tab !== "risks" || !data?.items) return [];
    return data.items.map((r) => ({
      name: `${r.risk_name} (${r.project_name})`,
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
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16, flexWrap: "wrap", gap: 12 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 22 }}>Control de Costos (EVM) y Matriz de Riesgos</h1>
          <p style={{ margin: "4px 0 0", fontSize: 13, color: "var(--text-muted)" }}>
            Seguimiento financiero por proveedor y exposición de riesgos por proyecto
          </p>
        </div>

        <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
          <button className={`btn ${tab === "costs" ? "btn-primary" : ""}`} onClick={() => setTab("costs")}>
            Control de Costos
          </button>
          <button className={`btn ${tab === "risks" ? "btn-primary" : ""}`} onClick={() => setTab("risks")}>
            Matriz de Riesgos
          </button>
          <ProjectSelect value={projectId} onChange={setProjectId} />
        </div>
      </div>

      {error && <div className="card" style={{ color: "var(--danger)", marginBottom: 12 }}>{error}</div>}

      {tab === "costs" ? (
        <div className="kpi-grid">
          <KpiCard label="Registros Evaluados" value={`${data?.items.length || 0} / ${data?.total || 0}`} tone="primary" />
          <KpiCard label="Costo Planificado (Muestra)" value={formatUsd(costStats.planned)} tone="primary" />
          <KpiCard label="Costo Real (Muestra)" value={formatUsd(costStats.actual)} tone={costStats.variance > 0 ? "warning" : "success"} />
          <KpiCard label="Variación Neta" value={formatUsd(costStats.variance)} tone={costStats.variance > 0 ? "danger" : "success"} />
        </div>
      ) : (
        <div className="kpi-grid">
          <KpiCard label="Eventos de Riesgo" value={String(riskStats.total)} tone="primary" />
          <KpiCard label="Críticos / Altos" value={String(riskStats.criticalHigh)} tone={riskStats.criticalHigh > 0 ? "danger" : "success"} />
          <KpiCard label="Impacto Potencial Acumulado" value={formatUsd(riskStats.totalImpact)} tone="warning" />
          <KpiCard label="Mayor Impacto en Plazo" value={`${riskStats.maxDays} días`} tone="danger" />
        </div>
      )}

      <div className="card" style={{ marginBottom: 20 }}>
        <h3 className="card-title">
          {tab === "costs"
            ? "Comparativa Planificado vs Real por Proveedor / Contratista"
            : "Mapa de Impacto: Días de Retraso vs Impacto Financiero ($USD)"}
        </h3>
        <div style={{ width: "100%", height: 280 }}>
          <ResponsiveContainer>
            {tab === "costs" ? (
              <BarChart data={vendorChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="vendor" tick={{ fontSize: 11 }} />
                <YAxis tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                <Tooltip formatter={(val) => formatUsd(Number(val ?? 0))} />
                <Legend />
                <Bar dataKey="planned" name="Planificado" fill="#93c5fd" radius={[4, 4, 0, 0]} />
                <Bar dataKey="actual" name="Real" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
              </BarChart>
            ) : (
              <ScatterChart>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" dataKey="impact_days" name="Días" unit="d" tick={{ fontSize: 11 }} />
                <YAxis type="number" dataKey="impact_cost" name="Impacto" tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                <ZAxis type="number" dataKey="risk_score" range={[70, 420]} name="Score" />
                <Tooltip
                  cursor={{ strokeDasharray: "3 3" }}
                  formatter={(val, name) => (name === "Impacto" ? formatUsd(Number(val ?? 0)) : val)}
                  labelFormatter={(_, payload) => String(payload?.[0]?.payload?.name || "")}
                />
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
          maxRows={10}
          modalTitle={tab === "costs" ? "Detalle Completo de Costos" : "Matriz Completa de Riesgos"}
        />
      </div>
    </div>
  );
};
export default OperationsPage;
