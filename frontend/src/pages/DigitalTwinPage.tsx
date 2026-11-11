import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Activity, Radio, Thermometer } from "lucide-react";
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

export const DigitalTwinPage: React.FC = () => {
  const [overview, setOverview] = useState<DigitalTwinOverviewOut | null>(null);
  const [loadFactor, setLoadFactor] = useState<number>(100);
  const [tempDelta, setTempDelta] = useState<number>(0);
  const [selectedEquip, setSelectedEquip] = useState<string>("");
  const [assetDetail, setAssetDetail] = useState<AssetTwinDetailOut | null>(null);

  const [sensorType, setSensorType] = useState("temperature");
  const [readingValue, setReadingValue] = useState("78.5");
  const [unit, setUnit] = useState("°C");
  const [assetSearch, setAssetSearch] = useState("");
  const [assetTypeFilter, setAssetTypeFilter] = useState("");
  const [assetMinDowntime, setAssetMinDowntime] = useState(0);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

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

  const loadOverview = useCallback(() => {
    apiRequest<DigitalTwinOverviewOut>(
      `/digital-twin/overview?load_factor_pct=${loadFactor}&ambient_temp_delta=${tempDelta}`
    )
      .then((res) => {
        setOverview(res);
        if (!selectedEquip && res.assets.length > 0) {
          setSelectedEquip(res.assets[0].equipment_id);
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
    apiRequest<AssetTwinDetailOut>(`/digital-twin/assets/${encodeURIComponent(selectedEquip)}`)
      .then((res) => active && setAssetDetail(res))
      .catch((err) => active && setError(err.message));
    return () => {
      active = false;
    };
  }, [selectedEquip]);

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
      setMessage(
        res.anomaly_triggered
          ? `⚠️ Lectura registrada en ${res.equipment_name} — ¡Anomalía SCADA detectada y alerta generada!`
          : `✓ Lectura IoT registrada en ${res.equipment_name}.`
      );
      loadOverview();
      const updated = await apiRequest<AssetTwinDetailOut>(`/digital-twin/assets/${encodeURIComponent(selectedEquip)}`);
      setAssetDetail(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error enviando telemetría");
    }
  };

  const assetCols: ColumnDef<DigitalTwinAsset>[] = [
    { key: "id", header: "Activo", render: (r) => <strong>{r.equipment_id} — {r.equipment_name}</strong> },
    { key: "type", header: "Tipo", render: (r) => r.equipment_type },
    { key: "temp", header: "Temp Simulada", render: (r) => (r.simulated_temp != null ? `${r.simulated_temp} °C` : "-") },
    { key: "vib", header: "Vibración Prom.", render: (r) => (r.avg_vibration != null ? r.avg_vibration : "-") },
    { key: "al", header: "Alertas", render: (r) => `${r.alert_count} (${r.critical_alerts} crít.)` },
    { key: "hl", header: "Salud Gemelo", render: (r) => <ProgressBar value={r.twin_health_score} /> },
    { key: "st", header: "Estado", render: (r) => <StatusBadge value={r.twin_state} /> },
    {
      key: "inspect",
      header: "Telemetría",
      render: (r) => (
        <button className="btn" onClick={() => setSelectedEquip(r.equipment_id)}>
          <Activity size={13} /> Inspeccionar
        </button>
      ),
    },
  ];

  const siteCols: ColumnDef<DigitalTwinSite>[] = [
    { key: "site", header: "Sitio / Infraestructura", render: (r) => <strong>{r.site_name}</strong> },
    { key: "loc", header: "Ubicación", render: (r) => `${r.city}, ${r.country}` },
    { key: "prj", header: "Proyectos", render: (r) => r.project_count },
    { key: "bud", header: "Presupuesto Sitio", render: (r) => formatUsd(r.site_budget) },
    { key: "hl", header: "Salud Sitio", render: (r) => `${r.site_health_score}%` },
    { key: "st", header: "Estado", render: (r) => <StatusBadge value={r.site_status} /> },
  ];

  const s = overview?.summary;

  return (
    <div>
      <div style={{ marginBottom: 18 }}>
        <h1 style={{ margin: 0, fontSize: 22 }}>Gemelo Digital & Telemetría IoT (Release 7)</h1>
        <p style={{ margin: "4px 0 0", fontSize: 13, color: "var(--text-muted)" }}>
          Réplica virtual de flota física, sensores SCADA en vivo, estrés operativo y salud por sitio de infraestructura
        </p>
      </div>

      {message && <div className="card" style={{ borderColor: "var(--success)", color: "var(--success)", marginBottom: 14 }}>{message}</div>}
      {error && <div className="card" style={{ color: "var(--danger)", marginBottom: 14 }}>{error}</div>}

      {s && (
        <div className="kpi-grid">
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

      {/* Simulador de Condiciones Operativas sobre el Gemelo */}
      <div className="card" style={{ marginBottom: 20 }}>
        <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Thermometer size={16} color="#2563eb" /> Simulador de Estrés Operativo sobre el Gemelo Digital (DT-006)
        </h3>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 20 }}>
          <label style={{ fontSize: 13 }}>
            Factor de Carga Operativa (%): <strong>{loadFactor}%</strong>
            <input
              type="range"
              min={70}
              max={150}
              value={loadFactor}
              onChange={(e) => setLoadFactor(Number(e.target.value))}
              style={{ width: "100%" }}
            />
          </label>
          <label style={{ fontSize: 13 }}>
            Variación Temperatura Ambiente (°C): <strong>{tempDelta >= 0 ? `+${tempDelta}` : tempDelta} °C</strong>
            <input
              type="range"
              min={-10}
              max={20}
              value={tempDelta}
              onChange={(e) => setTempDelta(Number(e.target.value))}
              style={{ width: "100%" }}
            />
          </label>
        </div>
      </div>

      {/* Telemetría del Activo Seleccionado + Salud por Sitio */}
      <div className="charts-grid-2">
        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10, gap: 10 }}>
            <h3 className="card-title" style={{ margin: 0 }}>
              Telemetría SCADA: {assetDetail?.equipment.equipment_name || selectedEquip}
            </h3>
            {overview && (
              <select className="select" style={{ maxWidth: 210 }} value={selectedEquip} onChange={(e) => setSelectedEquip(e.target.value)}>
                {overview.assets.map((a) => (
                  <option key={a.equipment_id} value={a.equipment_id}>
                    {a.equipment_id} — {a.equipment_name}
                  </option>
                ))}
              </select>
            )}
          </div>
          <div style={{ width: "100%", height: 255 }}>
            <ResponsiveContainer>
              <LineChart data={assetDetail?.telemetry || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="timestamp" tick={false} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="value" name="Lectura Sensor" stroke="#2563eb" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {overview && (
          <div className="card">
            <h3 className="card-title">Salud de Sitios e Infraestructura (D39)</h3>
            <div style={{ width: "100%", height: 255 }}>
              <ResponsiveContainer>
                <BarChart data={overview.sites}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="city" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="site_health_score" name="Salud Sitio (%)" fill="#16a34a" radius={[5, 5, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}
      </div>

      {/* Simulador de Ingesta IoT en Vivo (D35) */}
      <RoleGuard permission="sources:write">
        <form className="card" onSubmit={handleIngestTelemetry} style={{ marginBottom: 20 }}>
          <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Radio size={15} color="#16a34a" /> Ingesta IoT en Tiempo Real hacia {selectedEquip}
          </h3>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 140px auto", gap: 10 }}>
            <select className="select" value={sensorType} onChange={(e) => setSensorType(e.target.value)}>
              <option value="temperature">Temperature</option>
              <option value="vibration">Vibration</option>
              <option value="pressure">Pressure</option>
              <option value="rpm">RPM</option>
            </select>
            <input className="input" type="number" step="0.1" value={readingValue} onChange={(e) => setReadingValue(e.target.value)} required />
            <input className="input" value={unit} onChange={(e) => setUnit(e.target.value)} required />
            <button className="btn btn-primary" type="submit">Enviar Lectura IoT</button>
          </div>
        </form>
      </RoleGuard>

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
    </div>
  );
};
export default DigitalTwinPage;

