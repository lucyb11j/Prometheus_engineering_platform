import React, { useEffect, useMemo, useState } from "react";
import { Download, Eye, FileSpreadsheet } from "lucide-react";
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
import { RoleGuard } from "../components/ui/RoleGuard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { ExecutiveSummaryOut, PortfolioTrendsOut, ProjectDashboardOut } from "../types/api";
import { formatUsd } from "../utils/format";

const RISK_COLORS: Record<string, string> = {
  Critical: "#dc2626",
  High: "#ea580c",
  Medium: "#eab308",
  Low: "#16a34a",
};

const formatCompactUsd = (v: number) =>
  v >= 1_000_000 ? `$${(v / 1_000_000).toFixed(1)}M` : v >= 1_000 ? `$${(v / 1_000).toFixed(0)}k` : `$${v}`;

export const DashboardPage: React.FC = () => {
  const [summary, setSummary] = useState<ExecutiveSummaryOut | null>(null);
  const [trends, setTrends] = useState<PortfolioTrendsOut | null>(null);
  const [projects, setProjects] = useState<ProjectDashboardOut[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string | null>(null);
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
    { key: "budget", header: "Presupuesto", render: (r) => formatUsd(r.budget) },
    { key: "actual", header: "Costo Real", render: (r) => formatUsd(r.total_actual_cost) },
    { key: "spi", header: "SPI", render: (r) => <strong>{r.avg_spi.toFixed(2)}</strong> },
    {
      key: "progress",
      header: "Avance Físico",
      render: (r) => (
        <div>
          <span className="progress-track">
            <span className="progress-fill" style={{ width: `${Math.min(100, Math.max(0, r.latest_actual_progress))}%`, display: "block" }} />
          </span>
          <span>{r.latest_actual_progress.toFixed(1)}%</span>
        </div>
      ),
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
            Control Tower Corporativo — Haz clic en <strong>Detalle</strong> en cualquier proyecto para abrir su Curva S y Ficha 360°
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
          />
          <KpiCard
            label="Presupuesto Consolidado"
            value={formatUsd(summary.total_budget)}
            hint={`Mtto: ${formatUsd(summary.total_maintenance_cost)}`}
            tone="primary"
          />
          <KpiCard
            label="Costo Real Devengado"
            value={formatUsd(summary.total_actual_cost)}
            hint={`Plan: ${formatUsd(summary.total_planned_cost)} (${costDeltaPct >= 0 ? "+" : ""}${costDeltaPct.toFixed(1)}%)`}
            tone={costDeltaPct > 5 ? "danger" : costDeltaPct > 0 ? "warning" : "success"}
          />
          <KpiCard
            label="Índices EVM (SPI / CPI)"
            value={`${summary.avg_spi.toFixed(2)} / ${globalCpi.toFixed(2)}`}
            hint={summary.avg_spi >= 0.95 ? "Plazo en meta" : "Desvío de cronograma"}
            tone={summary.avg_spi >= 0.95 ? "success" : summary.avg_spi >= 0.85 ? "warning" : "danger"}
          />
          <KpiCard
            label="Riesgo & Talento"
            value={`Score ${summary.avg_risk_score.toFixed(1)}`}
            hint={`${Math.round(summary.total_hours_worked).toLocaleString()} hrs hombre`}
            tone={summary.avg_risk_score >= 4 ? "warning" : "primary"}
          />
        </div>
      )}

      {/* Gráficos Ejecutivos en Grid 2x2 equilibrado */}
      <div className="charts-grid-2">
        <div className="card">
          <h3 className="card-title">Presupuesto vs Costo Real por Proyecto (Top 8)</h3>
          <div style={{ width: "100%", height: 265 }}>
            <ResponsiveContainer>
              <BarChart data={projects.slice(0, 8)}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="project_id" tick={{ fontSize: 11 }} />
                <YAxis tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                <Tooltip formatter={(val) => formatUsd(Number(val ?? 0))} />
                <Legend />
                <Bar dataKey="budget" name="Presupuesto" fill="#93c5fd" radius={[5, 5, 0, 0]} />
                <Bar dataKey="total_actual_cost" name="Costo Real" fill="#1d4ed8" radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {trends && (
          <div className="card">
            <h3 className="card-title">Tendencia Mensual de Costos (EVM)</h3>
            <div style={{ width: "100%", height: 265 }}>
              <ResponsiveContainer>
                <AreaChart data={trends.monthly_costs}>
                  <defs>
                    <linearGradient id="gradPlan" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#2563eb" stopOpacity={0.28} />
                      <stop offset="95%" stopColor="#2563eb" stopOpacity={0} />
                    </linearGradient>
                    <linearGradient id="gradActual" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#dc2626" stopOpacity={0.25} />
                      <stop offset="95%" stopColor="#dc2626" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                  <YAxis tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(val) => formatUsd(Number(val ?? 0))} />
                  <Legend />
                  <Area type="monotone" dataKey="planned_cost" name="Planificado" stroke="#2563eb" strokeWidth={2} fill="url(#gradPlan)" />
                  <Area type="monotone" dataKey="actual_cost" name="Costo Real" stroke="#dc2626" strokeWidth={2} fill="url(#gradActual)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}

        {trends && (
          <div className="card">
            <h3 className="card-title">Inversión y Gasto Real por Sector</h3>
            <div style={{ width: "100%", height: 255 }}>
              <ResponsiveContainer>
                <BarChart data={trends.cost_by_type} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
                  <XAxis type="number" tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey="project_type" width={105} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(val) => formatUsd(Number(val ?? 0))} />
                  <Legend />
                  <Bar dataKey="budget" name="Presupuesto" fill="#bfdbfe" radius={[0, 4, 4, 0]} />
                  <Bar dataKey="actual_cost" name="Gasto Real" fill="#0f766e" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}

        {trends && (
          <div className="card">
            <h3 className="card-title">Distribución de Riesgos por Criticidad</h3>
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
                    label
                  >
                    {trends.risk_distribution.map((entry) => (
                      <Cell key={entry.level} fill={RISK_COLORS[entry.level] || "#64748b"} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}
      </div>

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
              <option value="On Track">On Track</option>
              <option value="At Risk">At Risk</option>
              <option value="Critical">Critical</option>
            </select>
          </div>
        </div>
        <DataTable rows={filteredProjects} columns={projectColumns} keyExtractor={(r) => r.project_key} />
      </div>
    </div>
  );
};
export default DashboardPage;
