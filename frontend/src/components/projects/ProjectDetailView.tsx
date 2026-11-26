import React, { useEffect, useMemo, useState } from "react";
import { ArrowLeft, MapPin } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest } from "../../api/client";
import { ColumnDef, DataTable } from "../ui/DataTable";
import { KpiCard } from "../ui/KpiCard";
import { StatusBadge } from "../ui/StatusBadge";
import { ProjectDetailOut } from "../../types/api";
import { formatCompactUsd, formatUsd } from "../../utils/format";
import { ThemeColors } from "../../theme";

interface ProjectDetailViewProps {
  projectId: string;
  onBack: () => void;
}

export const ProjectDetailView: React.FC<ProjectDetailViewProps> = ({ projectId, onBack }) => {
  const [detail, setDetail] = useState<ProjectDetailOut | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [wfSearch, setWfSearch] = useState("");
  const [wfDept, setWfDept] = useState("");
  const [wfMinHours, setWfMinHours] = useState(0);

  useEffect(() => {
    let active = true;
    apiRequest<ProjectDetailOut>(`/analytics/projects/${encodeURIComponent(projectId)}`)
      .then((res) => active && setDetail(res))
      .catch((err) => active && setError(err.message));
    return () => {
      active = false;
    };
  }, [projectId]);

  const departments = useMemo(() => {
    if (!detail?.workforce) return [];
    return Array.from(new Set(detail.workforce.map((w) => w.department).filter(Boolean))).sort();
  }, [detail]);

  const filteredWorkforce = useMemo(() => {
    if (!detail?.workforce) return [];
    const q = wfSearch.trim().toLowerCase();
    return detail.workforce.filter((w) => {
      if (q && !w.full_name.toLowerCase().includes(q) && !w.role.toLowerCase().includes(q)) return false;
      if (wfDept && w.department !== wfDept) return false;
      if (wfMinHours > 0 && w.hours_worked < wfMinHours) return false;
      return true;
    });
  }, [detail, wfSearch, wfDept, wfMinHours]);

  if (error) {
    return (
      <div>
        <button className="btn" onClick={onBack} style={{ marginBottom: 16 }}>
          <ArrowLeft size={15} /> Volver al Portafolio
        </button>
        <div className="card" style={{ color: "var(--danger)" }}>{error}</div>
      </div>
    );
  }

  if (!detail) {
    return <div className="card">Cargando ficha 360° del proyecto {projectId}...</div>;
  }

  const p = detail.project;

  const riskCols: ColumnDef<ProjectDetailOut["risks"][number]>[] = [
    { key: "id", header: "ID", render: (r) => <strong>{r.risk_id}</strong> },
    { key: "name", header: "Riesgo", render: (r) => r.risk_name },
    { key: "cat", header: "Categoría", render: (r) => r.risk_category },
    { key: "imp", header: "Impacto ($)", render: (r) => formatUsd(r.impact_cost) },
    { key: "days", header: "Días", render: (r) => r.impact_days },
    { key: "lvl", header: "Nivel", render: (r) => <StatusBadge value={r.computed_risk_level} /> },
  ];

  const wfCols: ColumnDef<ProjectDetailOut["workforce"][number]>[] = [
    { key: "name", header: "Colaborador", render: (r) => <strong>{r.full_name}</strong> },
    { key: "dept", header: "Departamento", render: (r) => r.department },
    { key: "role", header: "Cargo", render: (r) => r.role },
    { key: "hrs", header: "Horas", render: (r) => `${r.hours_worked} h` },
    { key: "prod", header: "Productividad", render: (r) => r.avg_productivity.toFixed(2) },
  ];

  const wfToolbar = (
    <div className="filter-bar">
      <input
        className="input"
        style={{ maxWidth: 200 }}
        placeholder="Buscar por nombre o cargo..."
        value={wfSearch}
        onChange={(e) => setWfSearch(e.target.value)}
      />
      <select className="select" style={{ maxWidth: 160 }} value={wfDept} onChange={(e) => setWfDept(e.target.value)}>
        <option value="">Todos los depts.</option>
        {departments.map((d) => (
          <option key={d} value={d}>{d}</option>
        ))}
      </select>
      <select className="select" style={{ maxWidth: 150 }} value={wfMinHours} onChange={(e) => setWfMinHours(Number(e.target.value))}>
        <option value={0}>Todas las horas</option>
        <option value={20}>&gt;= 20 hrs</option>
        <option value={40}>&gt;= 40 hrs</option>
        <option value={80}>&gt;= 80 hrs</option>
      </select>
    </div>
  );

  return (
    <div>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 18, flexWrap: "wrap", gap: 12 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <button className="btn" onClick={onBack}>
            <ArrowLeft size={15} /> Portafolio
          </button>
          <div>
            <h1 style={{ margin: 0, fontSize: 22 }}>{p.project_name}</h1>
            <div style={{ fontSize: 13, color: "var(--text-muted)", display: "flex", alignItems: "center", gap: 8, marginTop: 2 }}>
              <span>{p.project_id} · {p.project_type || "Infraestructura"}</span>
              {p.location_city && (
                <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                  <MapPin size={13} /> {p.location_city}, {p.location_country}
                </span>
              )}
            </div>
          </div>
        </div>
        <StatusBadge value={p.performance_status} />
      </div>

      <div className="kpi-grid">
        <KpiCard label="Presupuesto Base" value={formatUsd(p.budget)} tone="primary" />
        <KpiCard
          label="Costo Real"
          value={formatUsd(p.total_actual_cost)}
          hint={`Variación: ${formatUsd(p.total_cost_variance)}`}
          tone={p.total_cost_variance > 0 ? "warning" : "success"}
        />
        <KpiCard
          label="CPI (Eficiencia Costo)"
          value={p.cpi.toFixed(2)}
          hint={p.cpi >= 1 ? "Bajo presupuesto" : "Sobre costo planificado"}
          tone={p.cpi >= 1 ? "success" : p.cpi >= 0.9 ? "warning" : "danger"}
        />
        <KpiCard
          label="SPI (Eficiencia Plazo)"
          value={p.avg_spi.toFixed(2)}
          hint={`Avance real: ${p.latest_actual_progress.toFixed(1)}%`}
          tone={p.avg_spi >= 0.95 ? "success" : p.avg_spi >= 0.85 ? "warning" : "danger"}
        />
        <KpiCard
          label="Riesgos / Equipo"
          value={`${p.risk_count} / ${p.employee_count}`}
          hint={`${Math.round(p.total_hours_worked)} hrs hombre`}
          tone="primary"
        />
      </div>

      <div className="charts-grid-2">
        <div className="card">
          <h3 className="card-title">Curva S de Avance Físico (Planificado vs Real %)</h3>
          <div style={{ width: "100%", height: 265 }}>
            <ResponsiveContainer>
              <LineChart data={detail.schedule_curve}>
                <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                <YAxis unit="%" tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="planned_progress" name="Avance Planificado (%)" stroke={ThemeColors.charts.planned} strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="actual_progress" name="Avance Real (%)" stroke={ThemeColors.charts.earnedValue} strokeWidth={2.5} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <h3 className="card-title">Ejecución Mensual de Costos (Plan vs Real)</h3>
          <div style={{ width: "100%", height: 265 }}>
            <ResponsiveContainer>
              <BarChart data={detail.monthly_costs}>
                <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                <YAxis tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                <Tooltip formatter={(val) => formatUsd(Number(val ?? 0))} />
                <Legend />
                <Bar dataKey="planned_cost" name="Planificado" fill={ThemeColors.charts.budget} radius={[4, 4, 0, 0]} />
                <Bar dataKey="actual_cost" name="Real" fill={ThemeColors.charts.actualAlt} radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {detail.vendor_breakdown.length > 0 && (
        <div className="card" style={{ marginBottom: 20 }}>
          <h3 className="card-title">Top Proveedores y Contratistas del Proyecto</h3>
          <div style={{ width: "100%", height: 230 }}>
            <ResponsiveContainer>
              <BarChart data={detail.vendor_breakdown.slice(0, 8)} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} horizontal={false} />
                <XAxis type="number" tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="vendor_name" width={150} tick={{ fontSize: 11 }} />
                <Tooltip formatter={(val) => formatUsd(Number(val ?? 0))} />
                <Bar dataKey="actual_cost" name="Facturación Real" fill={ThemeColors.brand.teal} radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      <div className="charts-grid-2">
        <div className="card">
          <h3 className="card-title">Riesgos Asociados al Proyecto</h3>
          <DataTable
            rows={detail.risks}
            columns={riskCols}
            keyExtractor={(r) => r.risk_id}
            maxRows={10}
            modalTitle={`Riesgos de ${p.project_name}`}
            emptyText="Sin riesgos registrados"
          />
        </div>
        <div className="card">
          <h3 className="card-title">Equipo y Horas Asignadas</h3>
          <DataTable
            rows={filteredWorkforce}
            columns={wfCols}
            keyExtractor={(r) => r.employee_id}
            maxRows={10}
            modalTitle={`Equipo y Horas Asignadas — ${p.project_name}`}
            toolbar={wfToolbar}
            emptyText="Sin personal que coincida con los filtros"
          />
        </div>
      </div>
    </div>
  );
};
