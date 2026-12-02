import React, { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Download, Eye, FileSpreadsheet, Filter, TrendingUp, AlertTriangle, CheckCircle2 } from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest, downloadReportFile } from "../api/client";
import { ColumnDef, DataTable } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { MetricTile } from "../components/ui/MetricTile";
import { Modal } from "../components/ui/Modal";
import { ProgressBar } from "../components/ui/ProgressBar";
import { RoleGuard } from "../components/ui/RoleGuard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { CashFlowOut, ExecutiveSummaryOut, PortfolioTrendsOut, ProjectDashboardOut } from "../types/api";
import { formatCompactUsd, formatUsd } from "../utils/format";
import { AppIcons, DesignTokens, ThemeColors, RISK_COLORS, getCpiColor, getSpiColor } from "../theme";

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const [summary, setSummary] = useState<ExecutiveSummaryOut | null>(null);
  const [trends, setTrends] = useState<PortfolioTrendsOut | null>(null);
  const [cashflow, setCashflow] = useState<CashFlowOut | null>(null);
  const [projects, setProjects] = useState<ProjectDashboardOut[]>([]);
  const [allCountries, setAllCountries] = useState<string[]>([]);
  const [allTypes, setAllTypes] = useState<string[]>([]);
  const [selectedBarProject, setSelectedBarProject] = useState<ProjectDashboardOut | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [countryFilter, setCountryFilter] = useState<string>("");
  const [typeFilter, setTypeFilter] = useState<string>("");
  const [dateFrom, setDateFrom] = useState<string>("");
  const [dateTo, setDateTo] = useState<string>("");
  const [searchText, setSearchText] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const trendQs = new URLSearchParams();
    if (dateFrom) trendQs.set("date_from", dateFrom);
    if (dateTo) trendQs.set("date_to", dateTo);
    if (typeFilter) trendQs.set("project_type", typeFilter);
    if (countryFilter) trendQs.set("country", countryFilter);

    const projQs = new URLSearchParams();
    if (statusFilter) projQs.set("status", statusFilter);
    if (typeFilter) projQs.set("project_type", typeFilter);
    if (countryFilter) projQs.set("country", countryFilter);

    Promise.all([
      apiRequest<ExecutiveSummaryOut>(`/analytics/executive-summary${projQs.toString() ? `?${projQs}` : ""}`),
      apiRequest<PortfolioTrendsOut>(`/analytics/portfolio-trends${trendQs.toString() ? `?${trendQs}` : ""}`),
      apiRequest<ProjectDashboardOut[]>(`/analytics/projects${projQs.toString() ? `?${projQs}` : ""}`),
      apiRequest<CashFlowOut>(`/analytics/cashflow${trendQs.toString() ? `?${trendQs}` : ""}`),
    ])
      .then(([s, t, p, cf]) => {
        if (!active) return;
        setSummary(s);
        setTrends(t);
        setProjects(p);
        setCashflow(cf);
        if (!countryFilter && !typeFilter && !statusFilter) {
          setAllCountries(Array.from(new Set(p.map((x) => x.location_country).filter(Boolean) as string[])).sort());
          setAllTypes(Array.from(new Set(p.map((x) => x.project_type).filter(Boolean) as string[])).sort());
        }
      })
      .catch((err) => active && setError(err.message));

    return () => {
      active = false;
    };
  }, [statusFilter, countryFilter, typeFilter, dateFrom, dateTo]);

  const filteredProjects = useMemo(() => {
    if (!searchText.trim()) return projects;
    const q = searchText.toLowerCase();
    return projects.filter(
      (p) =>
        p.project_id.toLowerCase().includes(q) ||
        p.project_name.toLowerCase().includes(q) ||
        (p.project_type || "").toLowerCase().includes(q)
    );
  }, [projects, searchText]);

  const healthCounts = useMemo(() => {
    let onTrack = 0;
    let atRisk = 0;
    let critical = 0;
    for (const p of projects) {
      if (p.performance_status === "On Track") onTrack += 1;
      else if (p.performance_status === "At Risk") atRisk += 1;
      else critical += 1;
    }
    return { onTrack, atRisk, critical };
  }, [projects]);

  // Cálculo de tendencia EVM (Crecimiento de costo y desvío acumulado en los últimos 3 meses)
  const evmTrendMetrics = useMemo(() => {
    if (!trends?.monthly_costs || trends.monthly_costs.length === 0) return null;
    const list = trends.monthly_costs;
    const last = list[list.length - 1];
    const prev = list.length >= 2 ? list[list.length - 2] : last;
    const costGrowthMoM = prev.actual_cost > 0 ? ((last.actual_cost - prev.actual_cost) / prev.actual_cost) * 100 : 0;
    const currentVariance = last.actual_cost - last.planned_cost;
    const totalActual = list.reduce((acc, c) => acc + c.actual_cost, 0);
    const totalPlanned = list.reduce((acc, c) => acc + c.planned_cost, 0);
    const varianceRatio = totalPlanned > 0 ? ((totalActual - totalPlanned) / totalPlanned) * 100 : 0;
    return {
      lastPeriod: last.period,
      costGrowthMoM,
      currentVariance,
      varianceRatio,
      totalActual,
      totalPlanned,
    };
  }, [trends]);

  const handleExport = async (fmt: "pdf" | "excel" | "csv") => {
    setExporting(fmt);
    try {
      const ext = fmt === "excel" ? "xlsx" : fmt;
      const qs = new URLSearchParams();
      if (fmt === "csv") {
        if (statusFilter) qs.set("status", statusFilter);
        if (typeFilter) qs.set("project_type", typeFilter);
      }
      const suffix = qs.toString() ? `?${qs}` : "";
      await downloadReportFile(`/reports/executive/${fmt}${suffix}`, `prometheus_executive_report.${ext}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error al exportar");
    } finally {
      setExporting(null);
    }
  };

  const projectColumns: ColumnDef<ProjectDashboardOut>[] = [
    { key: "id", header: "Código", render: (r) => <strong>{r.project_id}</strong> },
    { key: "name", header: "Proyecto", render: (r) => r.project_name },
    { key: "type", header: "Sector", render: (r) => r.project_type || "-" },
    { key: "budget", header: "Presupuesto (BAC)", render: (r) => formatUsd(r.budget) },
    { key: "actual", header: "Costo Real (AC)", render: (r) => formatUsd(r.total_actual_cost) },
    { key: "ev", header: "Valor Ganado (EV)", render: (r) => formatUsd(r.earned_value ?? 0) },
    {
      key: "spi",
      header: "SPI",
      render: (r) => (
        <span style={{ fontWeight: 600, color: getSpiColor(r.avg_spi) }}>
          {r.avg_spi.toFixed(2)}
        </span>
      ),
    },
    {
      key: "cpi",
      header: "CPI",
      render: (r) => {
        const cpi = r.cpi ?? 1.0;
        return (
          <span style={{ fontWeight: 600, color: getCpiColor(cpi) }}>
            {cpi.toFixed(2)}
          </span>
        );
      },
    },
    {
      key: "progress",
      header: "Avance Físico",
      render: (r) => <ProgressBar value={r.latest_actual_progress} />,
    },
    { key: "perf", header: "Estado", render: (r) => <StatusBadge value={r.performance_status} /> },
    {
      key: "detail",
      header: "Ficha 360°",
      render: (r) => (
        <button className="btn" onClick={() => navigate(`/projects/${encodeURIComponent(r.project_id)}`)}>
          <Eye size={13} /> Detalle
        </button>
      ),
    },
  ];

  // Índices EVM reales calculados en el Data Warehouse (CPI = EV / AC)
  const globalEv = summary?.total_earned_value ?? 0;
  const globalCpi = summary?.avg_cpi ?? (summary && summary.total_actual_cost > 0 ? globalEv / summary.total_actual_cost : 1.0);
  const globalCvEvm = summary?.total_cost_variance_evm ?? (globalEv - (summary?.total_actual_cost ?? 0));
  const globalEac = summary?.total_eac ?? (summary ? summary.total_budget / Math.max(globalCpi, 0.1) : 0);
  const globalEtc = summary?.total_etc ?? Math.max(globalEac - (summary?.total_actual_cost ?? 0), 0);
  const globalVac = summary?.total_vac ?? ((summary?.total_budget ?? 0) - globalEac);
  const globalTcpi = summary?.global_tcpi;
  const budgetUtilPct = summary?.budget_utilization_pct ?? (summary && summary.total_budget > 0 ? (summary.total_actual_cost / summary.total_budget) * 100 : 0);
  const costDeltaPct = summary && summary.total_planned_cost > 0
    ? ((summary.total_actual_cost - summary.total_planned_cost) / summary.total_planned_cost) * 100
    : 0;

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20, flexWrap: "wrap", gap: 12 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 22 }}>Resumen Ejecutivo del Portafolio</h1>
          <p style={{ margin: "4px 0 0", fontSize: 13, color: "var(--text-muted)" }}>
            Control Tower Corporativo EVM (PMI) — Pulsa sobre cualquier barra o tarjeta KPI para auditar fórmulas y desvíos
          </p>
        </div>

        <RoleGuard permission="reports:export">
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button className="btn" disabled={exporting !== null} onClick={() => handleExport("csv")}>
              <AppIcons.business.report size={15} />
              {exporting === "csv" ? "Generando..." : "Exportar CSV"}
            </button>
            <button className="btn" disabled={exporting !== null} onClick={() => handleExport("excel")}>
              <FileSpreadsheet size={15} />
              {exporting === "excel" ? "Generando..." : "Exportar Excel"}
            </button>
            <button className="btn btn-primary" disabled={exporting !== null} onClick={() => handleExport("pdf")}>
              <Download size={15} />
              {exporting === "pdf" ? "Generando..." : "Exportar PDF"}
            </button>
          </div>
        </RoleGuard>
      </div>

      {error && (
        <div className="card" style={{ borderColor: "var(--danger)", color: "var(--danger)", marginBottom: 16 }}>
          {error}
        </div>
      )}

      {/* Barra de Filtros Globales (Fechas, Región/País, Sector Industrial) */}
      <div className="card" style={{ marginBottom: 16, padding: "10px 14px", display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
        <span style={{ fontSize: 12, fontWeight: 600, display: "inline-flex", alignItems: "center", gap: 5, color: "var(--text-muted)" }}>
          <Filter size={14} /> Filtros Globales:
        </span>
        <select className="select" style={{ maxWidth: 165 }} value={countryFilter} onChange={(e) => setCountryFilter(e.target.value)}>
          <option value="">Todos los países</option>
          {allCountries.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
        <select className="select" style={{ maxWidth: 175 }} value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
          <option value="">Todos los sectores</option>
          {allTypes.map((t) => (
            <option key={t} value={t}>{t}</option>
          ))}
        </select>
        <input type="date" className="input" style={{ maxWidth: 150 }} value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} title="Fecha desde" />
        <input type="date" className="input" style={{ maxWidth: 150 }} value={dateTo} onChange={(e) => setDateTo(e.target.value)} title="Fecha hasta" />
        {(countryFilter || typeFilter || dateFrom || dateTo || statusFilter) && (
          <button
            className="btn"
            style={{ fontSize: 12 }}
            onClick={() => {
              setCountryFilter("");
              setTypeFilter("");
              setDateFrom("");
              setDateTo("");
              setStatusFilter("");
            }}
          >
            Limpiar filtros
          </button>
        )}
      </div>

      {summary && (
        <div className="kpi-grid">
          <KpiCard
            label="Salud del Portafolio"
            value={`${summary.active_projects} / ${summary.total_projects} Activos`}
            hint={`${healthCounts.onTrack} On Track · ${healthCounts.atRisk} At Risk · ${healthCounts.critical} Critical`}
            tone={healthCounts.critical > healthCounts.onTrack ? "danger" : "success"}
            backTitle="Semáforo Compuesto (SPI & CPI)"
            backDescription="Estado global de proyectos según desempeño de plazo y costo."
            backDetails={[
              { label: "On Track (≥ 0.95)", value: `${healthCounts.onTrack} proy.`, color: ThemeColors.status.success.main },
              { label: "At Risk (0.85–0.94)", value: `${healthCounts.atRisk} proy.`, color: ThemeColors.status.warning.main },
              { label: "Critical (< 0.85)", value: `${healthCounts.critical} proy.`, color: ThemeColors.status.danger.main },
            ]}
            backFormula="MIN(SPI, CPI) ≥ 0.95 On Track · ≥ 0.85 At Risk · < 0.85 Critical"
          />
          <KpiCard
            label="Presupuesto (BAC) & Utilización"
            value={formatUsd(summary.total_budget)}
            hint={`Utilización: ${budgetUtilPct.toFixed(1)}% · Mtto Flota: ${formatUsd(summary.total_maintenance_cost)}`}
            tone="primary"
            backTitle="Proyección Financiera EVM"
            backDescription="Costo total estimado al cierre y saldo proyectado frente al BAC."
            backDetails={[
              { label: "EAC (Al Cierre)", value: formatUsd(globalEac), color: ThemeColors.brand.purple },
              { label: "ETC (Por Gastar)", value: formatUsd(globalEtc) },
              { label: "VAC (BAC - EAC)", value: formatUsd(globalVac), color: globalVac < 0 ? ThemeColors.status.danger.main : ThemeColors.status.success.main },
            ]}
            backFormula="EAC = BAC / CPI · ETC = EAC - AC · VAC = BAC - EAC"
          />
          <KpiCard
            label="Valor Ganado (EV) vs Real (AC)"
            value={formatUsd(globalEv)}
            hint={`AC: ${formatUsd(summary.total_actual_cost)} · CV: ${formatUsd(globalCvEvm)}`}
            tone={globalCvEvm < 0 ? (costDeltaPct > 5 ? "danger" : "warning") : "success"}
            backTitle="Variación de Costo EVM (PMI)"
            backDescription="Compara el valor del trabajo ejecutado (EV) contra el gasto real (AC)."
            backDetails={[
              { label: "Valor Ganado (EV)", value: formatUsd(globalEv), color: ThemeColors.status.success.main },
              { label: "Costo Real (AC)", value: formatUsd(summary.total_actual_cost), color: ThemeColors.brand.primary },
              { label: "Cost Variance (CV)", value: formatUsd(globalCvEvm), color: globalCvEvm < 0 ? ThemeColors.status.danger.main : ThemeColors.status.success.main },
            ]}
            backFormula="EV = PV × SPI · CV = EV - AC"
          />
          <KpiCard
            label="Índices EVM (SPI / CPI)"
            value={`${summary.avg_spi.toFixed(2)} / ${globalCpi.toFixed(2)}`}
            hint={`TCPI requerido: ${globalTcpi !== null && globalTcpi !== undefined ? globalTcpi.toFixed(2) : "N/A"}`}
            tone={Math.min(summary.avg_spi, globalCpi) >= 0.95 ? "success" : Math.min(summary.avg_spi, globalCpi) >= 0.85 ? "warning" : "danger"}
            backTitle="Eficiencia de Plazo y Costo"
            backDescription="Mide avance por dólar planificado (SPI) y valor generado por dólar gastado (CPI)."
            backDetails={[
              { label: "SPI (Cronograma)", value: summary.avg_spi.toFixed(2), color: getSpiColor(summary.avg_spi) },
              { label: "CPI (Costo)", value: globalCpi.toFixed(2), color: getCpiColor(globalCpi) },
              { label: "TCPI Requerido", value: globalTcpi !== null && globalTcpi !== undefined ? globalTcpi.toFixed(2) : "N/A" },
            ]}
            backFormula="SPI = EV / PV · CPI = EV / AC · TCPI = (BAC-EV)/(BAC-AC)"
          />
          <KpiCard
            label="Severidad de Riesgo & HH"
            value={`Score ${summary.avg_risk_score.toFixed(1)}`}
            hint={`${Math.round(summary.total_hours_worked).toLocaleString()} hrs hombre invertidas`}
            tone={summary.avg_risk_score >= 4 ? "warning" : "primary"}
            backTitle="Exposición Operativa y Talento"
            backDescription="Nivel promedio de riesgo del portafolio y esfuerzo laboral acumulado."
            backDetails={[
              { label: "Severidad Media", value: `${summary.avg_risk_score.toFixed(1)} / 10` },
              { label: "Horas Hombre", value: `${Math.round(summary.total_hours_worked).toLocaleString()} h` },
              { label: "Avance Físico", value: `${(projects.reduce((a, b) => a + b.latest_actual_progress, 0) / (projects.length || 1)).toFixed(1)}%` },
            ]}
            backFormula="Risk Score = Probabilidad × Severidad"
          />
          {cashflow && (
            <KpiCard
              label="Margen Operativo & Cash-Flow"
              value={`${cashflow.summary.operating_margin_pct.toFixed(1)}%`}
              hint={`Flujo Neto: ${formatUsd(cashflow.summary.net_operating_cashflow)}`}
              tone={cashflow.summary.operating_margin_pct >= 12 ? "success" : cashflow.summary.operating_margin_pct >= 5 ? "warning" : "danger"}
              backTitle="Rentabilidad y Liquidez (FR-030)"
              backDescription="Margen operativo neto entre ingresos devengados y egresos reales."
              backDetails={[
                { label: "Ingresos Dev.", value: formatUsd(cashflow.summary.total_earned_revenue), color: ThemeColors.status.success.main },
                { label: "Egresos Reales", value: formatUsd(cashflow.summary.total_actual_outflow), color: ThemeColors.brand.primary },
                { label: "Flujo Neto", value: formatUsd(cashflow.summary.net_operating_cashflow) },
              ]}
              backFormula="Margen = (Ingresos - Egresos) / Ingresos"
            />
          )}
        </div>
      )}

      {/* Franja de Tendencias y Criterios Analíticos */}
      {evmTrendMetrics && (
        <div
          className="card"
          style={{
            marginBottom: 18,
            padding: "12px 18px",
            background: `linear-gradient(90deg, ${ThemeColors.surface.muted} 0%, ${ThemeColors.surface.bg} 100%)`,
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: 14,
            borderLeft: `4px solid ${ThemeColors.brand.primaryMuted}`,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <TrendingUp size={20} color={ThemeColors.brand.primaryMuted} />
            <div>
              <strong style={{ fontSize: 13 }}>Diagnóstico de Tendencia EVM (Último Período {evmTrendMetrics.lastPeriod}):</strong>
              <span style={{ fontSize: 13, color: "var(--text-muted)", marginLeft: 6 }}>
                Variación del período: <strong>{formatUsd(evmTrendMetrics.currentVariance)}</strong> · Crecimiento mensual del gasto:{" "}
                <strong style={{ color: evmTrendMetrics.costGrowthMoM > 0 ? ThemeColors.status.danger.main : ThemeColors.status.success.main }}>
                  {evmTrendMetrics.costGrowthMoM >= 0 ? "+" : ""}
                  {evmTrendMetrics.costGrowthMoM.toFixed(1)}% MoM
                </strong>
              </span>
            </div>
          </div>
          <div style={{ display: "flex", gap: 14, fontSize: 12 }}>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
              <CheckCircle2 size={13} color={ThemeColors.status.success.main} /> <strong>{healthCounts.onTrack}</strong> En meta
            </span>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
              <AlertTriangle size={13} color={ThemeColors.status.warning.main} /> <strong>{healthCounts.atRisk}</strong> Observados
            </span>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
              <AlertTriangle size={13} color={ThemeColors.status.danger.main} /> <strong>{healthCounts.critical}</strong> Críticos
            </span>
          </div>
        </div>
      )}

      {/* Gráficos Ejecutivos en Grid 2x2 interactivo */}
      <div className="charts-grid-2">
        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 6 }}>
            <h3 className="card-title" style={{ margin: 0 }}>Presupuesto vs Costo Real por Proyecto</h3>
            <span style={{ fontSize: 11, color: "var(--text-muted)" }}>Haz clic en una barra para ver detalle</span>
          </div>
          <div style={{ width: "100%", height: 265 }}>
            <ResponsiveContainer>
              <BarChart
                data={projects.slice(0, 8)}
                onClick={(e: any) => {
                  if (e && e.activePayload && e.activePayload.length > 0) {
                    setSelectedBarProject(e.activePayload[0].payload as ProjectDashboardOut);
                  }
                }}
                style={{ cursor: "pointer" }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                <XAxis dataKey="project_id" tick={{ fontSize: 11 }} />
                <YAxis tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                <Tooltip
                  formatter={(val, name) => [formatUsd(Number(val ?? 0)), name]}
                  labelFormatter={(lbl) => {
                    const found = projects.find((p) => p.project_id === lbl);
                    return found ? `${found.project_id} — ${found.project_name}` : String(lbl);
                  }}
                />
                <Legend />
                <Bar dataKey="budget" name="Presupuesto (BAC)" fill={ThemeColors.charts.budget} maxBarSize={DesignTokens.charts.maxBarSizeGrouped} radius={[5, 5, 0, 0]} />
                <Bar dataKey="total_actual_cost" name="Costo Real (AC)" fill={ThemeColors.charts.actual} maxBarSize={DesignTokens.charts.maxBarSizeGrouped} radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {trends && (
          <div className="card">
            <h3 className="card-title">Tendencia Mensual de Costos (Planificado vs Real EVM)</h3>
            <div style={{ width: "100%", height: 265 }}>
              <ResponsiveContainer>
                <AreaChart data={trends.monthly_costs}>
                  <defs>
                    <linearGradient id="gradPlan" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor={ThemeColors.charts.planned} stopOpacity={0.18} />
                      <stop offset="95%" stopColor={ThemeColors.charts.planned} stopOpacity={0} />
                    </linearGradient>
                    <linearGradient id="gradActual" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor={ThemeColors.charts.actual} stopOpacity={0.22} />
                      <stop offset="95%" stopColor={ThemeColors.charts.actual} stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                  <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                  <YAxis tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(val, name) => [formatUsd(Number(val ?? 0)), name]} />
                  <Legend />
                  <Area type="monotone" dataKey="planned_cost" name="Planificado (PV)" stroke={ThemeColors.charts.planned} strokeDasharray="5 4" strokeWidth={2} fill="url(#gradPlan)" />
                  <Area type="monotone" dataKey="actual_cost" name="Costo Real (AC)" stroke={ThemeColors.charts.actual} strokeWidth={2.5} fill="url(#gradActual)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}

        {trends && (
          <div className="card">
            <h3 className="card-title">Inversión y Gasto Real por Sector Industrial</h3>
            <div style={{ width: "100%", height: 255 }}>
              <ResponsiveContainer>
                <BarChart data={trends.cost_by_type} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} horizontal={false} />
                  <XAxis type="number" tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey="project_type" width={105} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(val, name) => [formatUsd(Number(val ?? 0)), name]} />
                  <Legend />
                  <Bar dataKey="budget" name="Presupuesto (BAC)" fill={ThemeColors.charts.budget} maxBarSize={DesignTokens.charts.maxBarSizeGrouped} radius={[0, 4, 4, 0]} />
                  <Bar dataKey="actual_cost" name="Costo Real (AC)" fill={ThemeColors.charts.actual} maxBarSize={DesignTokens.charts.maxBarSizeGrouped} radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}

        {trends && (
          <div className="card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 4 }}>
              <h3 className="card-title" style={{ margin: 0 }}>Severidad de Riesgos por Nivel</h3>
              <span style={{ fontSize: 11, color: "var(--text-muted)" }}>Total: {trends.risk_distribution.reduce((a, b) => a + b.count, 0)}</span>
            </div>
            <div style={{ width: "100%", height: 255 }}>
              <ResponsiveContainer>
                <PieChart margin={{ top: 10, right: 24, bottom: 10, left: 24 }}>
                  <Pie
                    data={trends.risk_distribution}
                    dataKey="count"
                    nameKey="level"
                    innerRadius={46}
                    outerRadius={70}
                    paddingAngle={4}
                    label={({ name, percent }: { name?: string; percent?: number }) => `${name || ""} ${((percent || 0) * 100).toFixed(0)}%`}
                  >
                    {trends.risk_distribution.map((entry) => (
                      <Cell key={entry.level} fill={RISK_COLORS[entry.level] || ThemeColors.status.neutral.main} />
                    ))}
                  </Pie>
                  <Tooltip formatter={(val, name) => [`${val} riesgos`, `Nivel ${name}`]} />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}

        {trends?.monthly_evm_indices && trends.monthly_evm_indices.length > 0 && (
          <div className="card">
            <h3 className="card-title">Tendencia Histórica de Eficiencia EVM (CPI &amp; SPI)</h3>
            <div style={{ width: "100%", height: 255 }}>
              <ResponsiveContainer>
                <LineChart data={trends.monthly_evm_indices}>
                  <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                  <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0.6, 1.3]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <ReferenceLine y={1.0} stroke={ThemeColors.status.success.main} strokeDasharray="4 4" label={{ value: "Meta 1.0", fontSize: 10, fill: ThemeColors.status.success.main }} />
                  <ReferenceLine y={0.85} stroke={ThemeColors.status.danger.main} strokeDasharray="3 3" label={{ value: "Crítico 0.85", fontSize: 10, fill: ThemeColors.status.danger.main }} />
                  <Line type="monotone" dataKey="spi" name="SPI (Plazo)" stroke={ThemeColors.brand.primary} strokeWidth={2.5} dot={{ r: 3 }} />
                  <Line type="monotone" dataKey="cpi" name="CPI (Costo)" stroke={ThemeColors.brand.purple} strokeWidth={2.5} dot={{ r: 3 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}

        {cashflow && cashflow.series.length > 0 && (
          <div className="card">
            <h3 className="card-title">Cash-Flow Operativo Mensual y Acumulado (FR-030)</h3>
            <div style={{ width: "100%", height: 255 }}>
              <ResponsiveContainer>
                <ComposedChart data={cashflow.series}>
                  <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                  <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                  <YAxis tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(val, name) => [formatUsd(Number(val ?? 0)), name]} />
                  <Legend />
                  <Bar dataKey="earned_revenue" name="Ingreso Devengado" fill={ThemeColors.status.success.main} radius={[4, 4, 0, 0]} />
                  <Bar dataKey="actual_outflow" name="Egreso Real" fill={ThemeColors.status.warning.main} radius={[4, 4, 0, 0]} />
                  <Line type="monotone" dataKey="cumulative_cashflow" name="Cash-Flow Acumulado" stroke={ThemeColors.brand.primary} strokeWidth={2.5} dot={false} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}
      </div>

      {/* Modal reutilizable de detalle rápido al hacer clic en una barra */}
      <Modal
        open={Boolean(selectedBarProject)}
        title={selectedBarProject ? `${selectedBarProject.project_id} — ${selectedBarProject.project_name}` : ""}
        subtitle={`Sector: ${selectedBarProject?.project_type || "General"}`}
        onClose={() => setSelectedBarProject(null)}
        footer={
          selectedBarProject ? (
            <>
              <StatusBadge value={selectedBarProject.performance_status} />
              <button
                className="btn btn-primary"
                onClick={() => {
                  const target = selectedBarProject.project_id;
                  setSelectedBarProject(null);
                  navigate(`/projects/${encodeURIComponent(target)}`);
                }}
              >
                <Eye size={14} /> Abrir Ficha 360° Completa
              </button>
            </>
          ) : null
        }
      >
        {selectedBarProject && (
          <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: 10 }}>
            <MetricTile label="Presupuesto Base (BAC)" value={formatUsd(selectedBarProject.budget)} />
            <MetricTile label="Costo Real Acumulado (AC)" value={formatUsd(selectedBarProject.total_actual_cost)} valueColor={ThemeColors.brand.primary} />
            <MetricTile label="Valor Ganado (EV)" value={formatUsd(selectedBarProject.earned_value ?? 0)} valueColor={ThemeColors.status.success.main} />
            <MetricTile label="EAC Proyectado" value={formatUsd(selectedBarProject.eac ?? selectedBarProject.budget)} valueColor={ThemeColors.brand.purple} />
            <MetricTile label="Índices SPI / CPI" value={`${selectedBarProject.avg_spi.toFixed(2)} / ${(selectedBarProject.cpi ?? 1).toFixed(2)}`} />
            <MetricTile label="Avance Físico Actual" value={`${selectedBarProject.latest_actual_progress.toFixed(1)}%`} />
          </div>
        )}
      </Modal>

      {/* Tabla principal colocada al final a ancho completo con búsqueda y filtro */}
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14, flexWrap: "wrap", gap: 10 }}>
          <h3 className="card-title" style={{ margin: 0 }}>
            Portafolio de Proyectos ({filteredProjects.length})
          </h3>
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
            <input
              className="input"
              style={{ maxWidth: 220 }}
              placeholder="Buscar proyecto o sector..."
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
            />
            <select
              className="select"
              style={{ maxWidth: 180 }}
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="">Todos los estados</option>
              <option value="On Track">On Track (Verde)</option>
              <option value="At Risk">At Risk (Amarillo)</option>
              <option value="Critical">Critical (Rojo)</option>
            </select>
          </div>
        </div>
        <DataTable rows={filteredProjects} columns={projectColumns} keyExtractor={(r) => r.project_key} />
      </div>
    </div>
  );
};
export default DashboardPage;
