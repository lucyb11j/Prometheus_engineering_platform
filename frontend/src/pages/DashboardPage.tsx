import React, { useEffect, useMemo, useState } from "react";
import { Download, Eye, FileSpreadsheet, TrendingUp, AlertTriangle, CheckCircle2, X } from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest, downloadReportFile } from "../api/client";
import { ProjectDetailView } from "../components/projects/ProjectDetailView";
import { ColumnDef, DataTable } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { ProgressBar } from "../components/ui/ProgressBar";
import { RoleGuard } from "../components/ui/RoleGuard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { ExecutiveSummaryOut, PortfolioTrendsOut, ProjectDashboardOut } from "../types/api";
import { formatCompactUsd, formatUsd } from "../utils/format";
import { ThemeColors, RISK_COLORS, getSpiColor } from "../theme";

export const DashboardPage: React.FC = () => {
  const [summary, setSummary] = useState<ExecutiveSummaryOut | null>(null);
  const [trends, setTrends] = useState<PortfolioTrendsOut | null>(null);
  const [projects, setProjects] = useState<ProjectDashboardOut[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string | null>(null);
  const [selectedBarProject, setSelectedBarProject] = useState<ProjectDashboardOut | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [searchText, setSearchText] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      apiRequest<ExecutiveSummaryOut>("/analytics/executive-summary"),
      apiRequest<PortfolioTrendsOut>("/analytics/portfolio-trends"),
      apiRequest<ProjectDashboardOut[]>(
        statusFilter ? `/analytics/projects?status=${encodeURIComponent(statusFilter)}` : "/analytics/projects"
      ),
    ])
      .then(([s, t, p]) => {
        if (!active) return;
        setSummary(s);
        setTrends(t);
        setProjects(p);
      })
      .catch((err) => active && setError(err.message));

    return () => {
      active = false;
    };
  }, [statusFilter]);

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

  if (selectedProjectId) {
    return <ProjectDetailView projectId={selectedProjectId} onBack={() => setSelectedProjectId(null)} />;
  }

  const handleExport = async (fmt: "pdf" | "excel") => {
    setExporting(fmt);
    try {
      const ext = fmt === "excel" ? "xlsx" : "pdf";
      await downloadReportFile(`/reports/executive/${fmt}`, `prometheus_executive_report.${ext}`);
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
    { key: "budget", header: "Presupuesto Base", render: (r) => formatUsd(r.budget) },
    { key: "actual", header: "Costo Real", render: (r) => formatUsd(r.total_actual_cost) },
    {
      key: "spi",
      header: "SPI (Plazo)",
      render: (r) => (
        <span style={{ fontWeight: 600, color: getSpiColor(r.avg_spi) }}>
          {r.avg_spi.toFixed(2)}
        </span>
      ),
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
        <button className="btn" onClick={() => setSelectedProjectId(r.project_id)}>
          <Eye size={13} /> Detalle
        </button>
      ),
    },
  ];

  const globalCpi = summary && summary.total_actual_cost > 0 ? summary.total_planned_cost / summary.total_actual_cost : 1;
  const costDeltaPct = summary && summary.total_planned_cost > 0
    ? ((summary.total_actual_cost - summary.total_planned_cost) / summary.total_planned_cost) * 100
    : 0;

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20, flexWrap: "wrap", gap: 12 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 22 }}>Resumen Ejecutivo del Portafolio</h1>
          <p style={{ margin: "4px 0 0", fontSize: 13, color: "var(--text-muted)" }}>
            Control Tower Corporativo — Pulsa sobre cualquier barra o proyecto para auditar su estado financiero detallado
          </p>
        </div>

        <RoleGuard permission="reports:export">
          <div style={{ display: "flex", gap: 8 }}>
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

      {summary && (
        <div className="kpi-grid">
          <KpiCard
            label="Salud del Portafolio"
            value={`${summary.active_projects} / ${summary.total_projects} Activos`}
            hint={`${healthCounts.onTrack} On Track · ${healthCounts.atRisk} At Risk · ${healthCounts.critical} Critical`}
            tone={healthCounts.critical > healthCounts.onTrack ? "danger" : "success"}
            backTitle="Desglose por Estado"
            backDetails={[
              { label: "En Meta (On Track)", value: `${healthCounts.onTrack} proyectos`, color: ThemeColors.status.success.main },
              { label: "Observados (At Risk)", value: `${healthCounts.atRisk} proyectos`, color: ThemeColors.status.warning.main },
              { label: "Críticos (Critical)", value: `${healthCounts.critical} proyectos`, color: ThemeColors.status.danger.main },
            ]}
            backFormula="SWITCH(TRUE(), [SPI]>=0.95, 'On Track', [SPI]>=0.85, 'At Risk', 'Critical')"
          />
          <KpiCard
            label="Presupuesto Consolidado"
            value={formatUsd(summary.total_budget)}
            hint={`Mantenimiento Flota: ${formatUsd(summary.total_maintenance_cost)}`}
            tone="primary"
            backTitle="Distribución de Fondos"
            backDetails={[
              { label: "Presupuesto Obras", value: formatUsd(summary.total_budget) },
              { label: "Costo Mtto. Flota", value: formatUsd(summary.total_maintenance_cost) },
              { label: "Ratio Mtto / Capex", value: `${((summary.total_maintenance_cost / summary.total_budget) * 100).toFixed(1)}%` },
            ]}
            backFormula="[Total Budget] = SUM(dim_project[budget])"
          />
          <KpiCard
            label="Costo Real Devengado"
            value={formatUsd(summary.total_actual_cost)}
            hint={`Línea Base: ${formatUsd(summary.total_planned_cost)} (${costDeltaPct >= 0 ? "+" : ""}${costDeltaPct.toFixed(1)}%)`}
            tone={costDeltaPct > 5 ? "danger" : costDeltaPct > 0 ? "warning" : "success"}
            backTitle="Variación Financiera"
            backDetails={[
              { label: "Costo Planificado (PV)", value: formatUsd(summary.total_planned_cost) },
              { label: "Costo Real (AC)", value: formatUsd(summary.total_actual_cost), color: ThemeColors.brand.primary },
              { label: "Desvío Neto (AC - PV)", value: formatUsd(summary.total_actual_cost - summary.total_planned_cost), color: costDeltaPct > 0 ? ThemeColors.status.danger.main : ThemeColors.status.success.main },
            ]}
            backFormula="[Cost Variance (CV)] = [Earned Value] - [Actual Cost]"
          />
          <KpiCard
            label="Índices EVM (SPI / CPI)"
            value={`${summary.avg_spi.toFixed(2)} / ${globalCpi.toFixed(2)}`}
            hint={
              summary.avg_spi >= 0.95
                ? "Cronograma en meta (SPI ≥ 0.95)"
                : summary.avg_spi >= 0.85
                ? "Alerta de plazo (0.85 ≤ SPI < 0.95)"
                : "Retraso crítico (SPI < 0.85)"
            }
            tone={summary.avg_spi >= 0.95 ? "success" : summary.avg_spi >= 0.85 ? "warning" : "danger"}
            backTitle="Eficiencia EVM"
            backDetails={[
              { label: "SPI (Schedule Perf.)", value: summary.avg_spi.toFixed(2), color: summary.avg_spi >= 0.95 ? ThemeColors.status.success.main : ThemeColors.status.danger.main },
              { label: "CPI (Cost Perf.)", value: globalCpi.toFixed(2), color: globalCpi >= 1 ? ThemeColors.status.success.main : ThemeColors.status.warning.main },
              { label: "Avance Promedio", value: `${(projects.reduce((a, b) => a + b.latest_actual_progress, 0) / (projects.length || 1)).toFixed(1)}%` },
            ]}
            backFormula="[SPI] = DIVIDE([EV], [PV]) | [CPI] = DIVIDE([EV], [AC])"
          />
          <KpiCard
            label="Severidad de Riesgo & HH"
            value={`Score ${summary.avg_risk_score.toFixed(1)}`}
            hint={`${Math.round(summary.total_hours_worked).toLocaleString()} hrs hombre invertidas`}
            tone={summary.avg_risk_score >= 4 ? "warning" : "primary"}
            backTitle="Exposición y Talento"
            backDetails={[
              { label: "Severidad Promedio", value: `${summary.avg_risk_score.toFixed(1)} / 10 pts` },
              { label: "Horas Hombre Totales", value: `${Math.round(summary.total_hours_worked).toLocaleString()} h` },
              { label: "Proyectos Monitoreados", value: `${summary.active_projects} activos` },
            ]}
            backFormula="[Risk Score] = [Probability] * [Severity]"
          />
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
                <Bar dataKey="budget" name="Presupuesto" fill={ThemeColors.charts.budget} radius={[5, 5, 0, 0]} />
                <Bar dataKey="total_actual_cost" name="Costo Real" fill={ThemeColors.charts.actualAlt} radius={[5, 5, 0, 0]} />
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
                      <stop offset="5%" stopColor={ThemeColors.charts.planned} stopOpacity={0.28} />
                      <stop offset="95%" stopColor={ThemeColors.charts.planned} stopOpacity={0} />
                    </linearGradient>
                    <linearGradient id="gradActual" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor={ThemeColors.charts.actual} stopOpacity={0.25} />
                      <stop offset="95%" stopColor={ThemeColors.charts.actual} stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                  <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                  <YAxis tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(val, name) => [formatUsd(Number(val ?? 0)), name]} />
                  <Legend />
                  <Area type="monotone" dataKey="planned_cost" name="Costo Planificado" stroke={ThemeColors.charts.planned} strokeWidth={2} fill="url(#gradPlan)" />
                  <Area type="monotone" dataKey="actual_cost" name="Costo Real" stroke={ThemeColors.charts.actual} strokeWidth={2} fill="url(#gradActual)" />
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
                  <Bar dataKey="budget" name="Presupuesto" fill={ThemeColors.charts.budget} radius={[0, 4, 4, 0]} />
                  <Bar dataKey="actual_cost" name="Gasto Real" fill={ThemeColors.brand.teal} radius={[0, 4, 4, 0]} />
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
                <PieChart>
                  <Pie
                    data={trends.risk_distribution}
                    dataKey="count"
                    nameKey="level"
                    innerRadius={56}
                    outerRadius={88}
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
      </div>

      {/* Modal flotante de detalle rápido al hacer clic en una barra */}
      {selectedBarProject && (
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
          onClick={() => setSelectedBarProject(null)}
        >
          <div
            className="card"
            style={{ width: "100%", maxWidth: 540, boxShadow: "0 20px 25px -5px rgba(0, 0, 0, 0.2)", animation: "fadeIn 0.15s ease" }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 12 }}>
              <div>
                <h3 style={{ margin: 0, fontSize: 17 }}>
                  {selectedBarProject.project_id} — {selectedBarProject.project_name}
                </h3>
                <span style={{ fontSize: 12, color: "var(--text-muted)" }}>Sector: {selectedBarProject.project_type || "General"}</span>
              </div>
              <button className="btn" style={{ padding: "4px 8px" }} onClick={() => setSelectedBarProject(null)}>
                <X size={15} />
              </button>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: 10, marginBottom: 14 }}>
              <div style={{ padding: 10, background: ThemeColors.surface.muted, borderRadius: 6, border: `1px solid ${ThemeColors.border.default}` }}>
                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>Presupuesto Base</div>
                <div style={{ fontSize: 16, fontWeight: 700 }}>{formatUsd(selectedBarProject.budget)}</div>
              </div>
              <div style={{ padding: 10, background: ThemeColors.surface.muted, borderRadius: 6, border: `1px solid ${ThemeColors.border.default}` }}>
                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>Costo Real Acumulado</div>
                <div style={{ fontSize: 16, fontWeight: 700, color: ThemeColors.brand.primary }}>{formatUsd(selectedBarProject.total_actual_cost)}</div>
              </div>
              <div style={{ padding: 10, background: ThemeColors.surface.muted, borderRadius: 6, border: `1px solid ${ThemeColors.border.default}` }}>
                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>Índice SPI (Cronograma)</div>
                <div style={{ fontSize: 16, fontWeight: 700 }}>{selectedBarProject.avg_spi.toFixed(2)}</div>
              </div>
              <div style={{ padding: 10, background: ThemeColors.surface.muted, borderRadius: 6, border: `1px solid ${ThemeColors.border.default}` }}>
                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>Avance Físico Actual</div>
                <div style={{ fontSize: 16, fontWeight: 700 }}>{selectedBarProject.latest_actual_progress.toFixed(1)}%</div>
              </div>
            </div>

            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <StatusBadge value={selectedBarProject.performance_status} />
              <button
                className="btn btn-primary"
                onClick={() => {
                  setSelectedProjectId(selectedBarProject.project_id);
                  setSelectedBarProject(null);
                }}
              >
                <Eye size={14} /> Abrir Ficha 360° Completa
              </button>
            </div>
          </div>
        </div>
      )}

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
