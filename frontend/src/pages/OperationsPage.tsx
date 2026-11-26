import React, { useEffect, useMemo, useState } from "react";
import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from "lucide-react";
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
import { ThemeColors } from "../theme";

interface RiskDetailModalData {
  risk_id: string;
  risk_name: string;
  project_name: string;
  risk_category: string;
  probability: number;
  severity_score: number;
  risk_score: number;
  computed_risk_level: string;
  impact_cost: number;
  impact_days: number;
}

interface VendorDetailModalData {
  vendor: string;
  planned: number;
  actual: number;
  variance: number;
  recordCount: number;
}

export const OperationsPage: React.FC = () => {
  const [tab, setTab] = useState<"costs" | "risks">("costs");
  const [projectId, setProjectId] = useState("");
  const [data, setData] = useState<PaginatedRowsOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Estados para modales de detalle al hacer clic en gráficos
  const [selectedRiskPoint, setSelectedRiskPoint] = useState<RiskDetailModalData | null>(null);
  const [selectedVendorBar, setSelectedVendorBar] = useState<VendorDetailModalData | null>(null);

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
    if (tab !== "risks" || !data?.items) {
      return { total: 0, low: 0, medium: 0, high: 0, critical: 0, totalImpact: 0, maxDays: 0 };
    }
    let low = 0;
    let medium = 0;
    let high = 0;
    let critical = 0;
    let totalImpact = 0;
    let maxDays = 0;
    for (const r of data.items) {
      const lvl = String(r.computed_risk_level || "");
      if (lvl === "Critical") critical += 1;
      else if (lvl === "High") high += 1;
      else if (lvl === "Medium") medium += 1;
      else low += 1;
      totalImpact += Number(r.impact_cost || 0);
      maxDays = Math.max(maxDays, Number(r.impact_days || 0));
    }
    return { total: data.items.length, low, medium, high, critical, totalImpact, maxDays };
  }, [tab, data]);

  const vendorChartData = useMemo(() => {
    if (tab !== "costs" || !data?.items) return [];
    const grouped: Record<string, { vendor: string; planned: number; actual: number; count: number }> = {};
    for (const row of data.items) {
      const name = String(row.vendor_name || "Interno");
      if (!grouped[name]) grouped[name] = { vendor: name, planned: 0, actual: 0, count: 0 };
      grouped[name].planned += Number(row.planned_cost || 0);
      grouped[name].actual += Number(row.actual_cost || 0);
      grouped[name].count += 1;
    }
    return Object.values(grouped)
      .map((v) => ({ ...v, variance: v.actual - v.planned }))
      .sort((a, b) => b.actual - a.actual)
      .slice(0, 8);
  }, [tab, data]);

  const riskScatterData = useMemo(() => {
    if (tab !== "risks" || !data?.items) return [];
    return data.items.map((r) => ({
      risk_id: String(r.risk_id),
      risk_name: String(r.risk_name),
      project_name: String(r.project_name),
      risk_category: String(r.risk_category || "Operativo"),
      probability: Number(r.probability || 0),
      severity_score: Number(r.severity_score || 0),
      risk_score: Number(r.risk_score || 0),
      computed_risk_level: String(r.computed_risk_level || "Low"),
      impact_days: Number(r.impact_days || 0),
      impact_cost: Number(r.impact_cost || 0),
    }));
  }, [tab, data]);

  const costCols: ColumnDef<Record<string, unknown>>[] = [
    { key: "date", header: "Fecha", render: (r) => String(r.full_date || "-") },
    { key: "proj", header: "Proyecto", render: (r) => `${r.project_id} — ${r.project_name}` },
    { key: "vendor", header: "Proveedor", render: (r) => String(r.vendor_name || "Interno") },
    { key: "planned", header: "Planificado", render: (r) => formatUsd(r.planned_cost as number) },
    { key: "actual", header: "Real", render: (r) => formatUsd(r.actual_cost as number) },
    {
      key: "var",
      header: "Variación",
      render: (r) => {
        const v = Number(r.cost_variance || 0);
        return <span style={{ color: v > 0 ? ThemeColors.status.danger.main : ThemeColors.status.success.main, fontWeight: 600 }}>{formatUsd(v)}</span>;
      },
    },
  ];

  const riskCols: ColumnDef<Record<string, unknown>>[] = [
    { key: "id", header: "ID", render: (r) => <strong>{String(r.risk_id)}</strong> },
    { key: "proj", header: "Proyecto", render: (r) => String(r.project_name) },
    { key: "name", header: "Riesgo", render: (r) => String(r.risk_name) },
    { key: "cat", header: "Categoría", render: (r) => String(r.risk_category) },
    {
      key: "score",
      header: "Score (P×S)",
      render: (r) => (
        <span>
          {(Number(r.probability || 0) * 100).toFixed(0)}% × {Number(r.severity_score || 0).toFixed(0)} ={" "}
          <strong>{Number(r.risk_score || 0).toFixed(2)}</strong>
        </span>
      ),
    },
    { key: "imp", header: "Impacto ($)", render: (r) => formatUsd(r.impact_cost as number) },
    { key: "days", header: "Retraso", render: (r) => `${r.impact_days ?? 0} d` },
    { key: "lvl", header: "Nivel", render: (r) => <StatusBadge value={String(r.computed_risk_level)} /> },
  ];

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16, flexWrap: "wrap", gap: 12 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 22 }}>Control de Costos (EVM) y Matriz de Riesgos</h1>
          <p style={{ margin: "4px 0 0", fontSize: 13, color: "var(--text-muted)" }}>
            Seguimiento de gasto contratista y clasificación analítica de riesgos por Severidad (Score = Probabilidad × Severidad)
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
          <KpiCard
            label="Registros Evaluados"
            value={`${data?.items.length || 0} / ${data?.total || 0}`}
            tone="primary"
            backTitle="Muestra Analizada"
            backDetails={[
              { label: "Tamaño Muestra", value: `${data?.items.length || 0} filas` },
              { label: "Población Total", value: `${data?.total || 0} filas` },
              { label: "Cobertura", value: `${(((data?.items.length || 0) / (data?.total || 1)) * 100).toFixed(0)}%` },
            ]}
          />
          <KpiCard
            label="Costo Planificado (Línea Base)"
            value={formatUsd(costStats.planned)}
            tone="primary"
            backTitle="Línea Base Presupuestaria"
            backDetails={[
              { label: "Presupuesto Planificado (PV)", value: formatUsd(costStats.planned) },
              { label: "Promedio por Registro", value: formatUsd(costStats.planned / (data?.items.length || 1)) },
            ]}
            backFormula="[Planned Value] = SUM(curated_fact_cost[planned_cost])"
          />
          <KpiCard
            label="Costo Real Devengado"
            value={formatUsd(costStats.actual)}
            tone={costStats.variance > 0 ? "warning" : "success"}
            backTitle="Ejecución de Gasto"
            backDetails={[
              { label: "Total Facturado (AC)", value: formatUsd(costStats.actual), color: ThemeColors.brand.primary },
              { label: "Desvío frente a Plan", value: formatUsd(costStats.variance), color: costStats.variance > 0 ? ThemeColors.status.danger.main : ThemeColors.status.success.main },
            ]}
            backFormula="[Actual Cost] = SUM(curated_fact_cost[actual_cost])"
          />
          <KpiCard
            label="Variación Neta"
            value={formatUsd(costStats.variance)}
            hint={costStats.variance > 0 ? "Sobrecosto sobre plan" : "Ahorro o bajo costo"}
            tone={costStats.variance > 0 ? "danger" : "success"}
            backTitle="Balance Financiero"
            backDetails={[
              { label: "Variación Absoluta", value: formatUsd(costStats.variance) },
              { label: "Variación Porcentual", value: `${costStats.planned > 0 ? ((costStats.variance / costStats.planned) * 100).toFixed(1) : 0}%`, color: costStats.variance > 0 ? ThemeColors.status.danger.main : ThemeColors.status.success.main },
              { label: "Diagnóstico", value: costStats.variance > 0 ? "Sobrecosto Contratista" : "Bajo Presupuesto" },
            ]}
            backFormula="[Cost Variance] = [Planned Value] - [Actual Cost]"
          />
        </div>
      ) : (
        <div className="kpi-grid">
          <KpiCard
            label="Total Eventos"
            value={String(riskStats.total)}
            tone="primary"
            backTitle="Censo de Riesgos"
            backDetails={[
              { label: "Total Evaluados", value: `${riskStats.total} eventos` },
              { label: "Frecuencia Severa", value: `${(((riskStats.critical + riskStats.high) / (riskStats.total || 1)) * 100).toFixed(0)}%` },
            ]}
          />
          <KpiCard
            label="Críticos & Altos"
            value={`${riskStats.critical} Críticos · ${riskStats.high} Altos`}
            hint="Requieren plan de mitigación inmediato"
            tone={riskStats.critical > 0 ? "danger" : riskStats.high > 0 ? "warning" : "success"}
            backTitle="Nivel Severo"
            backDetails={[
              { label: "Critical (Score ≥ 7.0)", value: `${riskStats.critical} eventos`, color: ThemeColors.status.danger.main },
              { label: "High (Score 4.0 - 6.9)", value: `${riskStats.high} eventos`, color: ThemeColors.status.warning.main },
            ]}
            backFormula="[Riesgos Severos] = CALCULATE(COUNTROWS(fact_risk), [Risk Score] >= 4.0)"
          />
          <KpiCard
            label="Normales / Observados"
            value={`${riskStats.low} Low · ${riskStats.medium} Medium`}
            hint="Monitoreo operativo estándar"
            tone="success"
            backTitle="Nivel Controlado"
            backDetails={[
              { label: "Low (< 2.0)", value: `${riskStats.low} eventos (Normal)`, color: ThemeColors.status.success.main },
              { label: "Medium (2.0 - 3.9)", value: `${riskStats.medium} eventos (Control)`, color: ThemeColors.status.warning.yellow },
            ]}
            backFormula="[Riesgos Normales] = CALCULATE(COUNTROWS(fact_risk), [Risk Score] < 4.0)"
          />
          <KpiCard
            label="Impacto Financiero Total"
            value={formatUsd(riskStats.totalImpact)}
            tone="warning"
            backTitle="Exposición Monetaria"
            backDetails={[
              { label: "Impacto Máximo", value: formatUsd(riskStats.totalImpact) },
              { label: "Impacto Promedio", value: formatUsd(riskStats.totalImpact / (riskStats.total || 1)) },
            ]}
            backFormula="[EMV] = SUMX(fact_risk, [probability] * [impact_cost])"
          />
          <KpiCard
            label="Mayor Retraso Potencial"
            value={`${riskStats.maxDays} días`}
            tone="danger"
            backTitle="Exposición en Tiempo"
            backDetails={[
              { label: "Ruta Crítica Máxima", value: `${riskStats.maxDays} días calendario`, color: ThemeColors.status.danger.main },
              { label: "Impacto en Plazo", value: "Afecta Hitos Contractuales" },
            ]}
            backFormula="[Max Delay] = MAX(curated_v_risk_dashboard[impact_days])"
          />
        </div>
      )}

      {/* Caja explicativa de cómo interpretar la Matriz de Riesgos vs Normal */}
      {tab === "risks" && (
        <div
          className="card"
          style={{
            marginBottom: 16,
            padding: "12px 18px",
            background: ThemeColors.surface.muted,
            borderLeft: `4px solid ${ThemeColors.status.warning.amber}`,
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: 12,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <Info size={20} color={ThemeColors.status.warning.amber} />
            <div style={{ fontSize: 13 }}>
              <strong>Guía Analítica de Severidad de Riesgos:</strong>
              <div style={{ color: "var(--text-muted)", marginTop: 2 }}>
                Fórmula de cálculo: <code>Risk Score = Probabilidad (0.0 a 1.0) × Severidad (1 a 10)</code>
              </div>
            </div>
          </div>
          <div style={{ display: "flex", gap: 12, fontSize: 12, flexWrap: "wrap" }}>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
              <CheckCircle2 size={13} color={ThemeColors.status.success.main} /> <strong>Low (&lt; 2.0):</strong> Normal / Tolerable
            </span>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
              <AlertTriangle size={13} color={ThemeColors.status.warning.yellow} /> <strong>Medium (2.0 - 3.9):</strong> Control periódico
            </span>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
              <AlertTriangle size={13} color={ThemeColors.status.warning.main} /> <strong>High (4.0 - 6.9):</strong> Riesgo operativo alto
            </span>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
              <AlertCircle size={13} color={ThemeColors.status.danger.main} /> <strong>Critical (≥ 7.0):</strong> Riesgo crítico / Escalado
            </span>
          </div>
        </div>
      )}

      {/* Gráfico principal con interactividad al hacer clic */}
      <div className="card" style={{ marginBottom: 20 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
          <h3 className="card-title" style={{ margin: 0 }}>
            {tab === "costs"
              ? "Comparativa Planificado vs Real por Proveedor / Contratista (Top 8)"
              : "Mapa de Exposición: Días de Retraso vs Impacto Financiero ($USD)"}
          </h3>
          <span style={{ fontSize: 11, color: "var(--text-muted)" }}>
            {tab === "costs" ? "Haz clic en una barra para ver balance del proveedor" : "Haz clic en un punto para ver la ficha del riesgo"}
          </span>
        </div>
        <div style={{ width: "100%", height: 280 }}>
          <ResponsiveContainer>
            {tab === "costs" ? (
              <BarChart
                data={vendorChartData}
                style={{ cursor: "pointer" }}
                onClick={(e: any) => {
                  if (e && e.activePayload && e.activePayload.length > 0) {
                    setSelectedVendorBar(e.activePayload[0].payload as VendorDetailModalData);
                  }
                }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                <XAxis dataKey="vendor" tick={{ fontSize: 11 }} />
                <YAxis tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                <Tooltip formatter={(val, name) => [formatUsd(Number(val ?? 0)), name]} />
                <Legend />
                <Bar dataKey="planned" name="Planificado" fill={ThemeColors.charts.budget} radius={[4, 4, 0, 0]} />
                <Bar dataKey="actual" name="Real Devengado" fill={ThemeColors.charts.actualAlt} radius={[4, 4, 0, 0]} />
              </BarChart>
            ) : (
              <ScatterChart>
                <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} />
                <XAxis type="number" dataKey="impact_days" name="Días de Retraso" unit="d" tick={{ fontSize: 11 }} />
                <YAxis type="number" dataKey="impact_cost" name="Impacto Financiero" tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                <ZAxis type="number" dataKey="risk_score" range={[60, 380]} name="Score" />
                <Tooltip
                  cursor={{ strokeDasharray: "3 3" }}
                  content={({ payload }) => {
                    if (!payload || payload.length === 0) return null;
                    const d = payload[0].payload as RiskDetailModalData;
                    return (
                      <div style={{ background: ThemeColors.surface.canvas, padding: "8px 12px", border: `1px solid ${ThemeColors.status.neutral.border}`, borderRadius: 6, fontSize: 12, boxShadow: "0 4px 6px -1px rgba(0,0,0,0.1)" }}>
                        <div style={{ fontWeight: 700, color: ThemeColors.text.primary }}>{d.risk_name}</div>
                        <div style={{ color: ThemeColors.text.muted, fontSize: 11 }}>{d.project_name}</div>
                        <div style={{ marginTop: 4 }}>Impacto: <strong>{formatUsd(d.impact_cost)}</strong></div>
                        <div>Retraso: <strong>{d.impact_days} días</strong></div>
                        <div>
                          Nivel: <strong style={{ color: d.computed_risk_level === "Critical" ? ThemeColors.status.danger.main : d.computed_risk_level === "High" ? ThemeColors.status.warning.main : ThemeColors.status.success.main }}>{d.computed_risk_level} (Score {d.risk_score.toFixed(2)})</strong>
                        </div>
                      </div>
                    );
                  }}
                />
                <Scatter
                  name="Riesgos"
                  data={riskScatterData}
                  fill={ThemeColors.status.danger.main}
                  style={{ cursor: "pointer" }}
                  onClick={(pt: any) => {
                    if (pt && (pt.payload || pt.risk_id)) {
                      setSelectedRiskPoint((pt.payload || pt) as RiskDetailModalData);
                    }
                  }}
                />
              </ScatterChart>
            )}
          </ResponsiveContainer>
        </div>
      </div>

      {/* Modal flotante al hacer clic en un punto de Riesgo */}
      {selectedRiskPoint && (
        <div
          style={{
            position: "fixed",
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            backgroundColor: "rgba(15, 23, 42, 0.55)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            zIndex: 9999,
            padding: 16,
          }}
          onClick={() => setSelectedRiskPoint(null)}
        >
          <div
            className="card"
            style={{ width: "100%", maxWidth: 520, boxShadow: "0 20px 25px -5px rgba(0, 0, 0, 0.2)" }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 12 }}>
              <div>
                <h3 style={{ margin: 0, fontSize: 17 }}>
                  {selectedRiskPoint.risk_id} — {selectedRiskPoint.risk_name}
                </h3>
                <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
                  Proyecto: {selectedRiskPoint.project_name} · Categoría: {selectedRiskPoint.risk_category}
                </span>
              </div>
              <button className="btn" style={{ padding: "4px 8px" }} onClick={() => setSelectedRiskPoint(null)}>
                <X size={15} />
              </button>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: 10, marginBottom: 14 }}>
              <div style={{ padding: 10, background: ThemeColors.surface.muted, borderRadius: 6, border: `1px solid ${ThemeColors.border.default}` }}>
                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>Probabilidad de Ocurrencia</div>
                <div style={{ fontSize: 16, fontWeight: 700 }}>{(selectedRiskPoint.probability * 100).toFixed(0)}%</div>
              </div>
              <div style={{ padding: 10, background: ThemeColors.surface.muted, borderRadius: 6, border: `1px solid ${ThemeColors.border.default}` }}>
                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>Severidad del Evento</div>
                <div style={{ fontSize: 16, fontWeight: 700 }}>{selectedRiskPoint.severity_score.toFixed(0)} / 10</div>
              </div>
              <div style={{ padding: 10, background: ThemeColors.surface.muted, borderRadius: 6, border: `1px solid ${ThemeColors.border.default}` }}>
                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>Impacto Financiero</div>
                <div style={{ fontSize: 16, fontWeight: 700, color: ThemeColors.status.danger.main }}>{formatUsd(selectedRiskPoint.impact_cost)}</div>
              </div>
              <div style={{ padding: 10, background: ThemeColors.surface.muted, borderRadius: 6, border: `1px solid ${ThemeColors.border.default}` }}>
                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>Retraso en Cronograma</div>
                <div style={{ fontSize: 16, fontWeight: 700 }}>{selectedRiskPoint.impact_days} días</div>
              </div>
            </div>

            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", paddingTop: 8, borderTop: `1px solid ${ThemeColors.border.default}` }}>
              <span style={{ fontSize: 13 }}>
                Score Calculado: <strong>{selectedRiskPoint.risk_score.toFixed(2)}</strong>
              </span>
              <StatusBadge value={selectedRiskPoint.computed_risk_level} />
            </div>
          </div>
        </div>
      )}

      {/* Modal flotante al hacer clic en una barra de Proveedor */}
      {selectedVendorBar && (
        <div
          style={{
            position: "fixed",
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            backgroundColor: "rgba(15, 23, 42, 0.55)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            zIndex: 9999,
            padding: 16,
          }}
          onClick={() => setSelectedVendorBar(null)}
        >
          <div
            className="card"
            style={{ width: "100%", maxWidth: 500, boxShadow: "0 20px 25px -5px rgba(0, 0, 0, 0.2)" }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 12 }}>
              <div>
                <h3 style={{ margin: 0, fontSize: 17 }}>Proveedor / Contratista: {selectedVendorBar.vendor}</h3>
                <span style={{ fontSize: 12, color: "var(--text-muted)" }}>Total de registros evaluados: {selectedVendorBar.recordCount}</span>
              </div>
              <button className="btn" style={{ padding: "4px 8px" }} onClick={() => setSelectedVendorBar(null)}>
                <X size={15} />
              </button>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 10, marginBottom: 14 }}>
              <div style={{ padding: 10, background: ThemeColors.surface.muted, borderRadius: 6, border: `1px solid ${ThemeColors.border.default}` }}>
                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>Planificado</div>
                <div style={{ fontSize: 15, fontWeight: 700 }}>{formatUsd(selectedVendorBar.planned)}</div>
              </div>
              <div style={{ padding: 10, background: ThemeColors.surface.muted, borderRadius: 6, border: `1px solid ${ThemeColors.border.default}` }}>
                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>Real Devengado</div>
                <div style={{ fontSize: 15, fontWeight: 700, color: ThemeColors.brand.primary }}>{formatUsd(selectedVendorBar.actual)}</div>
              </div>
              <div style={{ padding: 10, background: ThemeColors.surface.muted, borderRadius: 6, border: `1px solid ${ThemeColors.border.default}` }}>
                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>Variación</div>
                <div style={{ fontSize: 15, fontWeight: 700, color: selectedVendorBar.variance > 0 ? ThemeColors.status.danger.main : ThemeColors.status.success.main }}>
                  {formatUsd(selectedVendorBar.variance)}
                </div>
              </div>
            </div>

            <div style={{ textAlign: "right" }}>
              <button className="btn btn-primary" onClick={() => setSelectedVendorBar(null)}>
                Entendido
              </button>
            </div>
          </div>
        </div>
      )}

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
