import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Activity, Radio, Thermometer, X } from "lucide-react";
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
import { apiRequest } from "../api/client";
import { ColumnDef, DataTable } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { ProgressBar } from "../components/ui/ProgressBar";
import { RoleGuard } from "../components/ui/RoleGuard";
import { StatusBadge } from "../components/ui/StatusBadge";
import {
  AssetTwinDetailOut,
  DigitalTwinAsset,
  DigitalTwinOverviewOut,
  DigitalTwinSite,
} from "../types/api";
import { formatUsd } from "../utils/format";
import { ThemeColors } from "../theme";

const SENSOR_COLORS = ThemeColors.charts.series;

export const DigitalTwinPage: React.FC = () => {
  const [overview, setOverview] = useState<DigitalTwinOverviewOut | null>(null);
  const [loadFactor, setLoadFactor] = useState<number>(100);
  const [tempDelta, setTempDelta] = useState<number>(0);
  const [selectedEquip, setSelectedEquip] = useState<string>("");
  const [assetDetail, setAssetDetail] = useState<AssetTwinDetailOut | null>(null);

  const [showIotModal, setShowIotModal] = useState(false);
  const [sensorType, setSensorType] = useState("temperature");
  const [readingValue, setReadingValue] = useState("78.5");
  const [unit, setUnit] = useState("°C");

  const [assetSearch, setAssetSearch] = useState("");
  const [assetTypeFilter, setAssetTypeFilter] = useState("");
  const [assetMinDowntime, setAssetMinDowntime] = useState(0);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadOverview = useCallback(() => {
    apiRequest<DigitalTwinOverviewOut>(
      `/digital-twin/overview?load_factor_pct=${loadFactor}&ambient_temp_delta=${tempDelta}`
    )
      .then((res) => {
        setOverview(res);
        if (!selectedEquip && res.assets.length > 0) {
          const withTelemetry = res.assets.find((a) => a.reading_count > 0);
          setSelectedEquip((withTelemetry || res.assets[0]).equipment_id);
        }
      })
      .catch((err) => setError(err.message));
  }, [loadFactor, tempDelta, selectedEquip]);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  useEffect(() => {
    if (!selectedEquip) return;
    let active = true;
    apiRequest<AssetTwinDetailOut>(`/digital-twin/assets/${encodeURIComponent(selectedEquip)}?limit=80`)
      .then((res) => active && setAssetDetail(res))
      .catch((err) => active && setError(err.message));
    return () => {
      active = false;
    };
  }, [selectedEquip]);

  const equipmentTypes = useMemo(() => {
    if (!overview?.assets) return [];
    return Array.from(new Set(overview.assets.map((a) => a.equipment_type).filter(Boolean))).sort();
  }, [overview]);

  const filteredAssets = useMemo(() => {
    if (!overview?.assets) return [];
    const q = assetSearch.trim().toLowerCase();
    return overview.assets.filter((a) => {
      if (q && !a.equipment_name.toLowerCase().includes(q) && !a.equipment_id.toLowerCase().includes(q)) return false;
      if (assetTypeFilter && a.equipment_type !== assetTypeFilter) return false;
      if (assetMinDowntime > 0 && a.downtime_hours < assetMinDowntime) return false;
      return true;
    });
  }, [overview, assetSearch, assetTypeFilter, assetMinDowntime]);

  const handleIngestTelemetry = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedEquip) return;
    setError(null);
    setMessage(null);
    try {
      const res = await apiRequest<{ anomaly_triggered: boolean; equipment_name: string }>("/digital-twin/telemetry", {
        method: "POST",
        body: JSON.stringify({
          equipment_id: selectedEquip,
          sensor_type: sensorType,
          reading_value: Number(readingValue),
          unit,
        }),
      });
      setShowIotModal(false);
      setMessage(
        res.anomaly_triggered
          ? `Alerta generada: lectura fuera de umbral en ${res.equipment_name}`
          : `Lectura IoT registrada en ${res.equipment_name}.`
      );
      loadOverview();
      const updated = await apiRequest<AssetTwinDetailOut>(`/digital-twin/assets/${encodeURIComponent(selectedEquip)}?limit=80`);
      setAssetDetail(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error enviando telemetría");
    }
  };

  const assetCols: ColumnDef<DigitalTwinAsset>[] = [
    { key: "id", header: "Activo", render: (r) => <strong>{r.equipment_id} — {r.equipment_name}</strong> },
    { key: "type", header: "Tipo", render: (r) => r.equipment_type },
    { key: "temp", header: "Temp Simulada", render: (r) => (r.simulated_temp != null ? `${r.simulated_temp} °C` : "-") },
    { key: "vib", header: "Vibración", render: (r) => (r.avg_vibration != null ? r.avg_vibration : "-") },
    { key: "al", header: "Alertas", render: (r) => `${r.alert_count} (${r.critical_alerts} crít.)` },
    { key: "hl", header: "Salud Gemelo", render: (r) => <ProgressBar value={r.twin_health_score} /> },
    { key: "st", header: "Estado", render: (r) => <StatusBadge value={r.twin_state} /> },
    {
      key: "inspect",
      header: "Telemetría",
      render: (r) => (
        <button className="btn" onClick={() => setSelectedEquip(r.equipment_id)}>
          <Activity size={13} /> Ver Curva
        </button>
      ),
    },
  ];

  const siteCols: ColumnDef<DigitalTwinSite>[] = [
    { key: "site", header: "Sitio / Infraestructura", render: (r) => <strong>{r.site_name}</strong> },
    { key: "loc", header: "Ubicación", render: (r) => `${r.city}, ${r.country}` },
    { key: "prj", header: "Proyectos", render: (r) => r.project_count },
    { key: "bud", header: "Presupuesto Sitio", render: (r) => formatUsd(r.site_budget) },
    { key: "hl", header: "Salud Sitio", render: (r) => <ProgressBar value={r.site_health_score} /> },
    { key: "st", header: "Estado", render: (r) => <StatusBadge value={r.site_status} /> },
  ];

  const s = overview?.summary;
  const sensorSeries = assetDetail?.telemetry_series || [];
  const sensorTypes = assetDetail?.sensor_types || [];

  return (
    <div>
      {/* Header compacto con acción IoT arriba a la derecha */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14, flexWrap: "wrap", gap: 10 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 22 }}>Gemelo Digital & Telemetría IoT</h1>
          <p style={{ margin: "2px 0 0", fontSize: 13, color: "var(--text-muted)" }}>
            Estado físico de flota, curvas multi-sensor SCADA y salud de sitios en tiempo real
          </p>
        </div>

        <RoleGuard permission="sources:write">
          <button className="btn btn-primary" onClick={() => setShowIotModal(true)}>
            <Radio size={14} /> Enviar Lectura IoT
          </button>
        </RoleGuard>
      </div>

      {message && <div className="card" style={{ borderColor: "var(--success)", color: "var(--success)", marginBottom: 12 }}>{message}</div>}
      {error && <div className="card" style={{ color: "var(--danger)", marginBottom: 12 }}>{error}</div>}

      {s && (
        <div className="kpi-grid" style={{ marginBottom: 14 }}>
          <KpiCard label="Activos en Gemelo" value={String(s.total_assets)} hint={`${s.healthy_assets} saludables`} tone="primary" />
          <KpiCard
            label="Salud Promedio Flota"
            value={`${s.avg_twin_health}%`}
            tone={s.avg_twin_health >= 80 ? "success" : s.avg_twin_health >= 65 ? "warning" : "danger"}
          />
          <KpiCard label="Activos Críticos" value={String(s.critical_assets)} tone={s.critical_assets > 0 ? "danger" : "success"} />
          <KpiCard label="Alertas SCADA Activas" value={String(s.active_scada_alerts)} tone="warning" />
          <KpiCard label="Sitios Conectados" value={String(s.connected_sites)} tone="primary" />
        </div>
      )}

      {/* Barra compacta de simulador de estrés para que los 2 gráficos quepan enteros a primera vista */}
      <div className="card" style={{ marginBottom: 14, padding: "12px 18px" }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 16 }}>
          <span style={{ fontSize: 13, fontWeight: 600, display: "inline-flex", alignItems: "center", gap: 6 }}>
            <Thermometer size={15} color={ThemeColors.brand.primaryMuted} /> Simulador de Estrés Operativo:
          </span>
          <label style={{ fontSize: 12, display: "flex", alignItems: "center", gap: 8, flex: 1, minWidth: 220 }}>
            <span>Carga: <strong>{loadFactor}%</strong></span>
            <input type="range" min={70} max={150} value={loadFactor} onChange={(e) => setLoadFactor(Number(e.target.value))} style={{ flex: 1 }} />
          </label>
          <label style={{ fontSize: 12, display: "flex", alignItems: "center", gap: 8, flex: 1, minWidth: 220 }}>
            <span>Delta Temp: <strong>{tempDelta >= 0 ? `+${tempDelta}` : tempDelta} °C</strong></span>
            <input type="range" min={-10} max={20} value={tempDelta} onChange={(e) => setTempDelta(Number(e.target.value))} style={{ flex: 1 }} />
          </label>
        </div>
      </div>

      {/* Gráficos principales completos arriba del pliegue */}
      <div className="charts-grid-2">
        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8, gap: 10 }}>
            <h3 className="card-title" style={{ margin: 0 }}>
              Telemetría Multi-Sensor: {assetDetail?.equipment.equipment_name || selectedEquip}
            </h3>
            {overview && (
              <select className="select" style={{ maxWidth: 220 }} value={selectedEquip} onChange={(e) => setSelectedEquip(e.target.value)}>
                {overview.assets.map((a) => (
                  <option key={a.equipment_id} value={a.equipment_id}>
                    {a.equipment_id} — {a.equipment_name} ({a.reading_count})
                  </option>
                ))}
              </select>
            )}
          </div>
          <div style={{ width: "100%", height: 220 }}>
            <ResponsiveContainer>
              <LineChart data={sensorSeries}>
                <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                <XAxis dataKey="timestamp" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                {sensorTypes.length > 0 ? (
                  sensorTypes.map((st, idx) => (
                    <Line
                      key={st}
                      type="monotone"
                      dataKey={st}
                      name={st}
                      stroke={SENSOR_COLORS[idx % SENSOR_COLORS.length]}
                      strokeWidth={2}
                      dot={false}
                      connectNulls
                    />
                  ))
                ) : (
                  <Line type="monotone" dataKey="value" name="Lectura" stroke={ThemeColors.brand.primaryMuted} dot={false} />
                )}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {overview && (
          <div className="card">
            <h3 className="card-title">Salud de Sitios e Infraestructura</h3>
            <div style={{ width: "100%", height: 220 }}>
              <ResponsiveContainer>
                <BarChart data={overview.sites}>
                  <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                  <XAxis dataKey="city" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="site_health_score" name="Salud Sitio (%)" fill={ThemeColors.status.success.main} radius={[5, 5, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}
      </div>

      {overview && (
        <div style={{ display: "grid", gap: 20 }}>
          {assetDetail && assetDetail.alerts.length > 0 && (
            <div className="card">
              <h3 className="card-title">
                Alertas SCADA Activas en {assetDetail.equipment.equipment_name} ({assetDetail.alerts.length})
              </h3>
              <DataTable
                rows={assetDetail.alerts}
                columns={[
                  { key: "id", header: "Alerta", render: (a) => <strong>{a.alert_id}</strong> },
                  { key: "s", header: "Sensor", render: (a) => a.sensor_type },
                  { key: "v", header: "Valor / Umbral", render: (a) => `${a.current_value} / ${a.threshold} ${a.unit}` },
                  { key: "ts", header: "Timestamp", render: (a) => a.alert_timestamp },
                  { key: "sev", header: "Severidad", render: (a) => <StatusBadge value={a.severity} /> },
                ]}
                keyExtractor={(a) => a.alert_id}
                maxRows={6}
                modalTitle={`Alertas de ${assetDetail.equipment.equipment_name}`}
              />
            </div>
          )}

          <div className="card">
            <h3 className="card-title">Activos Físicos Conectados al Gemelo ({filteredAssets.length})</h3>
            <DataTable
              rows={filteredAssets}
              columns={assetCols}
              keyExtractor={(r) => r.equipment_id}
              maxRows={10}
              modalTitle="Todos los Activos Físicos del Gemelo Digital"
              toolbar={
                <div className="filter-bar">
                  <input
                    className="input"
                    style={{ maxWidth: 230 }}
                    placeholder="Buscar equipo por nombre o ID..."
                    value={assetSearch}
                    onChange={(e) => setAssetSearch(e.target.value)}
                  />
                  <select className="select" style={{ maxWidth: 200 }} value={assetTypeFilter} onChange={(e) => setAssetTypeFilter(e.target.value)}>
                    <option value="">Todos los tipos de equipo</option>
                    {equipmentTypes.map((t) => (
                      <option key={t} value={t}>{t}</option>
                    ))}
                  </select>
                  <select className="select" style={{ maxWidth: 180 }} value={assetMinDowntime} onChange={(e) => setAssetMinDowntime(Number(e.target.value))}>
                    <option value={0}>Todas las horas downtime</option>
                    <option value={5}>&gt;= 5 hrs</option>
                    <option value={20}>&gt;= 20 hrs</option>
                    <option value={40}>&gt;= 40 hrs</option>
                  </select>
                </div>
              }
            />
          </div>

          <div className="card">
            <h3 className="card-title">Estado por Sitio de Infraestructura</h3>
            <DataTable rows={overview.sites} columns={siteCols} keyExtractor={(r) => r.location_id} maxRows={10} modalTitle="Sitios de Infraestructura" />
          </div>
        </div>
      )}

      {/* Modal superior para ingesta IoT en vivo */}
      {showIotModal && (
        <div className="modal-backdrop" onClick={() => setShowIotModal(false)}>
          <div className="modal-panel" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
              <h3 style={{ margin: 0 }}>Enviar Lectura IoT al Gemelo Digital</h3>
              <button type="button" className="btn" onClick={() => setShowIotModal(false)}>
                <X size={14} /> Cerrar
              </button>
            </div>
            <form onSubmit={handleIngestTelemetry} style={{ display: "grid", gap: 12 }}>
              <div>
                <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 4 }}>Equipo destino</label>
                <select className="select" value={selectedEquip} onChange={(e) => setSelectedEquip(e.target.value)}>
                  {(overview?.assets || []).map((a) => (
                    <option key={a.equipment_id} value={a.equipment_id}>{a.equipment_id} — {a.equipment_name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 4 }}>Sensor</label>
                <select className="select" value={sensorType} onChange={(e) => setSensorType(e.target.value)}>
                  <option value="temperature">Temperature</option>
                  <option value="vibration">Vibration</option>
                  <option value="pressure">Pressure</option>
                  <option value="oil_pressure">Oil Pressure</option>
                  <option value="discharge_temp">Discharge Temp</option>
                </select>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "2fr 1fr", gap: 10 }}>
                <div>
                  <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 4 }}>Valor medido</label>
                  <input className="input" type="number" step="0.1" value={readingValue} onChange={(e) => setReadingValue(e.target.value)} required />
                </div>
                <div>
                  <label style={{ display: "block", fontSize: 12, fontWeight: 600, marginBottom: 4 }}>Unidad</label>
                  <input className="input" value={unit} onChange={(e) => setUnit(e.target.value)} required />
                </div>
              </div>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: 8, marginTop: 6 }}>
                <button type="button" className="btn" onClick={() => setShowIotModal(false)}>Cancelar</button>
                <button className="btn btn-primary" type="submit">Enviar Lectura</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
export default DigitalTwinPage;
