import React, { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiRequest } from "../api/client";
import { ColumnDef, DataTable } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { DomainAnalyticsOut } from "../types/api";
import { formatUsd } from "../utils/format";

export const AssetsWorkforcePage: React.FC = () => {
  const [tab, setTab] = useState<"maintenance" | "workforce">("maintenance");
  const [data, setData] = useState<DomainAnalyticsOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    apiRequest<DomainAnalyticsOut>(`/analytics/${tab}?limit=40`)
      .then((res) => active && setData(res))
      .catch((err) => active && setError(err.message));
    return () => {
      active = false;
    };
  }, [tab]);

  const maintCols: ColumnDef<Record<string, unknown>>[] = [
    { key: "date", header: "Fecha", render: (r) => String(r.full_date) },
    { key: "eq", header: "Equipo", render: (r) => <strong>{String(r.equipment_name)}</strong> },
    { key: "type", header: "Categoría", render: (r) => String(r.equipment_type) },
    { key: "mtype", header: "Mantenimiento", render: (r) => String(r.maintenance_type) },
    { key: "down", header: "Downtime", render: (r) => `${r.downtime_hours} h` },
    { key: "cost", header: "Costo", render: (r) => formatUsd(r.maintenance_cost as number) },
    { key: "st", header: "Estado", render: (r) => <StatusBadge value={String(r.equipment_status)} /> },
  ];

  const wfCols: ColumnDef<Record<string, unknown>>[] = [
    { key: "emp", header: "Colaborador", render: (r) => <strong>{String(r.full_name)}</strong> },
    { key: "dept", header: "Departamento", render: (r) => String(r.department) },
    { key: "role", header: "Cargo", render: (r) => String(r.role) },
    { key: "proj", header: "Proyecto", render: (r) => String(r.project_name) },
    { key: "hrs", header: "Horas", render: (r) => `${r.hours_worked} h` },
    { key: "prod", header: "Productividad", render: (r) => String(r.productivity_score) },
  ];

  const s = data?.summary || {};

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 18, flexWrap: "wrap", gap: 12 }}>
        <h1 style={{ margin: 0, fontSize: 22 }}>Equipos (SCADA / Mtto) y Fuerza Laboral</h1>
        <div style={{ display: "flex", gap: 8 }}>
          <button className={`btn ${tab === "maintenance" ? "btn-primary" : ""}`} onClick={() => setTab("maintenance")}>
            Equipos y Mantenimiento
          </button>
          <button className={`btn ${tab === "workforce" ? "btn-primary" : ""}`} onClick={() => setTab("workforce")}>
            Fuerza Laboral
          </button>
        </div>
      </div>

      {error && <div className="card" style={{ color: "var(--danger)", marginBottom: 14 }}>{error}</div>}

      {tab === "maintenance" ? (
        <div className="kpi-grid">
          <KpiCard label="Equipos Monitoreados" value={String(s.equipment_count ?? 0)} />
          <KpiCard label="Eventos de Mantenimiento" value={String(s.total_events ?? 0)} />
          <KpiCard label="Downtime Acumulado" value={`${s.total_downtime_hours ?? 0} hrs`} />
          <KpiCard label="Costo Total Mantenimiento" value={formatUsd(s.total_maintenance_cost)} />
        </div>
      ) : (
        <div className="kpi-grid">
          <KpiCard label="Colaboradores Activos" value={String(s.employee_count ?? 0)} />
          <KpiCard label="Horas Hombre Totales" value={`${Number(s.total_hours_worked ?? 0).toLocaleString()} h`} />
          <KpiCard label="Productividad Promedio" value={String(s.avg_productivity_score ?? 0)} />
        </div>
      )}

      {data && (
        <div className="card" style={{ marginBottom: 20 }}>
          <h3 className="card-title">
            {tab === "maintenance"
              ? "Costo y Downtime por Tipo de Mantenimiento"
              : "Horas Trabajadas por Departamento"}
          </h3>
          <div style={{ width: "100%", height: 260 }}>
            <ResponsiveContainer>
              {tab === "maintenance" ? (
                <BarChart data={data.breakdown}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="maintenance_type" tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="maintenance_cost" name="Costo ($USD)" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="downtime_hours" name="Downtime (hrs)" fill="#ea580c" radius={[4, 4, 0, 0]} />
                </BarChart>
              ) : (
                <BarChart data={data.breakdown}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="department" tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="hours_worked" name="Horas Trabajadas" fill="#16a34a" radius={[4, 4, 0, 0]} />
                </BarChart>
              )}
            </ResponsiveContainer>
          </div>
        </div>
      )}

      <div className="card">
        <DataTable
          rows={data?.items || []}
          columns={tab === "maintenance" ? maintCols : wfCols}
          keyExtractor={(r, idx) => String(r.maintenance_key || r.employee_id || idx)}
        />
      </div>
    </div>
  );
};
export default AssetsWorkforcePage;

