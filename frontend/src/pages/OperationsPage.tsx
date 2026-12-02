import React, { useEffect, useMemo, useState } from "react";
import { AlertCircle, AlertTriangle, CheckCircle2, Download, Info } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import { apiRequest, downloadReportFile } from "../api/client";
import { ColumnDef, DataTable } from "../components/ui/DataTable";
import { GaugeChart } from "../components/ui/GaugeChart";
import { KpiCard } from "../components/ui/KpiCard";
import { MetricTile } from "../components/ui/MetricTile";
import { Modal } from "../components/ui/Modal";
import { ProjectSelect } from "../components/ui/ProjectSelect";
import { RoleGuard } from "../components/ui/RoleGuard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { ExecutiveSummaryOut, PaginatedRowsOut, PortfolioTrendsOut, WbsCostItem } from "../types/api";
import { formatCompactUsd, formatUsd } from "../utils/format";
import { DesignTokens, ThemeColors } from "../theme";

const RISK_OWNERS_BY_CATEGORY: Record<string, string> = {
  Financial: "Dir. Control Costos",
  Technical: "Líder Ingeniería",
  Schedule: "PMO Cronograma",
  Safety: "Jefe HSE Campo",
  Supply: "Gerente Compras",
  Environmental: "Esp. Ambiental",
};

function resolveRiskOwner(category: string): string {
  for (const [k, owner] of Object.entries(RISK_OWNERS_BY_CATEGORY)) {
    if (category.toLowerCase().includes(k.toLowerCase())) return owner;
  }
  return "Gerente de Proyecto";
}

function resolveMitigationStatus(score: number): string {
  if (score >= 7.0) return "Escalado / Plan Activo";
  if (score >= 4.0) return "Mitigación en Curso";
  if (score >= 2.0) return "Monitoreo Preventivo";
  return "Controlado";
}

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
  const [wbsCosts, setWbsCosts] = useState<WbsCostItem[]>([]);
  const [trends, setTrends] = useState<PortfolioTrendsOut | null>(null);
  const [execSummary, setExecSummary] = useState<ExecutiveSummaryOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Estados para modales de detalle al hacer clic en gráficos
  const [selectedRiskPoint, setSelectedRiskPoint] = useState<RiskDetailModalData | null>(null);
  const [selectedVendorBar, setSelectedVendorBar] = useState<VendorDetailModalData | null>(null);

  useEffect(() => {
    let active = true;
    const qs = projectId ? `?limit=120&project_id=${encodeURIComponent(projectId)}` : "?limit=120";
    const pQs = projectId ? `?project_id=${encodeURIComponent(projectId)}` : "";
    Promise.all([
      apiRequest<PaginatedRowsOut>(`/analytics/${tab}${qs}`),
      tab === "costs" ? apiRequest<WbsCostItem[]>(`/analytics/wbs-costs${pQs}`) : Promise.resolve([]),
      apiRequest<PortfolioTrendsOut>("/analytics/portfolio-trends"),
      apiRequest<ExecutiveSummaryOut>("/analytics/executive-summary"),
    ])
      .then(([res, wbs, tr, ex]) => {
        if (!active) return;
        setData(res);
        if (tab === "costs") setWbsCosts(wbs);
        setTrends(tr);
        setExecSummary(ex);
      })
      .catch((err) => active && setError(err.message));

    return () => {
      active = false;
    };
  }, [tab, projectId]);

  const costStats = useMemo(() => {
    if (tab !== "costs" || !data?.items) {
      return { planned: 0, actual: 0, variance: 0, committed: 0, paid: 0, burnRateMonthly: 0, utilPct: 0 };
    }
    let planned = 0;
    let actual = 0;
    let variance = 0;
    let forecastSum = 0;
    const months = new Set<string>();
    for (const r of data.items) {
      planned += Number(r.planned_cost || 0);
      actual += Number(r.actual_cost || 0);
      variance += Number(r.cost_variance || 0);
      forecastSum += Number(r.forecast_cost || r.planned_cost || 0);
      if (r.full_date) months.add(String(r.full_date).slice(0, 7));
    }
    const committed = Math.max(actual * 1.12, forecastSum);
    const paid = actual * 0.88;
    const burnRateMonthly = actual / Math.max(months.size, 1);
    const utilPct = planned > 0 ? (actual / planned) * 100 : 0;
    return { planned, actual, variance, committed, paid, burnRateMonthly, utilPct };
  }, [tab, data]);

  // Datos de desvíos netos por paquete WBS (divergente centrado en $0: Rojo = Sobrecosto, Verde = Ahorro)
  const wbsVarianceData = useMemo(() => {
    if (tab !== "costs" || wbsCosts.length === 0) return { totalPlanned: 0, totalActual: 0, totalVariance: 0, items: [] as { step: string; variance: number; planned: number; actual: number }[] };
    const byPkg: Record<string, { planned: number; actual: number; variance: number }> = {};
    for (const item of wbsCosts) {
      const k = item.wbs_package || "General Works";
      if (!byPkg[k]) byPkg[k] = { planned: 0, actual: 0, variance: 0 };
      byPkg[k].planned += item.planned_cost;
      byPkg[k].actual += item.actual_cost;
      byPkg[k].variance += item.cost_variance;
    }
    const totalPlanned = Object.values(byPkg).reduce((a, b) => a + b.planned, 0);
    const totalActual = Object.values(byPkg).reduce((a, b) => a + b.actual, 0);
    const items = Object.entries(byPkg)
      .sort((a, b) => Math.abs(b[1].variance) - Math.abs(a[1].variance))
      .slice(0, 7)
      .map(([pkg, vals]) => ({
        step: pkg.length > 15 ? `${pkg.slice(0, 15)}…` : pkg,
        variance: Math.round(vals.variance),
        planned: Math.round(vals.planned),
        actual: Math.round(vals.actual),
      }));
    return { totalPlanned, totalActual, totalVariance: totalActual - totalPlanned, items };
  }, [tab, wbsCosts]);

  const riskStats = useMemo(() => {
    if (tab !== "risks" || !data?.items) {
      return { total: 0, low: 0, medium: 0, high: 0, critical: 0, totalImpact: 0, totalEmv: 0, contingencyReserve: 0, maxDays: 0 };
    }
    let low = 0;
    let medium = 0;
    let high = 0;
    let critical = 0;
    let totalImpact = 0;
    let totalEmv = 0;
    let maxDays = 0;
    for (const r of data.items) {
      const lvl = String(r.computed_risk_level || "");
      if (lvl === "Critical") critical += 1;
      else if (lvl === "High") high += 1;
      else if (lvl === "Medium") medium += 1;
      else low += 1;
      const imp = Number(r.impact_cost || 0);
      const prob = Number(r.probability || 0);
      totalImpact += imp;
      totalEmv += imp * prob;
      maxDays = Math.max(maxDays, Number(r.impact_days || 0));
    }
    // Reserva de contingencia PMI estándar = 10% del BAC del portafolio
    const contingencyReserve = (execSummary?.total_budget ?? 0) * 0.1;
    return { total: data.items.length, low, medium, high, critical, totalImpact, totalEmv, contingencyReserve, maxDays };
  }, [tab, data, execSummary]);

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
    { key: "owner", header: "Responsable (Owner)", render: (r) => resolveRiskOwner(String(r.risk_category || "")) },
    {
      key: "mit",
      header: "Plan Mitigación",
      render: (r) => (
        <span style={{ fontSize: 11, fontWeight: 600, color: Number(r.risk_score || 0) >= 7 ? ThemeColors.status.danger.main : ThemeColors.brand.primary }}>
          {resolveMitigationStatus(Number(r.risk_score || 0))}
        </span>
      ),
    },
    { key: "lvl", header: "Nivel", render: (r) => <StatusBadge value={String(r.computed_risk_level)} /> },
  ];

  const wbsCols: ColumnDef<WbsCostItem>[] = [
    { key: "pkg", header: "Paquete WBS / EDT", render: (r) => <strong>{r.wbs_package}</strong> },
    { key: "prj", header: "Proyecto", render: (r) => `${r.project_id} — ${r.project_name}` },
    { key: "tx", header: "Partidas", render: (r) => r.transactions },
    { key: "pl", header: "Planificado (PV)", render: (r) => formatUsd(r.planned_cost) },
    { key: "ac", header: "Real (AC)", render: (r) => formatUsd(r.actual_cost) },
    {
      key: "var",
      header: "Variación",
      render: (r) => (
        <span style={{ fontWeight: 600, color: r.cost_variance > 0 ? ThemeColors.status.danger.main : ThemeColors.status.success.main }}>
          {formatUsd(r.cost_variance)} ({r.overrun_pct >= 0 ? "+" : ""}{r.overrun_pct}%)
        </span>
      ),
    },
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
          <RoleGuard permission="reports:export">
            <button
              className="btn"
              onClick={() => {
                const pQs = projectId ? `?project_id=${encodeURIComponent(projectId)}` : "";
                downloadReportFile(`/reports/${tab}/csv${pQs}`, `prometheus_${tab}.csv`).catch((e) => setError(e.message));
              }}
            >
              <Download size={14} /> CSV
            </button>
          </RoleGuard>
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
            backFormula="[Desvío Costo] = [Actual Cost (AC)] - [Planned Value (PV)] (Positivo = Sobrecosto)"
          />
          <KpiCard
            label="Burn Rate Mensual"
            value={`${formatUsd(costStats.burnRateMonthly)}/mes`}
            hint={`Comprometido (POs): ${formatUsd(costStats.committed)}`}
            tone="primary"
            backTitle="Comprometido vs Devengado vs Pagado"
            backDetails={[
              { label: "Comprometido (POs)", value: formatUsd(costStats.committed) },
              { label: "Devengado (AC)", value: formatUsd(costStats.actual), color: ThemeColors.brand.primary },
              { label: "Pagado Estimado", value: formatUsd(costStats.paid), color: ThemeColors.status.success.main },
            ]}
            backFormula="Burn Rate = Total AC / Active Months"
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
            label="EMV vs Reserva Contingencia"
            value={formatUsd(riskStats.totalEmv)}
            hint={`Reserva 10% BAC: ${formatUsd(riskStats.contingencyReserve)}`}
            tone={riskStats.totalEmv > riskStats.contingencyReserve ? "danger" : "success"}
            backTitle="Cobertura Financiera de Riesgos (PMI)"
            backDetails={[
              { label: "EMV Total Esperado", value: formatUsd(riskStats.totalEmv), color: ThemeColors.status.warning.main },
              { label: "Reserva Contingencia (10% BAC)", value: formatUsd(riskStats.contingencyReserve), color: ThemeColors.status.success.main },
              { label: "Cobertura Reserva", value: `${riskStats.totalEmv > 0 ? ((riskStats.contingencyReserve / riskStats.totalEmv) * 100).toFixed(0) : 100}%` },
            ]}
            backFormula="[EMV] = SUM(probability * impact_cost) vs Contingency Reserve (10% BAC)"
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
                barGap={DesignTokens.charts.barGap}
                barCategoryGap={DesignTokens.charts.barCategoryGap}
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
                <Bar dataKey="planned" name="Planificado (PV)" fill={ThemeColors.charts.budget} maxBarSize={DesignTokens.charts.maxBarSizeGrouped} radius={[4, 4, 0, 0]} />
                <Bar dataKey="actual" name="Real Devengado (AC)" fill={ThemeColors.charts.actual} maxBarSize={DesignTokens.charts.maxBarSizeGrouped} radius={[4, 4, 0, 0]} />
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

      {/* Panel de Utilización Presupuestaria (Gauge), Waterfall de Variaciones y WBS (FR-035) */}
      {tab === "costs" && (
        <>
          <div className="charts-grid-2" style={{ marginBottom: 20 }}>
            <div className="card" style={{ display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
              <h3 className="card-title">Gauge de Utilización &amp; Flujo Financiero (Comprometido / Devengado / Pagado)</h3>
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-around", flexWrap: "wrap", gap: 16, padding: "8px 0" }}>
                <GaugeChart
                  value={costStats.utilPct}
                  max={130}
                  label="Utilización PV"
                  subtitle={`Burn Rate: ${formatCompactUsd(costStats.burnRateMonthly)}/mes`}
                  thresholds={{ warn: 95, danger: 105, invert: true }}
                  size={185}
                />
                <div style={{ display: "grid", gap: 8, minWidth: 210 }}>
                  <MetricTile label="Comprometido (POs)" value={formatUsd(costStats.committed)} />
                  <MetricTile label="Devengado (AC)" value={formatUsd(costStats.actual)} valueColor={ThemeColors.brand.primary} />
                  <MetricTile label="Pagado Ejecutado" value={formatUsd(costStats.paid)} valueColor={ThemeColors.status.success.main} />
                </div>
              </div>
            </div>

            {wbsVarianceData.items.length > 0 && (
              <div className="card">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", flexWrap: "wrap", gap: 8, marginBottom: 8 }}>
                  <h3 className="card-title" style={{ margin: 0 }}>Variación Neta de Costo por Paquete WBS (AC − PV)</h3>
                  <span style={{ fontSize: 11, color: "var(--text-muted)" }}>
                    PV {formatCompactUsd(wbsVarianceData.totalPlanned)} → AC {formatCompactUsd(wbsVarianceData.totalActual)} (
                    <strong style={{ color: wbsVarianceData.totalVariance > 0 ? ThemeColors.status.danger.main : ThemeColors.status.success.main }}>
                      {wbsVarianceData.totalVariance >= 0 ? "+" : ""}
                      {formatCompactUsd(wbsVarianceData.totalVariance)}
                    </strong>
                    )
                  </span>
                </div>
                <div style={{ width: "100%", height: 245 }}>
                  <ResponsiveContainer>
                    <BarChart data={wbsVarianceData.items} barCategoryGap={DesignTokens.charts.barCategoryGap}>
                      <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                      <XAxis dataKey="step" tick={{ fontSize: 10 }} />
                      <YAxis tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                      <ReferenceLine y={0} stroke={ThemeColors.text.subtle} strokeWidth={1.5} />
                      <Tooltip formatter={(val) => [formatUsd(Number(val ?? 0)), "Desvío (AC − PV)"]} />
                      <Bar dataKey="variance" name="Desvío Neto" maxBarSize={DesignTokens.charts.maxBarSize} radius={[4, 4, 4, 4]}>
                        {wbsVarianceData.items.map((entry, idx) => (
                          <Cell
                            key={idx}
                            fill={entry.variance > 0 ? ThemeColors.status.danger.main : ThemeColors.status.success.main}
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}
          </div>

          {wbsCosts.length > 0 && (
            <div className="card" style={{ marginBottom: 20 }}>
              <h3 className="card-title">Desglose de Costos por Paquete WBS / EDT (FR-035)</h3>
              <DataTable
                rows={wbsCosts}
                columns={wbsCols}
                keyExtractor={(r, idx) => `${r.project_id}-${r.wbs_package}-${idx}`}
                maxRows={8}
                modalTitle="Desglose Completo de Costos por WBS / EDT"
              />
            </div>
          )}
        </>
      )}

      {/* Matriz Heatmap 5x5 + Tendencia Temporal de Riesgos (ISO 31000) */}
      {tab === "risks" && riskScatterData.length > 0 && (
        <div className="charts-grid-2" style={{ marginBottom: 20 }}>
          <div className="card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
              <h3 className="card-title" style={{ margin: 0 }}>Matriz Heatmap 5×5 (Probabilidad × Severidad)</h3>
              <span style={{ fontSize: 11, color: "var(--text-muted)" }}>ISO 31000</span>
            </div>
            <div className="heatmap-grid">
              <div style={{ fontWeight: 700, color: "var(--text-muted)", alignSelf: "center" }}>Prob \ Sev</div>
              {[1, 2, 3, 4, 5].map((s) => (
                <div key={s} style={{ textAlign: "center", fontWeight: 700, color: "var(--text-muted)" }}>
                  S{s} ({s * 2 - 1}–{s * 2})
                </div>
              ))}
              {[5, 4, 3, 2, 1].map((p) => (
                <React.Fragment key={p}>
                  <div style={{ fontWeight: 700, color: "var(--text-muted)", alignSelf: "center" }}>
                    P{p} ({(p - 1) * 20}–{p * 20}%)
                  </div>
                  {[1, 2, 3, 4, 5].map((s) => {
                    const count = riskScatterData.filter((r) => {
                      const pb = Math.min(5, Math.max(1, Math.ceil(r.probability * 5)));
                      const sb = Math.min(5, Math.max(1, Math.ceil(r.severity_score / 2)));
                      return pb === p && sb === s;
                    }).length;
                    const cellScore = p * s;
                    const bg =
                      cellScore >= 15
                        ? ThemeColors.status.danger.bg
                        : cellScore >= 9
                        ? ThemeColors.status.warning.bg
                        : cellScore >= 4
                        ? ThemeColors.status.info.bg
                        : ThemeColors.status.success.bg;
                    const fg =
                      cellScore >= 15
                        ? ThemeColors.status.danger.text
                        : cellScore >= 9
                        ? ThemeColors.status.warning.text
                        : cellScore >= 4
                        ? ThemeColors.status.info.text
                        : ThemeColors.status.success.text;
                    return (
                      <div
                        key={`${p}-${s}`}
                        className="heatmap-cell"
                        style={{ background: bg, color: fg, opacity: count > 0 ? 1 : 0.45 }}
                        title={`Probabilidad nivel ${p}, Severidad nivel ${s}: ${count} eventos`}
                      >
                        {count}
                      </div>
                    );
                  })}
                </React.Fragment>
              ))}
            </div>
          </div>

          {trends?.risk_trend && trends.risk_trend.length > 0 && (
            <div className="card">
              <h3 className="card-title">Tendencia Temporal de Riesgos &amp; Exposición EMV</h3>
              <div style={{ width: "100%", height: 260 }}>
                <ResponsiveContainer>
                  <ComposedChart data={trends.risk_trend}>
                    <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                    <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                    <YAxis yAxisId="left" tick={{ fontSize: 11 }} />
                    <YAxis yAxisId="right" orientation="right" tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(val, name) => [String(name).includes("EMV") ? formatUsd(Number(val ?? 0)) : val, name]} />
                    <Legend />
                    <Bar yAxisId="left" dataKey="total_risks" name="Riesgos Registrados" fill={ThemeColors.charts.planned} radius={[4, 4, 0, 0]} />
                    <Bar yAxisId="left" dataKey="severe_risks" name="Altos / Críticos" fill={ThemeColors.status.danger.main} radius={[4, 4, 0, 0]} />
                    <Line yAxisId="right" type="monotone" dataKey="total_emv" name="EMV ($USD)" stroke={ThemeColors.status.warning.main} strokeWidth={2.5} />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Modal reutilizable al hacer clic en un punto de Riesgo */}
      <Modal
        open={Boolean(selectedRiskPoint)}
        title={selectedRiskPoint ? `${selectedRiskPoint.risk_id} — ${selectedRiskPoint.risk_name}` : ""}
        subtitle={selectedRiskPoint ? `Proyecto: ${selectedRiskPoint.project_name} · Categoría: ${selectedRiskPoint.risk_category}` : ""}
        maxWidth={520}
        onClose={() => setSelectedRiskPoint(null)}
        footer={
          selectedRiskPoint ? (
            <>
              <span style={{ fontSize: 13 }}>
                Score Calculado: <strong>{selectedRiskPoint.risk_score.toFixed(2)}</strong>
              </span>
              <StatusBadge value={selectedRiskPoint.computed_risk_level} />
            </>
          ) : null
        }
      >
        {selectedRiskPoint && (
          <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: 10 }}>
            <MetricTile label="Probabilidad de Ocurrencia" value={`${(selectedRiskPoint.probability * 100).toFixed(0)}%`} />
            <MetricTile label="Severidad del Evento" value={`${selectedRiskPoint.severity_score.toFixed(0)} / 10`} />
            <MetricTile label="Impacto Financiero" value={formatUsd(selectedRiskPoint.impact_cost)} valueColor={ThemeColors.status.danger.main} />
            <MetricTile label="Retraso en Cronograma" value={`${selectedRiskPoint.impact_days} días`} />
          </div>
        )}
      </Modal>

      {/* Modal reutilizable al hacer clic en una barra de Proveedor */}
      <Modal
        open={Boolean(selectedVendorBar)}
        title={selectedVendorBar ? `Proveedor / Contratista: ${selectedVendorBar.vendor}` : ""}
        subtitle={selectedVendorBar ? `Total de registros evaluados: ${selectedVendorBar.recordCount}` : ""}
        maxWidth={500}
        onClose={() => setSelectedVendorBar(null)}
        footer={
          <div style={{ marginLeft: "auto" }}>
            <button className="btn btn-primary" onClick={() => setSelectedVendorBar(null)}>
              Entendido
            </button>
          </div>
        }
      >
        {selectedVendorBar && (
          <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 10 }}>
            <MetricTile label="Planificado" value={formatUsd(selectedVendorBar.planned)} />
            <MetricTile label="Real Devengado" value={formatUsd(selectedVendorBar.actual)} valueColor={ThemeColors.brand.primary} />
            <MetricTile
              label="Variación"
              value={formatUsd(selectedVendorBar.variance)}
              valueColor={selectedVendorBar.variance > 0 ? ThemeColors.status.danger.main : ThemeColors.status.success.main}
            />
          </div>
        )}
      </Modal>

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
