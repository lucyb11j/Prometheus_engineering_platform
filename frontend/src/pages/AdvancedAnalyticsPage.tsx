import React, { useEffect, useState } from "react";
import { Bot, Send, Sliders, Sparkles } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiRequest } from "../api/client";
import { ColumnDef, DataTable } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { StatusBadge } from "../components/ui/StatusBadge";
import {
  CopilotResponseOut,
  MonteCarloOut,
  ProjectDashboardOut,
  ResourceOptimizationOut,
  ScenarioOut,
} from "../types/api";
import { formatUsd } from "../utils/format";

export const AdvancedAnalyticsPage: React.FC = () => {
  const [tab, setTab] = useState<"simulation" | "optimization" | "copilot">("simulation");
  const [projects, setProjects] = useState<ProjectDashboardOut[]>([]);
  const [projectId, setProjectId] = useState<string>("");
  const [iterations, setIterations] = useState<number>(2000);
  const [mc, setMc] = useState<MonteCarloOut | null>(null);

  const [costShock, setCostShock] = useState<number>(5);
  const [schedAccel, setSchedAccel] = useState<number>(3);
  const [riskMit, setRiskMit] = useState<number>(30);
  const [scenarios, setScenarios] = useState<ScenarioOut | null>(null);

  const [extraBudget, setExtraBudget] = useState<number>(250000);
  const [opt, setOpt] = useState<ResourceOptimizationOut | null>(null);

  const [question, setQuestion] = useState<string>("");
  const [copilot, setCopilot] = useState<CopilotResponseOut | null>(null);
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiRequest<ProjectDashboardOut[]>("/analytics/projects").then(setProjects).catch(() => {});
    apiRequest<CopilotResponseOut>("/advanced/copilot", {
      method: "POST",
      body: JSON.stringify({ question: "Dame un resumen ejecutivo del portafolio" }),
    })
      .then(setCopilot)
      .catch(() => {});
  }, []);

  useEffect(() => {
    apiRequest<MonteCarloOut>("/advanced/monte-carlo", {
      method: "POST",
      body: JSON.stringify({ project_id: projectId || null, iterations }),
    })
      .then(setMc)
      .catch((err) => setError(err.message));
  }, [projectId, iterations]);

  useEffect(() => {
    apiRequest<ScenarioOut>("/advanced/scenarios", {
      method: "POST",
      body: JSON.stringify({
        cost_shock_pct: costShock,
        schedule_acceleration_pct: schedAccel,
        risk_mitigation_pct: riskMit,
      }),
    })
      .then(setScenarios)
      .catch((err) => setError(err.message));
  }, [costShock, schedAccel, riskMit]);

  const runOptimizer = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setError(null);
    try {
      const res = await apiRequest<ResourceOptimizationOut>("/advanced/optimize-resources", {
        method: "POST",
        body: JSON.stringify({ extra_budget: extraBudget }),
      });
      setOpt(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error ejecutando optimizador");
    }
  };

  useEffect(() => {
    runOptimizer();
  }, []);

  const askCopilot = async (promptText: string) => {
    if (!promptText.trim()) return;
    setAsking(true);
    setError(null);
    try {
      const res = await apiRequest<CopilotResponseOut>("/advanced/copilot", {
        method: "POST",
        body: JSON.stringify({ question: promptText }),
      });
      setCopilot(res);
      setQuestion("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error consultando Copilot");
    } finally {
      setAsking(false);
    }
  };

  const scenarioCols: ColumnDef<ScenarioOut["scenarios"][number]>[] = [
    { key: "s", header: "Escenario", render: (r) => <strong>{r.scenario}</strong> },
    { key: "c", header: "Costo Proyectado", render: (r) => formatUsd(r.projected_total_cost) },
    { key: "v", header: "Variación vs Presupuesto", render: (r) => formatUsd(r.variance_vs_budget) },
    { key: "spi", header: "SPI Proyectado", render: (r) => r.projected_spi.toFixed(2) },
    { key: "emv", header: "EMV Residual", render: (r) => formatUsd(r.residual_risk_emv) },
  ];

  const allocCols: ColumnDef<ResourceOptimizationOut["allocations"][number]>[] = [
    { key: "id", header: "Proyecto", render: (r) => <strong>{r.project_id} — {r.project_name}</strong> },
    { key: "now", header: "SPI Actual", render: (r) => r.current_spi.toFixed(2) },
    { key: "alloc", header: "Presupuesto Asignado", render: (r) => <strong>{formatUsd(r.allocated_budget)}</strong> },
    { key: "after", header: "SPI Esperado", render: (r) => r.expected_spi_after.toFixed(2) },
    { key: "prio", header: "Score Prioridad", render: (r) => r.priority_score.toFixed(2) },
  ];

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 18, flexWrap: "wrap", gap: 12 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 22 }}>Simulación Científica, Optimización & AI Copilot (R6)</h1>
          <p style={{ margin: "4px 0 0", fontSize: 13, color: "var(--text-muted)" }}>
            Monte Carlo estocástico, análisis What-If, programación lineal (SciPy) y asistente analítico en lenguaje natural
          </p>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <button className={`btn ${tab === "simulation" ? "btn-primary" : ""}`} onClick={() => setTab("simulation")}>
            Monte Carlo & What-If
          </button>
          <button className={`btn ${tab === "optimization" ? "btn-primary" : ""}`} onClick={() => setTab("optimization")}>
            Optimización de Recursos
          </button>
          <button className={`btn ${tab === "copilot" ? "btn-primary" : ""}`} onClick={() => setTab("copilot")}>
            <Bot size={14} /> AI Copilot
          </button>
        </div>
      </div>

      {error && <div className="card" style={{ color: "var(--danger)", marginBottom: 14 }}>{error}</div>}

      {tab === "simulation" && (
        <div>
          <div className="card" style={{ marginBottom: 20 }}>
            <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
              <select className="select" style={{ maxWidth: 280 }} value={projectId} onChange={(e) => setProjectId(e.target.value)}>
                <option value="">Todo el Portafolio</option>
                {projects.map((p) => (
                  <option key={p.project_id} value={p.project_id}>{p.project_id} — {p.project_name}</option>
                ))}
              </select>
              <select className="select" style={{ maxWidth: 200 }} value={iterations} onChange={(e) => setIterations(Number(e.target.value))}>
                <option value={1000}>1,000 simulaciones</option>
                <option value={2000}>2,000 simulaciones</option>
                <option value={5000}>5,000 simulaciones</option>
              </select>
            </div>
          </div>

          {mc && (
            <>
              <div className="kpi-grid">
                <KpiCard label="Presupuesto Base" value={formatUsd(mc.baseline_budget)} />
                <KpiCard label="P50 (Mediana)" value={formatUsd(mc.p50)} />
                <KpiCard label="P80 (Contingencia)" value={formatUsd(mc.p80)} />
                <KpiCard label="P90 (Escenario Conservador)" value={formatUsd(mc.p90)} />
                <KpiCard label="Prob. Sobrecosto" value={`${mc.prob_over_budget_pct}%`} />
              </div>

              <div className="card" style={{ marginBottom: 20 }}>
                <h3 className="card-title">Distribución Estocástica Monte Carlo ({mc.iterations.toLocaleString()} corridas)</h3>
                <div style={{ width: "100%", height: 260 }}>
                  <ResponsiveContainer>
                    <BarChart data={mc.histogram}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="bin_label" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Bar dataKey="frequency" name="Frecuencia" fill="#2563eb" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </>
          )}

          <div className="card">
            <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <Sliders size={16} /> Simulador What-If & Escenarios (D32 / D33)
            </h3>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 16, marginBottom: 16 }}>
              <label style={{ fontSize: 13 }}>
                Choque de Costo (%): <strong>{costShock}%</strong>
                <input type="range" min={-20} max={35} value={costShock} onChange={(e) => setCostShock(Number(e.target.value))} style={{ width: "100%" }} />
              </label>
              <label style={{ fontSize: 13 }}>
                Aceleración Cronograma (%): <strong>{schedAccel}%</strong>
                <input type="range" min={-15} max={25} value={schedAccel} onChange={(e) => setSchedAccel(Number(e.target.value))} style={{ width: "100%" }} />
              </label>
              <label style={{ fontSize: 13 }}>
                Mitigación de Riesgos (%): <strong>{riskMit}%</strong>
                <input type="range" min={0} max={85} value={riskMit} onChange={(e) => setRiskMit(Number(e.target.value))} style={{ width: "100%" }} />
              </label>
            </div>
            {scenarios && <DataTable rows={scenarios.scenarios} columns={scenarioCols} keyExtractor={(r) => r.scenario} />}
          </div>
        </div>
      )}

      {tab === "optimization" && (
        <div>
          <form className="card" onSubmit={runOptimizer} style={{ marginBottom: 20, display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }}>
            <label style={{ fontSize: 13, fontWeight: 600 }}>Fondo de Contingencia Disponible ($USD):</label>
            <input
              className="input"
              type="number"
              min={1000}
              step={10000}
              style={{ maxWidth: 220 }}
              value={extraBudget}
              onChange={(e) => setExtraBudget(Number(e.target.value))}
            />
            <button className="btn btn-primary" type="submit">Optimizar Asignación (SciPy)</button>
            {opt && <StatusBadge value={opt.status === "OPTIMAL" ? "SUCCESS" : "AT RISK"} />}
          </form>

          {opt && (
            <>
              <div className="card" style={{ marginBottom: 20 }}>
                <h3 className="card-title">Asignación Óptima por Proyecto (Total asignado: {formatUsd(opt.total_allocated)})</h3>
                <div style={{ width: "100%", height: 260 }}>
                  <ResponsiveContainer>
                    <BarChart data={opt.allocations}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="project_id" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip formatter={(val) => formatUsd(Number(val ?? 0))} />
                      <Legend />
                      <Bar dataKey="allocated_budget" name="Asignación Recomendada ($USD)" fill="#16a34a" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="card">
                <DataTable rows={opt.allocations} columns={allocCols} keyExtractor={(r) => r.project_id} />
              </div>
            </>
          )}
        </div>
      )}

      {tab === "copilot" && (
        <div className="card">
          <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Sparkles size={16} color="#2563eb" /> Prometheus AI Copilot (Consultas sobre el Data Warehouse)
          </h3>

          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 16 }}>
            {(copilot?.suggested_questions || []).map((q) => (
              <button key={q} className="btn" onClick={() => askCopilot(q)} disabled={asking}>
                {q}
              </button>
            ))}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              askCopilot(question);
            }}
            style={{ display: "flex", gap: 10, marginBottom: 18 }}
          >
            <input
              className="input"
              placeholder="Pregunta sobre costos, retrasos, equipos SCADA o riesgos..."
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
            />
            <button className="btn btn-primary" type="submit" disabled={asking}>
              <Send size={14} /> {asking ? "Analizando..." : "Consultar"}
            </button>
          </form>

          {copilot && (
            <div style={{ background: "var(--surface-muted)", padding: 16, borderRadius: 10, border: "1px solid var(--border)" }}>
              <div style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 6 }}>
                Intención detectada: <strong>{copilot.intent}</strong>
              </div>
              <div style={{ fontSize: 15, lineHeight: 1.55, marginBottom: 14 }}>{copilot.answer}</div>
              {copilot.citations.length > 0 && (
                <details>
                  <summary style={{ cursor: "pointer", fontSize: 12, color: "var(--primary)", fontWeight: 600 }}>
                    Ver evidencia del Data Warehouse ({copilot.citations.length} registros)
                  </summary>
                  <pre style={{ background: "#0f172a", color: "#e2e8f0", padding: 12, borderRadius: 8, overflowX: "auto", fontSize: 12, marginTop: 8 }}>
                    {JSON.stringify(copilot.citations, null, 2)}
                  </pre>
                </details>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
export default AdvancedAnalyticsPage;

