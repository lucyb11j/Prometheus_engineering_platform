import React, { useCallback, useEffect, useMemo, useState } from "react";
import { RefreshCw } from "lucide-react";
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest } from "../api/client";
import { ColumnDef, DataTable } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { RoleGuard } from "../components/ui/RoleGuard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { MlModelMeta, MlStatusOut, PortfolioForecastOut, ProjectForecastDetailOut } from "../types/api";
import { formatCompactUsd, formatModelMetrics, formatUsd } from "../utils/format";
import { DesignTokens, ThemeColors } from "../theme";

export const ForecastingPage: React.FC = () => {
  const [portfolio, setPortfolio] = useState<PortfolioForecastOut | null>(null);
  const [mlStatus, setMlStatus] = useState<MlStatusOut | null>(null);
  const [selectedProject, setSelectedProject] = useState<string>("");
  const [horizon, setHorizon] = useState<number>(3);
  const [projDetail, setProjDetail] = useState<ProjectForecastDetailOut | null>(null);
  const [tab, setTab] = useState<"cost" | "schedule" | "equipment" | "risk" | "ml">("cost");
  const [training, setTraining] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(() => {
    Promise.all([
      apiRequest<PortfolioForecastOut>(`/forecasts/portfolio?horizon_months=${horizon}`),
      apiRequest<MlStatusOut>("/forecasts/ml/status"),
    ])
      .then(([portRes, mlRes]) => {
        setPortfolio(portRes);
        setMlStatus(mlRes);
        if (!selectedProject && portRes.cost_forecasts.length > 0) {
          setSelectedProject(portRes.cost_forecasts[0].project_id);
        }
      })
      .catch((err) => setError(err.message));
  }, [horizon, selectedProject]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  useEffect(() => {
    if (!selectedProject) return;
    let active = true;
    apiRequest<ProjectForecastDetailOut>(
      `/forecasts/projects/${encodeURIComponent(selectedProject)}?horizon_months=${horizon}`
    )
      .then((res) => active && setProjDetail(res))
      .catch((err) => active && setError(err.message));
    return () => {
      active = false;
    };
  }, [selectedProject, horizon]);

  const handleTrainModels = async () => {
    setTraining(true);
    setError(null);
    setMessage(null);
    try {
      await apiRequest("/forecasts/ml/train", { method: "POST" });
      setMessage("Modelos Random Forest e IsolationForest reentrenados y versionados.");
      loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error entrenando modelos ML");
    } finally {
      setTraining(false);
    }
  };

  const combinedTrajectory = useMemo(() => {
    if (!projDetail) return [];
    const hist = projDetail.historical.map((h) => ({
      period: h.period,
      actual_cost: h.actual_cost,
      predicted_cost: null as number | null,
      lower_bound: null as number | null,
      upper_bound: null as number | null,
    }));
    const pred = projDetail.forecast.map((f) => ({
      period: f.period,
      actual_cost: null as number | null,
      predicted_cost: f.predicted_cost,
      lower_bound: f.lower_bound,
      upper_bound: f.upper_bound,
    }));
    return [...hist, ...pred];
  }, [projDetail]);

  const minRulAsset = useMemo(() => {
    if (!portfolio?.equipment_failures?.length) return null;
    return portfolio.equipment_failures.reduce((min, cur) =>
      (cur.estimated_rul_days ?? 999) < (min.estimated_rul_days ?? 999) ? cur : min
    );
  }, [portfolio]);

  const costCols: ColumnDef<PortfolioForecastOut["cost_forecasts"][number]>[] = [
    { key: "id", header: "Proyecto", render: (r) => <strong>{r.project_id} — {r.project_name}</strong> },
    { key: "b", header: "Presupuesto", render: (r) => formatUsd(r.budget) },
    { key: "eac", header: "EAC Proyectado", render: (r) => <strong>{formatUsd(r.predicted_eac)}</strong> },
    { key: "ov", header: "Desvío Estimado", render: (r) => `${formatUsd(r.projected_overrun)} (${r.projected_overrun_pct}%)` },
    { key: "cpi", header: "CPI", render: (r) => r.cpi.toFixed(2) },
    { key: "st", header: "Diagnóstico", render: (r) => <StatusBadge value={r.cost_risk_status} /> },
  ];

  const schedCols: ColumnDef<PortfolioForecastOut["schedule_forecasts"][number]>[] = [
    { key: "id", header: "Proyecto", render: (r) => <strong>{r.project_id} — {r.project_name}</strong> },
    { key: "prog", header: "Avance Real / Plan", render: (r) => `${r.current_progress_pct}% / ${r.planned_progress_pct}%` },
    { key: "spi", header: "SPI", render: (r) => r.avg_spi.toFixed(2) },
    { key: "del", header: "Retraso Estimado", render: (r) => `${r.estimated_delay_days} días` },
    { key: "st", header: "Estado", render: (r) => <StatusBadge value={r.schedule_status} /> },
  ];

  const eqCols: ColumnDef<PortfolioForecastOut["equipment_failures"][number]>[] = [
    { key: "eq", header: "Equipo", render: (r) => <strong>{r.equipment_name}</strong> },
    { key: "type", header: "Tipo", render: (r) => r.equipment_type },
    { key: "corr", header: "Correctivos / Total", render: (r) => `${r.corrective_count} / ${r.event_count}` },
    { key: "mttr", header: "MTTR / MTBF", render: (r) => `${r.mttr_hours ?? "-"}h / ${r.mtbf_hours ?? "-"}h` },
    {
      key: "rul",
      header: "RUL Est. (FR-055)",
      render: (r) => (
        <strong>
          {r.estimated_rul_days ?? "-"} d ({((r.estimated_rul_days ?? 0) * 10).toLocaleString()} h)
        </strong>
      ),
    },
    { key: "prob", header: "Prob. Falla", render: (r) => `${(r.failure_probability * 100).toFixed(1)}%` },
    { key: "tier", header: "Riesgo", render: (r) => <StatusBadge value={r.failure_risk_tier} /> },
    { key: "act", header: "Acción Recomendada", render: (r) => r.recommended_action },
  ];

  const riskCols: ColumnDef<PortfolioForecastOut["risk_scores"][number]>[] = [
    { key: "id", header: "Riesgo", render: (r) => <strong>{r.risk_id} — {r.risk_name}</strong> },
    { key: "proj", header: "Proyecto", render: (r) => r.project_name },
    { key: "emv", header: "Exposición EMV ($)", render: (r) => <strong>{formatUsd(r.emv_cost)}</strong> },
    { key: "idx", header: "Índice ML", render: (r) => `${r.ml_risk_index}/100` },
    { key: "lvl", header: "Nivel", render: (r) => <StatusBadge value={r.risk_level} /> },
    { key: "mit", header: "Mitigación Sugerida", render: (r) => r.recommended_mitigation },
  ];

  const modelCols: ColumnDef<MlModelMeta>[] = [
    { key: "name", header: "Modelo", render: (r) => <strong>{r.model_name} (v{r.version})</strong> },
    { key: "alg", header: "Algoritmo", render: (r) => r.algorithm },
    { key: "cnt", header: "Muestras", render: (r) => r.sample_count },
    { key: "met", header: "Métricas", render: (r) => formatModelMetrics(r.metrics) },
    { key: "st", header: "Monitoreo", render: (r) => <StatusBadge value={r.monitoring_status === "HEALTHY" ? "ONLINE" : "AT RISK"} /> },
  ];

  const featureImportanceData = useMemo(() => {
    const costModel = mlStatus?.models.find((m) => m.model_name === "cost_overrun_rf");
    if (!costModel?.feature_importances) return [];
    return Object.entries(costModel.feature_importances).map(([feature, importance]) => ({
      feature,
      importance_pct: Number((importance * 100).toFixed(1)),
    }));
  }, [mlStatus]);

  const anomalyCols: ColumnDef<MlStatusOut["scada_anomalies"][number]>[] = [
    { key: "eq", header: "Equipo", render: (r) => <strong>{r.equipment_id}</strong> },
    { key: "sen", header: "Sensor", render: (r) => r.sensor_type },
    { key: "val", header: "Lectura", render: (r) => `${r.reading_value} ${r.unit}` },
    { key: "z", header: "Z-Score", render: (r) => r.z_score },
    { key: "ts", header: "Timestamp", render: (r) => r.reading_timestamp },
    { key: "sev", header: "Severidad", render: (r) => <StatusBadge value={r.severity} /> },
  ];

  const s = portfolio?.summary;

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 18, flexWrap: "wrap", gap: 12 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 22 }}>Analítica Predictiva & Machine Learning (R4 / R5)</h1>
          <p style={{ margin: "4px 0 0", fontSize: 13, color: "var(--text-muted)" }}>
            Forecasting EAC, retrasos, modelos Random Forest versionados y detección de anomalías SCADA (IsolationForest)
          </p>
        </div>

        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <select
            className="select"
            style={{ maxWidth: 170 }}
            value={horizon}
            onChange={(e) => setHorizon(Number(e.target.value))}
          >
            <option value={3}>Horizonte: 3 meses</option>
            <option value={6}>Horizonte: 6 meses</option>
            <option value={12}>Horizonte: 12 meses</option>
          </select>

          <RoleGuard permission="ml:manage">
            <button className="btn btn-primary" onClick={handleTrainModels} disabled={training}>
              <RefreshCw size={14} /> {training ? "Entrenando..." : "Reentrenar ML"}
            </button>
          </RoleGuard>
        </div>
      </div>

      {message && <div className="card" style={{ borderColor: "var(--success)", color: "var(--success)", marginBottom: 14 }}>{message}</div>}
      {error && <div className="card" style={{ color: "var(--danger)", marginBottom: 14 }}>{error}</div>}

      {s && (
        <div className="kpi-grid">
          <KpiCard label="EAC Total Proyectado" value={formatUsd(s.total_predicted_eac)} hint={`Presupuesto: ${formatUsd(s.total_budget)}`} />
          <KpiCard label="Sobrecosto Proyectado" value={formatUsd(s.projected_portfolio_overrun)} tone={s.projected_portfolio_overrun > 0 ? "danger" : "success"} />
          <KpiCard label="Proyectos con Retraso" value={String(s.delayed_projects_count)} tone={s.delayed_projects_count > 0 ? "warning" : "success"} />
          <KpiCard
            label="RUL Mínimo Activo Crítico"
            value={minRulAsset ? `${minRulAsset.estimated_rul_days ?? "-"} días` : "N/A"}
            hint={minRulAsset ? `${minRulAsset.equipment_name} (${((minRulAsset.estimated_rul_days ?? 0) * 10)} h)` : "Sin alertas"}
            tone={(minRulAsset?.estimated_rul_days ?? 90) < 30 ? "danger" : "warning"}
          />
          <KpiCard
            label="Estado Drift MLOps"
            value={mlStatus?.drift_report?.overall_status || "HEALTHY"}
            hint={`Drift Score: ${mlStatus?.drift_report?.avg_drift_score ?? 0} · ${mlStatus?.scada_anomalies.length ?? 0} anomalías`}
            tone={mlStatus?.drift_report?.overall_status === "HEALTHY" ? "success" : "warning"}
          />
          <KpiCard label="Exposición EMV Riesgos" value={formatUsd(s.total_risk_emv)} />
        </div>
      )}

      {portfolio && (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(430px, 1fr))", gap: 20, marginBottom: 20 }}>
          <div className="card">
            <h3 className="card-title">Presupuesto vs EAC Proyectado por Proyecto</h3>
            <div style={{ width: "100%", height: 270 }}>
              <ResponsiveContainer>
                <BarChart data={portfolio.cost_forecasts.slice(0, 8)}>
                  <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                  <XAxis dataKey="project_id" tick={{ fontSize: 11 }} />
                  <YAxis tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(val) => formatUsd(Number(val ?? 0))} />
                  <Legend />
                  <Bar dataKey="budget" name="Presupuesto (BAC)" fill={ThemeColors.charts.budget} maxBarSize={DesignTokens.charts.maxBarSizeGrouped} radius={[4, 4, 0, 0]} />
                  <Bar dataKey="predicted_eac" name="EAC Proyectado" fill={ThemeColors.charts.forecast} maxBarSize={DesignTokens.charts.maxBarSizeGrouped} radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10, gap: 10 }}>
              <h3 className="card-title" style={{ margin: 0 }}>Proyección Mensual ({projDetail?.model_type || "ML"})</h3>
              <select
                className="select"
                style={{ maxWidth: 210 }}
                value={selectedProject}
                onChange={(e) => setSelectedProject(e.target.value)}
              >
                {portfolio.cost_forecasts.map((p) => (
                  <option key={p.project_id} value={p.project_id}>
                    {p.project_id} — {p.project_name}
                  </option>
                ))}
              </select>
            </div>
            <div style={{ width: "100%", height: 260 }}>
              <ResponsiveContainer>
                <ComposedChart data={combinedTrajectory}>
                  <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} vertical={false} />
                  <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                  <YAxis tickFormatter={formatCompactUsd} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(val) => formatUsd(Number(val ?? 0))} />
                  <Legend />
                  <Area type="monotone" dataKey="upper_bound" name="Banda P90 (Superior)" stroke={ThemeColors.brand.purple} fill={ThemeColors.brand.purple} fillOpacity={0.14} />
                  <Area type="monotone" dataKey="lower_bound" name="Banda P10 (Inferior)" stroke={ThemeColors.text.subtle} fill={ThemeColors.surface.canvas} fillOpacity={0.85} strokeDasharray="3 3" />
                  <Line type="monotone" dataKey="actual_cost" name="Gasto Real" stroke={ThemeColors.brand.primary} strokeWidth={2.5} />
                  <Line type="monotone" dataKey="predicted_cost" name="Pronóstico P50 (ML)" stroke={ThemeColors.brand.purple} strokeDasharray="5 5" strokeWidth={2.5} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      <div style={{ display: "flex", gap: 8, marginBottom: 14, flexWrap: "wrap" }}>
        <button className={`btn ${tab === "cost" ? "btn-primary" : ""}`} onClick={() => setTab("cost")}>Cost Forecasting</button>
        <button className={`btn ${tab === "schedule" ? "btn-primary" : ""}`} onClick={() => setTab("schedule")}>Schedule Delay</button>
        <button className={`btn ${tab === "equipment" ? "btn-primary" : ""}`} onClick={() => setTab("equipment")}>Fallas Equipos</button>
        <button className={`btn ${tab === "risk" ? "btn-primary" : ""}`} onClick={() => setTab("risk")}>Risk Scoring EMV</button>
        <button className={`btn ${tab === "ml" ? "btn-primary" : ""}`} onClick={() => setTab("ml")}>Modelos RF & Anomalías SCADA (R5)</button>
      </div>

      {portfolio && (
        <div className="card">
          {tab === "cost" && <DataTable rows={portfolio.cost_forecasts} columns={costCols} keyExtractor={(r) => r.project_id} maxRows={10} modalTitle="Cost Forecasting Completo" />}
          {tab === "schedule" && <DataTable rows={portfolio.schedule_forecasts} columns={schedCols} keyExtractor={(r) => r.project_id} maxRows={10} modalTitle="Schedule Delay Completo" />}
          {tab === "equipment" && <DataTable rows={portfolio.equipment_failures} columns={eqCols} keyExtractor={(r) => r.equipment_id} maxRows={10} modalTitle="Predicción de Fallas en Equipos" />}
          {tab === "risk" && <DataTable rows={portfolio.risk_scores} columns={riskCols} keyExtractor={(r) => r.risk_id} maxRows={10} modalTitle="Risk Scoring EMV Completo" />}
          {tab === "ml" && mlStatus && (
            <div style={{ display: "grid", gap: 20 }}>
              <div className="charts-grid-2">
                <div>
                  <h3 className="card-title">Model Registry &amp; Métricas Out-of-Sample (CV / RMSE / MAPE / F1 / ROC-AUC)</h3>
                  <DataTable rows={mlStatus.models} columns={modelCols} keyExtractor={(r) => r.model_name} />
                </div>
                {featureImportanceData.length > 0 && (
                  <div>
                    <h3 className="card-title">Variables Explicativas de Sobrecosto (%)</h3>
                    <div style={{ width: "100%", height: 220 }}>
                      <ResponsiveContainer>
                        <BarChart data={featureImportanceData} layout="vertical">
                          <CartesianGrid strokeDasharray="3 3" stroke={ThemeColors.charts.grid} horizontal={false} />
                          <XAxis type="number" unit="%" tick={{ fontSize: 11 }} />
                          <YAxis type="category" dataKey="feature" width={145} tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Bar dataKey="importance_pct" name="Importancia (%)" fill={ThemeColors.brand.purple} radius={[0, 4, 4, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                )}
              </div>

              {mlStatus.drift_report && mlStatus.drift_report.features.length > 0 && (
                <div>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
                    <h3 className="card-title" style={{ margin: 0 }}>Monitoreo MLOps — Data Drift &amp; Model Drift por Feature</h3>
                    <StatusBadge value={mlStatus.drift_report.overall_status === "HEALTHY" ? "ONLINE" : "AT RISK"} />
                  </div>
                  <DataTable
                    rows={mlStatus.drift_report.features}
                    columns={[
                      { key: "f", header: "Feature", render: (r) => <strong>{r.feature}</strong> },
                      { key: "bm", header: "Media Baseline", render: (r) => r.baseline_mean.toLocaleString() },
                      { key: "cm", header: "Media Actual", render: (r) => r.current_mean.toLocaleString() },
                      { key: "ds", header: "Z-Shift (Drift)", render: (r) => `${r.drift_score} σ` },
                      { key: "st", header: "Estado Drift", render: (r) => <StatusBadge value={r.status === "HEALTHY" ? "ONLINE" : r.status} /> },
                    ]}
                    keyExtractor={(r) => r.feature}
                  />
                </div>
              )}
              <div>
                <h3 className="card-title">Anomalías Detectadas en Telemetría SCADA (IsolationForest D27)</h3>
                <DataTable rows={mlStatus.scada_anomalies} columns={anomalyCols} keyExtractor={(r, i) => `${r.equipment_id}-${i}`} emptyText="No se detectaron lecturas anómalas" />
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
export default ForecastingPage;
