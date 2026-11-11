import React, { useEffect, useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiRequest } from "../api/client";
import { ColumnDef, DataTable } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { DomainAnalyticsOut } from "../types/api";
import { formatCompactUsd, formatUsd } from "../utils/format";

export const AssetsWorkforcePage: React.FC = () => {
  const [tab, setTab] = useState<"maintenance" | "workforce">("maintenance");
  const [data, setData] = useState<DomainAnalyticsOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [nameSearch, setNameSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [minHours, setMinHours] = useState(0);

  useEffect(() => {
    let active = true;
    setNameSearch("");
    setCategoryFilter("");
    setMinHours(0);
    apiRequest<DomainAnalyticsOut>(`/analytics/${tab}?limit=150`)
      .then((res) => active && setData(res))
      .catch((err) => active && setError(err.message));
    return () => {
      active = false;
    };
  }, [tab]);

  const categories = useMemo(() => {
    if (!data?.items) return [];
    const field = tab === "maintenance" ? "equipment_type" : "department";
    return Array.from(new Set(data.items.map((r) => String(r[field] || "")).filter(Boolean))).sort();
  }, [data, tab]);

  const filteredItems = useMemo(() => {
    if (!data?.items) return [];
    const q = nameSearch.trim().toLowerCase();
    return data.items.filter((row) => {
      if (tab === "maintenance") {
        const name = String(row.equipment_name || "").toLowerCase();
        const eqId = String(row.equipment_id || "").toLowerCase();
        if (q && !name.includes(q) && !eqId.includes(q)) return false;
        if (categoryFilter && String(row.equipment_type) !== categoryFilter) return false;
        if (minHours > 0 && Number(row.downtime_hours || 0) < minHours) return false;
      } else {
        const name = String(row.full_name || "").toLowerCase();
        const proj = String(row.project_name || "").toLowerCase();
        if (q && !name.includes(q) && !proj.includes(q)) return false;
        if (categoryFilter && String(row.department) !== categoryFilter) return false;
        if (minHours > 0 && Number(row.hours_worked || 0) < minHours) return false;
      }
      return true;
    });
  }, [data, tab, nameSearch, categoryFilter, minHours]);

  const maintCols: ColumnDef<Record<string, unknown>>[] = [
    { key: "date", header: "Fecha", render: (r) => String(r.full_date) },
    { key: "eq", header: "Equipo", render: (r) => <strong>{String(r.equipment_name)}</strong> },
    { key: "type", header: "Tipo Equipo", render: (r) => String(r.equipment_type) },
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

  const tableToolbar = (
    <div className="filter-bar">
      <input
        className="input"
        style={{ maxWidth: 240 }}
        placeholder={tab === "maintenance" ? "Buscar equipo por nombre o ID..." : "Buscar por nombre o proyecto..."}
        value={nameSearch}
        onChange={(e) => setNameSearch(e.target.value)}
      />
      <select className="select" style={{ maxWidth: 210 }} value={categoryFilter} onChange={(e) => setCategoryFilter(e.target.value)}>
        <option value="">{tab === "maintenance" ? "Todos los tipos de equipo" : "Todos los departamentos"}</option>
        {categories.map((c) => (
          <option key={c} value={c}>{c}</option>
        ))}
      </select>
      <select className="select" style={{ maxWidth: 180 }} value={minHours} onChange={(e) => setMinHours(Number(e.target.value))}>
        <option value={0}>{tab === "maintenance" ? "Todas las horas downtime" : "Todas las horas"}</option>
        {tab === "maintenance" ? (
          <>
            <option value={5}>&gt;= 5 hrs</option>
            <option value={15}>&gt;= 15 hrs</option>
            <option value={30}>&gt;= 30 hrs</option>
          </>
        ) : (
          <>
            <option value={40}>&gt;= 40 hrs</option>
            <option value={80}>&gt;= 80 hrs</option>
            <option value={120}>&gt;= 120 hrs</option>
          </>
        )}
      </select>
    </div>
  );

  const s = data?.summary || {};

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 18, flexWrap: "wrap", gap: 12 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 22 }}>Equipos (SCADA / Mantenimiento) y Fuerza Laboral</h1>
          <p style={{ margin: "4px 0 0", fontSize: 13, color: "var(--text-muted)" }}>
            Confiabilidad operativa de activos y productividad por departamento
          </p>
        </div>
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
          <KpiCard label="Equipos Monitoreados" value={String(s.equipment_count ?? 0)} tone="primary" />
          <KpiCard label="Órdenes de Mantenimiento" value={String(s.total_events ?? 0)} tone="primary" />
          <KpiCard label="Downtime Acumulado" value={`${s.total_downtime_hours ?? 0} hrs`} tone="warning" />
          <KpiCard label="Costo Total Mantenimiento" value={formatUsd(s.total_maintenance_cost)} tone="danger" />
        </div>
      ) : (
        <div className="kpi-grid">
          <KpiCard label="Colaboradores Activos" value={String(s.employee_count ?? 0)} tone="primary" />
          <KpiCard label="Horas Hombre Totales" value={`${Number(s.total_hours_worked ?? 0).toLocaleString()} h`} tone="success" />
          <KpiCard label="Productividad Promedio" value={`${s.avg_productivity_score ?? 0}`} tone="primary" />
        </div>
      )}

      {data && (
        <div className="charts-grid-2">
          {tab === "maintenance" ? (
            <>
              <div className="card">
                <h3 className="card-title">Costo y Downtime por Tipo de Mantenimiento (Doble Eje)</h3>
                <div style={{ width: "100%", height: 260 }}>
                  <ResponsiveContainer>
                    <BarChart data={data.breakdown}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                      <XAxis dataKey="maintenance_type" tick={{ fontSize: 12 }} />
                      <YAxis yAxisId="left" tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                      <YAxis yAxisId="right" orientation="right" unit="h" tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend />
                      <Bar yAxisId="left" dataKey="maintenance_cost" name="Costo ($USD)" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
                      <Bar yAxisId="right" dataKey="downtime_hours" name="Downtime (hrs)" fill="#ea580c" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
              <div className="card">
                <h3 className="card-title">Cantidad de Intervenciones por Tipo</h3>
                <div style={{ width: "100%", height: 260 }}>
                  <ResponsiveContainer>
                    <BarChart data={data.breakdown}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                      <XAxis dataKey="maintenance_type" tick={{ fontSize: 12 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend />
                      <Bar dataKey="event_count" name="Eventos" fill="#0f766e" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </>
          ) : (
            <>
              <div className="card">
                <h3 className="card-title">Horas Trabajadas por Departamento</h3>
                <div style={{ width: "100%", height: 260 }}>
                  <ResponsiveContainer>
                    <BarChart data={data.breakdown}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                      <XAxis dataKey="department" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend />
                      <Bar dataKey="hours_worked" name="Horas Trabajadas" fill="#16a34a" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
              <div className="card">
                <h3 className="card-title">Productividad Promedio por Departamento</h3>
                <div style={{ width: "100%", height: 260 }}>
                  <ResponsiveContainer>
                    <BarChart data={data.breakdown}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                      <XAxis dataKey="department" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend />
                      <Bar dataKey="avg_productivity" name="Índice Productividad" fill="#2563eb" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </>
          )}
        </div>
      )}

      <div className="card">
        <h3 className="card-title">
          {tab === "maintenance" ? "Registro de Equipos y Mantenimiento" : "Personal y Horas Asignadas"}
        </h3>
        <DataTable
          rows={filteredItems}
          columns={tab === "maintenance" ? maintCols : wfCols}
          keyExtractor={(r, idx) => String(r.maintenance_key || `${r.employee_id}-${r.project_id}-${idx}`)}
          maxRows={10}
          modalTitle={tab === "maintenance" ? "Todos los Equipos y Órdenes de Mantenimiento" : "Todo el Personal y Horas Asignadas"}
          toolbar={tableToolbar}
          emptyText="No hay registros que coincidan con los filtros"
        />
      </div>
    </div>
  );
};
export default AssetsWorkforcePage;
