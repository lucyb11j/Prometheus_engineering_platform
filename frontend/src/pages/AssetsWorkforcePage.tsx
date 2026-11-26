import React, { useEffect, useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Wrench, Users, Clock, AlertTriangle, ShieldCheck, X } from "lucide-react";
import { apiRequest } from "../api/client";
import { ColumnDef, DataTable } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { DomainAnalyticsOut } from "../types/api";
import { formatCompactUsd, formatUsd } from "../utils/format";
import { ThemeColors } from "../theme";

interface EquipmentDetailModalData {
  equipment_id: string;
  equipment_name: string;
  equipment_type: string;
  equipment_status: string;
  maintenance_type: string;
  downtime_hours: number;
  maintenance_cost: number;
  full_date: string;
}

interface WorkforceDetailModalData {
  employee_id: string;
  full_name: string;
  department: string;
  role: string;
  project_id: string;
  project_name: string;
  hours_worked: number;
  productivity_score: number;
}

export const AssetsWorkforcePage: React.FC = () => {
  const [tab, setTab] = useState<"maintenance" | "workforce">("maintenance");
  const [data, setData] = useState<DomainAnalyticsOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [nameSearch, setNameSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [minHours, setMinHours] = useState(0);

  // Estados de modal interactivo al hacer clic en barras o registros
  const [selectedEquipDetail, setSelectedEquipDetail] = useState<EquipmentDetailModalData | null>(null);
  const [selectedWfDetail, setSelectedWfDetail] = useState<WorkforceDetailModalData | null>(null);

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
    { key: "type", header: "Tipo / Marca", render: (r) => String(r.equipment_type) },
    { key: "mtype", header: "Tipo Mantenimiento", render: (r) => String(r.maintenance_type) },
    {
      key: "down",
      header: "Downtime (Horas)",
      render: (r) => {
        const hrs = Number(r.downtime_hours || 0);
        return (
          <span style={{ fontWeight: 600, color: hrs >= 24 ? ThemeColors.status.danger.main : hrs >= 8 ? ThemeColors.status.warning.main : ThemeColors.text.primary }}>
            {hrs} h
          </span>
        );
      },
    },
    { key: "cost", header: "Costo Directo", render: (r) => formatUsd(r.maintenance_cost as number) },
    { key: "st", header: "Estado", render: (r) => <StatusBadge value={String(r.equipment_status)} /> },
    {
      key: "act",
      header: "Ficha",
      render: (r) => (
        <button
          className="btn"
          style={{ padding: "3px 8px", fontSize: 11 }}
          onClick={() => setSelectedEquipDetail(r as unknown as EquipmentDetailModalData)}
        >
          Ver Ficha
        </button>
      ),
    },
  ];

  const wfCols: ColumnDef<Record<string, unknown>>[] = [
    { key: "emp", header: "Colaborador", render: (r) => <strong>{String(r.full_name)}</strong> },
    { key: "dept", header: "Departamento", render: (r) => String(r.department) },
    { key: "role", header: "Cargo", render: (r) => String(r.role) },
    { key: "proj", header: "Proyecto Asignado", render: (r) => String(r.project_name) },
    { key: "hrs", header: "Horas Trabajadas", render: (r) => `${r.hours_worked} h` },
    {
      key: "prod",
      header: "Productividad",
      render: (r) => {
        const p = Number(r.productivity_score || 0);
        return (
          <span style={{ fontWeight: 600, color: p >= 85 ? ThemeColors.status.success.main : p >= 70 ? ThemeColors.brand.primaryMuted : ThemeColors.status.warning.main }}>
            {p.toFixed(1)} pts
          </span>
        );
      },
    },
    {
      key: "act",
      header: "Ficha",
      render: (r) => (
        <button
          className="btn"
          style={{ padding: "3px 8px", fontSize: 11 }}
          onClick={() => setSelectedWfDetail(r as unknown as WorkforceDetailModalData)}
        >
          Ver Ficha
        </button>
      ),
    },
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
        <option value={0}>{tab === "maintenance" ? "Todas las horas downtime" : "Todas las horas trabajadas"}</option>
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
            Confiabilidad operativa de flota crítica, horas hombre invertidas y productividad de talento humano
          </p>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <button className={`btn ${tab === "maintenance" ? "btn-primary" : ""}`} onClick={() => setTab("maintenance")}>
            <Wrench size={14} style={{ marginRight: 6 }} /> Equipos y Mantenimiento
          </button>
          <button className={`btn ${tab === "workforce" ? "btn-primary" : ""}`} onClick={() => setTab("workforce")}>
            <Users size={14} style={{ marginRight: 6 }} /> Fuerza Laboral
          </button>
        </div>
      </div>

      {error && <div className="card" style={{ color: "var(--danger)", marginBottom: 14 }}>{error}</div>}

      {tab === "maintenance" ? (
        <div className="kpi-grid">
          <KpiCard
            label="Equipos en Flota"
            value={String(s.equipment_count ?? 0)}
            tone="primary"
            backTitle="Inventario de Activos"
            backDetails={[
              { label: "Total Activos", value: `${s.equipment_count ?? 0} unidades` },
              { label: "Monitoreo SCADA", value: "Activo 24/7" },
            ]}
            backFormula="[Total Equipos] = DISTINCTCOUNT(v_maintenance_dashboard[equipment_id])"
          />
          <KpiCard
            label="Órdenes de Trabajo"
            value={String(s.total_events ?? 0)}
            tone="primary"
            backTitle="Historial Órdenes (CMMS)"
            backDetails={[
              { label: "Intervenciones", value: `${s.total_events ?? 0} órdenes` },
              { label: "Promedio / Equipo", value: `${((s.total_events || 0) / (s.equipment_count || 1)).toFixed(1)} órdenes` },
            ]}
          />
          <KpiCard
            label="Downtime Acumulado"
            value={`${s.total_downtime_hours ?? 0} hrs`}
            hint="Tiempo no disponible por intervenciones"
            tone="warning"
            backTitle="Disponibilidad Flota"
            backDetails={[
              { label: "Horas Parada Total", value: `${s.total_downtime_hours ?? 0} hrs`, color: ThemeColors.status.warning.main },
              { label: "Disponibilidad Est.", value: `${(100 - ((s.total_downtime_hours || 0) / (30 * 24 * (s.equipment_count || 1))) * 100).toFixed(1)}%`, color: ThemeColors.status.success.main },
            ]}
            backFormula="[Disponibilidad %] = 1 - DIVIDE([Downtime Hours], [Total Operating Hours])"
          />
          <KpiCard
            label="Costo Directo Mantenimiento"
            value={formatUsd(s.total_maintenance_cost)}
            tone="danger"
            backTitle="Inversión O&M"
            backDetails={[
              { label: "Costo O&M Total", value: formatUsd(s.total_maintenance_cost), color: ThemeColors.status.danger.main },
              { label: "Costo Medio / Evento", value: formatUsd((s.total_maintenance_cost || 0) / (s.total_events || 1)) },
            ]}
            backFormula="[Total Maint Cost] = SUM(v_maintenance_dashboard[maintenance_cost])"
          />
        </div>
      ) : (
        <div className="kpi-grid">
          <KpiCard
            label="Colaboradores Activos"
            value={String(s.employee_count ?? 0)}
            tone="primary"
            backTitle="Fuerza Laboral"
            backDetails={[
              { label: "Colaboradores", value: `${s.employee_count ?? 0} activos` },
              { label: "Departamentos", value: `${categories.length} áreas` },
            ]}
            backFormula="[Headcount] = DISTINCTCOUNT(v_workforce_dashboard[employee_id])"
          />
          <KpiCard
            label="Horas Hombre Totales"
            value={`${Number(s.total_hours_worked ?? 0).toLocaleString()} h`}
            hint="Jornadas registradas en proyectos"
            tone="success"
            backTitle="Carga Horaria"
            backDetails={[
              { label: "Horas Acumuladas", value: `${Number(s.total_hours_worked ?? 0).toLocaleString()} h` },
              { label: "Promedio / Persona", value: `${((s.total_hours_worked || 0) / (s.employee_count || 1)).toFixed(1)} h` },
            ]}
            backFormula="[Total Hours Worked] = SUM(v_workforce_dashboard[hours_worked])"
          />
          <KpiCard
            label="Productividad Ponderada"
            value={`${s.avg_productivity_score ?? 0} pts`}
            hint="Escala base 100 puntos de eficiencia"
            tone="primary"
            backTitle="Evaluación Desempeño"
            backDetails={[
              { label: "Score Medio", value: `${s.avg_productivity_score ?? 0} / 100` },
              { label: "Nivel General", value: (s.avg_productivity_score ?? 0) >= 80 ? "Óptimo (≥ 80 pts)" : "Regular", color: ThemeColors.status.success.main },
            ]}
            backFormula="[Productividad Ponderada] = DIVIDE(SUMX(HH * Score), SUM(HH))"
          />
        </div>
      )}

      {/* Banner de lectura de datos e instrucciones interactivas */}
      <div
        className="card"
        style={{
          marginBottom: 16,
          padding: "10px 16px",
          background: ThemeColors.surface.muted,
          borderLeft: `4px solid ${ThemeColors.brand.sky}`,
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: 10,
          fontSize: 12,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Clock size={16} color={ThemeColors.brand.sky} />
          <span>
            {tab === "maintenance"
              ? "Vista configurada a 10 filas máximas para evitar scrolling vertical. Utiliza el botón 'Ver Todo' para la ventana modal expandida o pulsa 'Ver Ficha' para detalle técnico."
              : "Control de asignación horaria laboral. Filtra por departamento y pulsa 'Ver Todo' para consultar la nómina completa en ventana externa."}
          </span>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          {tab === "maintenance" ? (
            <span style={{ display: "inline-flex", alignItems: "center", gap: 4, color: ThemeColors.status.warning.main }}>
              <AlertTriangle size={13} /> Downtime crítico ≥ 24 hrs
            </span>
          ) : (
            <span style={{ display: "inline-flex", alignItems: "center", gap: 4, color: ThemeColors.status.success.main }}>
              <ShieldCheck size={13} /> Productividad óptima ≥ 80 pts
            </span>
          )}
        </div>
      </div>

      {data && (
        <div className="charts-grid-2">
          {tab === "maintenance" ? (
            <>
              <div className="card">
                <h3 className="card-title">Costo y Downtime por Tipo de Mantenimiento (Doble Eje)</h3>
                <div style={{ width: "100%", height: 260 }}>
                  <ResponsiveContainer>
                    <BarChart data={data.breakdown}>
                      <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                      <XAxis dataKey="maintenance_type" tick={{ fontSize: 12 }} />
                      <YAxis yAxisId="left" tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                      <YAxis yAxisId="right" orientation="right" unit="h" tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(val, name) => [typeof val === "number" && (name?.toString() || "").includes("$") ? formatUsd(val) : `${val} h`, name || ""]} />
                      <Legend />
                      <Bar yAxisId="left" dataKey="maintenance_cost" name="Costo ($USD)" fill={ThemeColors.charts.actualAlt} radius={[4, 4, 0, 0]} />
                      <Bar yAxisId="right" dataKey="downtime_hours" name="Downtime (hrs)" fill={ThemeColors.status.warning.main} radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
              <div className="card">
                <h3 className="card-title">Cantidad de Intervenciones por Tipo de Mantenimiento</h3>
                <div style={{ width: "100%", height: 260 }}>
                  <ResponsiveContainer>
                    <BarChart data={data.breakdown}>
                      <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                      <XAxis dataKey="maintenance_type" tick={{ fontSize: 12 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(val) => [`${val} eventos`, "Intervenciones"]} />
                      <Legend />
                      <Bar dataKey="event_count" name="Eventos Registrados" fill={ThemeColors.brand.teal} radius={[4, 4, 0, 0]}>
                        {data.breakdown.map((_, idx) => (
                          <Cell key={idx} fill={idx === 0 ? ThemeColors.status.danger.main : idx === 1 ? ThemeColors.status.warning.main : ThemeColors.brand.teal} />
                        ))}
                      </Bar>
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
                      <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                      <XAxis dataKey="department" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(val) => [`${Number(val).toLocaleString()} hrs`, "Horas Trabajadas"]} />
                      <Legend />
                      <Bar dataKey="hours_worked" name="Horas Trabajadas" fill={ThemeColors.status.success.main} radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
              <div className="card">
                <h3 className="card-title">Índice de Productividad Promedio por Departamento</h3>
                <div style={{ width: "100%", height: 260 }}>
                  <ResponsiveContainer>
                    <BarChart data={data.breakdown}>
                      <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                      <XAxis dataKey="department" tick={{ fontSize: 11 }} />
                      <YAxis domain={[75, 90]} tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(val) => [`${val} pts`, "Productividad Promedio"]} />
                      <Legend />
                      <Bar dataKey="avg_productivity" name="Productividad (Base 100)" fill={ThemeColors.charts.planned} radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {/* Modal flotante al hacer clic en Ficha de Equipo */}
      {selectedEquipDetail && (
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
          onClick={() => setSelectedEquipDetail(null)}
        >
          <div
            className="card"
            style={{ width: "100%", maxWidth: 520, boxShadow: "0 20px 25px -5px rgba(0, 0, 0, 0.2)" }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 12 }}>
              <div>
                <h3 style={{ margin: 0, fontSize: 17 }}>
                  {selectedEquipDetail.equipment_id} — {selectedEquipDetail.equipment_name}
                </h3>
                <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
                  Tipo: {selectedEquipDetail.equipment_type} · Fecha: {selectedEquipDetail.full_date}
                </span>
              </div>
              <button className="btn" style={{ padding: "4px 8px" }} onClick={() => setSelectedEquipDetail(null)}>
                <X size={15} />
              </button>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: 10, marginBottom: 14 }}>
              <div style={{ padding: 10, background: ThemeColors.surface.muted, borderRadius: 6, border: `1px solid ${ThemeColors.border.default}` }}>
                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>Tipo de Mantenimiento</div>
                <div style={{ fontSize: 15, fontWeight: 700 }}>{selectedEquipDetail.maintenance_type}</div>
              </div>
              <div style={{ padding: 10, background: ThemeColors.surface.muted, borderRadius: 6, border: `1px solid ${ThemeColors.border.default}` }}>
                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>Estado Operativo</div>
                <div style={{ marginTop: 4 }}>
                  <StatusBadge value={selectedEquipDetail.equipment_status} />
                </div>
              </div>
              <div style={{ padding: 10, background: ThemeColors.surface.muted, borderRadius: 6, border: `1px solid ${ThemeColors.border.default}` }}>
                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>Downtime (Parada)</div>
                <div style={{ fontSize: 16, fontWeight: 700, color: ThemeColors.status.warning.main }}>{selectedEquipDetail.downtime_hours} hrs</div>
              </div>
              <div style={{ padding: 10, background: ThemeColors.surface.muted, borderRadius: 6, border: `1px solid ${ThemeColors.border.default}` }}>
                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>Costo de Intervención</div>
                <div style={{ fontSize: 16, fontWeight: 700, color: ThemeColors.brand.primary }}>{formatUsd(selectedEquipDetail.maintenance_cost)}</div>
              </div>
            </div>

            <div style={{ textAlign: "right" }}>
              <button className="btn btn-primary" onClick={() => setSelectedEquipDetail(null)}>
                Cerrar Ficha
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Modal flotante al hacer clic en Ficha de Colaborador */}
      {selectedWfDetail && (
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
          onClick={() => setSelectedWfDetail(null)}
        >
          <div
            className="card"
            style={{ width: "100%", maxWidth: 500, boxShadow: "0 20px 25px -5px rgba(0, 0, 0, 0.2)" }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 12 }}>
              <div>
                <h3 style={{ margin: 0, fontSize: 17 }}>{selectedWfDetail.full_name}</h3>
                <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
                  ID: {selectedWfDetail.employee_id} · Cargo: {selectedWfDetail.role}
                </span>
              </div>
              <button className="btn" style={{ padding: "4px 8px" }} onClick={() => setSelectedWfDetail(null)}>
                <X size={15} />
              </button>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: 10, marginBottom: 14 }}>
              <div style={{ padding: 10, background: ThemeColors.surface.muted, borderRadius: 6, border: `1px solid ${ThemeColors.border.default}` }}>
                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>Departamento</div>
                <div style={{ fontSize: 15, fontWeight: 700 }}>{selectedWfDetail.department}</div>
              </div>
              <div style={{ padding: 10, background: ThemeColors.surface.muted, borderRadius: 6, border: `1px solid ${ThemeColors.border.default}` }}>
                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>Proyecto Asignado</div>
                <div style={{ fontSize: 14, fontWeight: 600 }}>{selectedWfDetail.project_name}</div>
              </div>
              <div style={{ padding: 10, background: ThemeColors.surface.muted, borderRadius: 6, border: `1px solid ${ThemeColors.border.default}` }}>
                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>Horas Trabajadas</div>
                <div style={{ fontSize: 16, fontWeight: 700, color: ThemeColors.status.success.main }}>{selectedWfDetail.hours_worked} hrs</div>
              </div>
              <div style={{ padding: 10, background: ThemeColors.surface.muted, borderRadius: 6, border: `1px solid ${ThemeColors.border.default}` }}>
                <div style={{ fontSize: 11, color: "var(--text-muted)" }}>Score Productividad</div>
                <div style={{ fontSize: 16, fontWeight: 700, color: ThemeColors.brand.primaryMuted }}>{selectedWfDetail.productivity_score} pts</div>
              </div>
            </div>

            <div style={{ textAlign: "right" }}>
              <button className="btn btn-primary" onClick={() => setSelectedWfDetail(null)}>
                Cerrar Ficha
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Tabla con máximo de 10 filas visibles y modal para ver el total */}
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
