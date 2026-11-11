import React, { useEffect, useState } from "react";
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

export const DashboardPage: React.FC = () => {
  const [summary, setSummary] = useState<ExecutiveSummaryOut | null>(null);
  const [trends, setTrends] = useState<PortfolioTrendsOut | null>(null);
  const [projects, setProjects] = useState<ProjectDashboardOut[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>("");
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
    { key: "type", header: "Tipo", render: (r) => r.project_type || "-" },
    { key: "budget", header: "Presupuesto", render: (r) => formatUsd(r.budget) },
    { key: "actual", header: "Costo Real", render: (r) => formatUsd(r.total_actual_cost) },
    { key: "spi", header: "SPI", render: (r) => r.avg_spi.toFixed(2) },
    { key: "progress", header: "Avance", render: (r) => `${r.latest_actual_progress.toFixed(1)}%` },
    { key: "perf", header: "Estado", render: (r) => <StatusBadge value={r.performance_status} /> },
    {
      key: "detail",
      header: "Ficha 360°",
      render: (r) => (
        <button className="btn" onClick={() => setSelectedProjectId(r.project_id)}>
          <Eye size={13} /> Ver Detalle
        </button>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20, flexWrap: "wrap", gap: 12 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 22 }}>Resumen Ejecutivo del Portafolio</h1>
          <p style={{ margin: "4px 0 0", fontSize: 13, color: "var(--text-muted)" }}>
            Control Tower Visual — Haz clic en <strong>Ver Detalle</strong> para inspeccionar Curva S, costos y riesgos por proyecto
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
          <KpiCard label="Proyectos Activos" value={`${summary.active_projects} / ${summary.total_projects}`} />
          <KpiCard label="Presupuesto Total" value={formatUsd(summary.total_budget)} />
          <KpiCard
            label="Costo Real Devengado"
            value={formatUsd(summary.total_actual_cost)}
            hint={`Planificado: ${formatUsd(summary.total_planned_cost)}`}
          />
          <KpiCard
            label="SPI Promedio (Plazo)"
            value={summary.avg_spi.toFixed(2)}
            hint={summary.avg_spi >= 0.95 ? "En cronograma" : "Requiere atención"}
          />
          <KpiCard
            label="Horas Hombre"
            value={`${Math.round(summary.total_hours_worked).toLocaleString()} h`}
            hint={`Mtto: ${formatUsd(summary.total_maintenance_cost)}`}
          />
        </div>
      )}

      {/* Gráficos Ejecutivos */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(360px, 1fr))", gap: 20, marginBottom: 20 }}>
        <div className="card">
          <h3 className="card-title">Presupuesto vs Costo Real por Proyecto</h3>
          <div style={{ width: "100%", height: 260 }}>
            <ResponsiveContainer>
              <BarChart data={projects.slice(0, 8)}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="project_id" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip formatter={(val) => formatUsd(Number(val ?? 0))} />
                <Legend />
                <Bar dataKey="budget" name="Presupuesto" fill="#93c5fd" radius={[4, 4, 0, 0]} />
                <Bar dataKey="total_actual_cost" name="Costo Real" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {trends && (
          <>
            <div className="card">
              <h3 className="card-title">Tendencia Mensual de Costos (EVM)</h3>
              <div style={{ width: "100%", height: 260 }}>
                <ResponsiveContainer>
                  <AreaChart data={trends.monthly_costs}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(val) => formatUsd(Number(val ?? 0))} />
                    <Legend />
                    <Area type="monotone" dataKey="planned_cost" name="Planificado" stroke="#2563eb" fill="#dbeafe" />
                    <Area type="monotone" dataKey="actual_cost" name="Costo Real" stroke="#dc2626" fill="#fee2e2" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card">
              <h3 className="card-title">Distribución de Riesgos por Criticidad</h3>
              <div style={{ width: "100%", height: 260 }}>
                <ResponsiveContainer>
                  <PieChart>
                    <Pie
                      data={trends.risk_distribution}
                      dataKey="count"
                      nameKey="level"
                      innerRadius={52}
                      outerRadius={88}
                      paddingAngle={3}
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
          </>
        )}
      </div>

      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12, gap: 12 }}>
          <h3 className="card-title" style={{ margin: 0 }}>Portafolio de Proyectos</h3>
          <select
            className="select"
            style={{ maxWidth: 200 }}
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">Todos los estados</option>
            <option value="On Track">On Track</option>
            <option value="At Risk">At Risk</option>
            <option value="Critical">Critical</option>
          </select>
        </div>
        <DataTable rows={projects} columns={projectColumns} keyExtractor={(r) => r.project_key} />
      </div>
    </div>
  );
};
export default DashboardPage;
