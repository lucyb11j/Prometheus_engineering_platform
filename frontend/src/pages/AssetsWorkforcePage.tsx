import React, { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  Treemap,
  XAxis,
  YAxis,
} from "recharts";
import { Wrench, Users, Clock, AlertTriangle, ShieldCheck } from "lucide-react";
import { apiRequest } from "../api/client";
import { ColumnDef, DataTable } from "../components/ui/DataTable";
import { GaugeChart } from "../components/ui/GaugeChart";
import { KpiCard } from "../components/ui/KpiCard";
import { MetricTile } from "../components/ui/MetricTile";
import { Modal } from "../components/ui/Modal";
import { StatusBadge } from "../components/ui/StatusBadge";
import { DomainAnalyticsOut } from "../types/api";
import { formatCompactUsd, formatUsd } from "../utils/format";
import { DesignTokens, ThemeColors, getMaintenanceTypeColor } from "../theme";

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
            label="Disponibilidad & MTBF / MTTR"
            value={`${(s.availability_pct ?? 95).toFixed(1)}%`}
            hint={`MTTR: ${s.mttr_hours ?? 0}h · MTBF: ${s.mtbf_hours ?? 0}h (${s.observation_days ?? 30}d)`}
            tone={(s.availability_pct ?? 95) >= 92 ? "success" : (s.availability_pct ?? 95) >= 85 ? "warning" : "danger"}
            backTitle="Confiabilidad ISO 14224"
            backDetails={[
              { label: "Horas Parada Total", value: `${s.total_downtime_hours ?? 0} hrs`, color: ThemeColors.status.warning.main },
              { label: "MTTR / MTBF", value: `${s.mttr_hours ?? 0}h / ${s.mtbf_hours ?? 0}h`, color: ThemeColors.brand.primary },
              { label: "Ratio Preventivo (PM)", value: `${s.preventive_ratio_pct ?? 0}%`, color: ThemeColors.status.success.main },
            ]}
            backFormula="Availability = (ObsHrs - Downtime) / ObsHrs | MTTR = Downtime / Events"
          />
          <KpiCard
            label="Costo Directo Mantenimiento"
            value={formatUsd(s.total_maintenance_cost)}
            hint={`Tasa Falla: ${s.failure_rate_per_asset ?? 0} corr./activo`}
            tone="danger"
            backTitle="Inversión O&M"
            backDetails={[
              { label: "Costo O&M Total", value: formatUsd(s.total_maintenance_cost), color: ThemeColors.status.danger.main },
              { label: "Costo Medio / Evento", value: formatUsd((s.total_maintenance_cost || 0) / (s.total_events || 1)) },
              { label: "Preventivos / Correctivos", value: `${s.preventive_events ?? 0} / ${s.corrective_events ?? 0}` },
            ]}
            backFormula="[Total Maint Cost] = SUM(v_maintenance_dashboard[maintenance_cost])"
          />
          <KpiCard
            label="OEE Flota & Backlog OT"
            value={`${(s.oee_pct ?? 85).toFixed(1)}%`}
            hint={`Backlog abierto: ${s.work_order_backlog ?? 0} OT · PM/CM: ${s.preventive_ratio_pct ?? 0}%`}
            tone={(s.oee_pct ?? 85) >= 82 ? "success" : (s.oee_pct ?? 85) >= 70 ? "warning" : "danger"}
            backTitle="Eficiencia Global de Equipos (OEE)"
            backDetails={[
              { label: "Disponibilidad", value: `${(s.availability_pct ?? 0).toFixed(1)}%` },
              { label: "Rendimiento", value: `${(s.performance_pct ?? 0).toFixed(1)}%` },
              { label: "Calidad Operativa", value: `${(s.quality_pct ?? 0).toFixed(1)}%` },
            ]}
            backFormula="OEE = Availability × Performance × Quality"
          />
          <KpiCard
            label="Horómetro & Combustible (FR-040)"
            value={`${Math.round(s.estimated_horometer_hours ?? 0).toLocaleString()} h`}
            hint={`Consumo est.: ${Math.round(s.estimated_fuel_liters ?? 0).toLocaleString()} L diésel`}
            tone="primary"
            backTitle="Utilización Horométrica y Energía"
            backDetails={[
              { label: "Horas Motor Acum.", value: `${Math.round(s.estimated_horometer_hours ?? 0).toLocaleString()} hrs` },
              { label: "Combustible Estimado", value: `${Math.round(s.estimated_fuel_liters ?? 0).toLocaleString()} L` },
              { label: "Tasa Media", value: "24.5 L / hora-motor" },
            ]}
            backFormula="Horometer = (ObsDays * 10h * Fleet) - Downtime | Fuel = Horometer * 24.5 L/h"
          />
        </div>
      ) : (
        <div className="kpi-grid">
          <KpiCard
            label="Colaboradores & Utilización"
            value={String(s.employee_count ?? 0)}
            hint={`Utilización media: ${(s.utilization_rate_pct ?? 0).toFixed(1)}%`}
            tone="primary"
            backTitle="Fuerza Laboral"
            backDetails={[
              { label: "Colaboradores", value: `${s.employee_count ?? 0} activos` },
              { label: "Departamentos", value: `${categories.length} áreas` },
              { label: "Utilización (Base 160h/mes)", value: `${(s.utilization_rate_pct ?? 0).toFixed(1)}%`, color: ThemeColors.brand.primary },
            ]}
            backFormula="Utilization = AVG(MonthlyHours / 160 * 100)"
          />
          <KpiCard
            label="Horas Hombre & Extras"
            value={`${Number(s.total_hours_worked ?? 0).toLocaleString()} h`}
            hint={`Overtime: ${Number(s.overtime_hours ?? 0).toLocaleString()} h (${(s.overtime_pct ?? 0).toFixed(1)}%)`}
            tone={(s.overtime_pct ?? 0) > 10 ? "warning" : "success"}
            backTitle="Carga Horaria y Costo Laboral"
            backDetails={[
              { label: "Horas Acumuladas", value: `${Number(s.total_hours_worked ?? 0).toLocaleString()} h` },
              { label: "Horas Extra (Overtime)", value: `${Number(s.overtime_hours ?? 0).toLocaleString()} h (${(s.overtime_pct ?? 0).toFixed(1)}%)`, color: ThemeColors.status.warning.main },
              { label: "Costo Laboral Estimado", value: formatUsd(s.total_labor_cost ?? 0), color: ThemeColors.brand.primary },
            ]}
            backFormula="Labor Cost = SUM(Hours * AnnualSalary / 2080)"
          />
          <KpiCard
            label="Productividad & Talento"
            value={`${s.avg_productivity_score ?? 0} pts`}
            hint={`Ausentismo: ${(s.absenteeism_pct ?? 0).toFixed(1)}% · Rotación: ${(s.turnover_pct ?? 0).toFixed(1)}%`}
            tone="primary"
            backTitle="Desempeño, Ausentismo y Rotación"
            backDetails={[
              { label: "Score Productividad", value: `${s.avg_productivity_score ?? 0} / 100`, color: ThemeColors.status.success.main },
              { label: "Tasa de Ausentismo", value: `${(s.absenteeism_pct ?? 0).toFixed(2)}%` },
              { label: "Rotación Estimada", value: `${(s.turnover_pct ?? 0).toFixed(2)}%` },
            ]}
            backFormula="[Productividad Ponderada] = DIVIDE(SUMX(HH * Score), SUM(HH))"
          />
          <KpiCard
            label="Seguridad HSE (TRIR / LTIFR)"
            value={`TRIR ${(s.trir ?? 0).toFixed(2)}`}
            hint={`LTIFR: ${(s.ltifr ?? 0).toFixed(2)} · ${s.days_without_lti ?? 0} días sin LTI`}
            tone={(s.trir ?? 0) <= 1.2 ? "success" : "warning"}
            backTitle="Indicadores Industriales HSE (OSHA/ISO 45001)"
            backDetails={[
              { label: "TRIR (Base 200k HH)", value: `${(s.trir ?? 0).toFixed(2)}`, color: ThemeColors.status.success.main },
              { label: "LTIFR (Base 1M HH)", value: `${(s.ltifr ?? 0).toFixed(2)}` },
              { label: "Días sin Accidentes (LTI)", value: `${s.days_without_lti ?? 0} días`, color: ThemeColors.brand.primary },
            ]}
            backFormula="TRIR = Recordables * 200,000 / Total HH | LTIFR = LTI * 1,000,000 / Total HH"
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
                    <BarChart data={data.breakdown} barGap={DesignTokens.charts.barGap} barCategoryGap={DesignTokens.charts.barCategoryGap}>
                      <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                      <XAxis dataKey="maintenance_type" tick={{ fontSize: 12 }} />
                      <YAxis yAxisId="left" tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                      <YAxis yAxisId="right" orientation="right" unit="h" tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(val, name) => [typeof val === "number" && (name?.toString() || "").includes("$") ? formatUsd(val) : `${val} h`, name || ""]} />
                      <Legend />
                      <Bar yAxisId="left" dataKey="maintenance_cost" name="Costo ($USD)" fill={ThemeColors.charts.actual} maxBarSize={DesignTokens.charts.maxBarSizeGrouped} radius={[4, 4, 0, 0]} />
                      <Bar yAxisId="right" dataKey="downtime_hours" name="Downtime (hrs)" fill={ThemeColors.status.warning.main} maxBarSize={DesignTokens.charts.maxBarSizeGrouped} radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
              <div className="card">
                <h3 className="card-title">Cantidad de Intervenciones por Tipo de Mantenimiento</h3>
                <div style={{ width: "100%", height: 260 }}>
                  <ResponsiveContainer>
                    <BarChart data={data.breakdown} barCategoryGap={DesignTokens.charts.barCategoryGap}>
                      <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                      <XAxis dataKey="maintenance_type" tick={{ fontSize: 12 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(val) => [`${val} eventos`, "Intervenciones"]} />
                      <Legend />
                      <Bar dataKey="event_count" name="Eventos Registrados" fill={ThemeColors.brand.teal} maxBarSize={DesignTokens.charts.maxBarSize} radius={[5, 5, 0, 0]}>
                        {data.breakdown.map((entry, idx) => (
                          <Cell key={idx} fill={getMaintenanceTypeColor(String(entry.maintenance_type || ""))} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
              <div className="card">
                <h3 className="card-title">Gauges de Confiabilidad Industrial (Disponibilidad &amp; OEE)</h3>
                <div style={{ display: "flex", justifyContent: "space-around", alignItems: "center", flexWrap: "wrap", gap: 16, padding: "22px 0" }}>
                  <GaugeChart
                    value={s.availability_pct ?? 95}
                    label="Disponibilidad"
                    subtitle={`MTBF ${s.mtbf_hours ?? 0}h · MTTR ${s.mttr_hours ?? 0}h`}
                    thresholds={{ warn: 92, danger: 85 }}
                    size={175}
                  />
                  <GaugeChart
                    value={s.oee_pct ?? 85}
                    label="OEE Flota"
                    subtitle={`Rend. ${s.performance_pct ?? 0}% · Cal. ${s.quality_pct ?? 0}%`}
                    thresholds={{ warn: 82, danger: 70 }}
                    size={175}
                  />
                </div>
              </div>
              {data.by_category && data.by_category.length > 0 && (
                <div className="card">
                  <h3 className="card-title">Treemap de Costos O&amp;M por Categoría de Equipo</h3>
                  <div style={{ width: "100%", height: 240 }}>
                    <ResponsiveContainer>
                      <Treemap
                        data={data.by_category.map((c, idx) => ({
                          name: String(c.equipment_type),
                          size: Number(c.maintenance_cost || 0),
                          fill: ThemeColors.charts.series[idx % ThemeColors.charts.series.length],
                        }))}
                        dataKey="size"
                        nameKey="name"
                        stroke={ThemeColors.surface.canvas}
                        fill={ThemeColors.brand.primary}
                      >
                        <Tooltip formatter={(val) => [formatUsd(Number(val ?? 0)), "Costo O&M"]} />
                      </Treemap>
                    </ResponsiveContainer>
                  </div>
                </div>
              )}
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
                      <Bar dataKey="hours_worked" name="Horas Trabajadas" fill={ThemeColors.status.success.main} maxBarSize={DesignTokens.charts.maxBarSize} radius={[4, 4, 0, 0]} />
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
                      <Bar dataKey="avg_productivity" name="Productividad (Base 100)" fill={ThemeColors.brand.primary} maxBarSize={DesignTokens.charts.maxBarSize} radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
              {data.trend && data.trend.length > 0 && (
                <div className="card" style={{ gridColumn: "1 / -1" }}>
                  <h3 className="card-title">Tendencia Mensual de Costo Laboral ($USD) y Horas Hombre</h3>
                  <div style={{ width: "100%", height: 250 }}>
                    <ResponsiveContainer>
                      <ComposedChart data={data.trend}>
                        <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                        <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                        <YAxis yAxisId="left" tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                        <YAxis yAxisId="right" orientation="right" unit="h" tick={{ fontSize: 11 }} />
                        <Tooltip formatter={(val, name) => [String(name).includes("Costo") ? formatUsd(Number(val ?? 0)) : `${Number(val).toLocaleString()} h`, name]} />
                        <Legend />
                        <Bar yAxisId="left" dataKey="labor_cost" name="Costo Laboral ($USD)" fill={ThemeColors.charts.actual} maxBarSize={DesignTokens.charts.maxBarSize} radius={[4, 4, 0, 0]} />
                        <Line yAxisId="right" type="monotone" dataKey="hours_worked" name="Horas Hombre" stroke={ThemeColors.status.success.main} strokeWidth={2.5} />
                      </ComposedChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* Modal reutilizable de Ficha de Equipo */}
      <Modal
        open={Boolean(selectedEquipDetail)}
        title={selectedEquipDetail ? `${selectedEquipDetail.equipment_id} — ${selectedEquipDetail.equipment_name}` : ""}
        subtitle={selectedEquipDetail ? `Tipo: ${selectedEquipDetail.equipment_type} · Fecha: ${selectedEquipDetail.full_date}` : ""}
        maxWidth={520}
        onClose={() => setSelectedEquipDetail(null)}
        footer={
          <div style={{ marginLeft: "auto" }}>
            <button className="btn btn-primary" onClick={() => setSelectedEquipDetail(null)}>
              Cerrar Ficha
            </button>
          </div>
        }
      >
        {selectedEquipDetail && (
          <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: 10 }}>
            <MetricTile label="Tipo de Mantenimiento" value={selectedEquipDetail.maintenance_type} />
            <MetricTile label="Estado Operativo" value={<StatusBadge value={selectedEquipDetail.equipment_status} />} />
            <MetricTile label="Downtime (Parada)" value={`${selectedEquipDetail.downtime_hours} hrs`} valueColor={ThemeColors.status.warning.main} />
            <MetricTile label="Costo de Intervención" value={formatUsd(selectedEquipDetail.maintenance_cost)} valueColor={ThemeColors.brand.primary} />
          </div>
        )}
      </Modal>

      {/* Modal reutilizable de Ficha de Colaborador */}
      <Modal
        open={Boolean(selectedWfDetail)}
        title={selectedWfDetail ? selectedWfDetail.full_name : ""}
        subtitle={selectedWfDetail ? `ID: ${selectedWfDetail.employee_id} · Cargo: ${selectedWfDetail.role}` : ""}
        maxWidth={500}
        onClose={() => setSelectedWfDetail(null)}
        footer={
          <div style={{ marginLeft: "auto" }}>
            <button className="btn btn-primary" onClick={() => setSelectedWfDetail(null)}>
              Cerrar Ficha
            </button>
          </div>
        }
      >
        {selectedWfDetail && (
          <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: 10 }}>
            <MetricTile label="Departamento" value={selectedWfDetail.department} />
            <MetricTile label="Proyecto Asignado" value={selectedWfDetail.project_name} />
            <MetricTile label="Horas Trabajadas" value={`${selectedWfDetail.hours_worked} hrs`} valueColor={ThemeColors.status.success.main} />
            <MetricTile label="Score Productividad" value={`${selectedWfDetail.productivity_score} pts`} valueColor={ThemeColors.brand.primaryMuted} />
          </div>
        )}
      </Modal>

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
