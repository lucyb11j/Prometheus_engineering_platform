from typing import Any

import numpy as np
import pandas as pd
from scipy.optimize import linprog


def run_monte_carlo_cost_simulation(
    projects_df: pd.DataFrame,
    risk_df: pd.DataFrame,
    project_id: str | None = None,
    iterations: int = 2000,
    seed: int = 42,
) -> dict[str, Any]:
    """
    D31: Simulación Monte Carlo de costo final combinando incertidumbre base (triangular)
    y materialización estocástica de riesgos registrados (Bernoulli).
    """
    if projects_df.empty:
        return {
            "scope": project_id or "PORTFOLIO",
            "iterations": iterations,
            "baseline_budget": 0.0,
            "p10": 0.0,
            "p50": 0.0,
            "p80": 0.0,
            "p90": 0.0,
            "mean_cost": 0.0,
            "prob_over_budget_pct": 0.0,
            "histogram": [],
        }

    scope_df = projects_df[projects_df["project_id"] == project_id] if project_id else projects_df
    if scope_df.empty:
        raise ValueError(f"Project '{project_id}' not found")

    scope_risks = risk_df[risk_df["project_id"] == project_id] if (project_id and not risk_df.empty) else risk_df

    rng = np.random.default_rng(seed)
    total_budget = float(scope_df["budget"].astype(float).sum())
    base_actual = float(scope_df["total_actual_cost"].astype(float).sum())
    base_planned = float(scope_df["total_planned_cost"].astype(float).sum())
    remaining_base = max(total_budget - base_actual, base_planned * 0.25, 1.0)

    # Incertidumbre triangular en el costo remanente: optimista -8%, moda por CPI, pesimista +22%
    avg_cpi = float(scope_df["cpi"].astype(float).mean() or 1.0)
    mode_factor = float(np.clip(1.0 / max(avg_cpi, 0.5), 0.95, 1.35))
    simulated_base = base_actual + remaining_base * rng.triangular(0.88, mode_factor, max(mode_factor + 0.18, 1.22), size=iterations)

    risk_impact_draws = np.zeros(iterations, dtype=float)
    if not scope_risks.empty:
        for _, r in scope_risks.iterrows():
            prob = float(np.clip(r["probability"], 0.0, 1.0))
            impact = float(max(r["impact_cost"], 0.0))
            if prob > 0 and impact > 0:
                hits = rng.random(size=iterations) < prob
                risk_impact_draws += hits * impact * rng.uniform(0.8, 1.2, size=iterations)

    totals = simulated_base + risk_impact_draws
    counts, edges = np.histogram(totals, bins=12)
    histogram = [
        {
            "bin_label": f"${round((edges[i] + edges[i + 1]) / 2000)}k",
            "frequency": int(counts[i]),
            "midpoint": round(float((edges[i] + edges[i + 1]) / 2), 2),
        }
        for i in range(len(counts))
    ]

    return {
        "scope": project_id or "PORTFOLIO",
        "iterations": int(iterations),
        "baseline_budget": round(total_budget, 2),
        "p10": round(float(np.percentile(totals, 10)), 2),
        "p50": round(float(np.percentile(totals, 50)), 2),
        "p80": round(float(np.percentile(totals, 80)), 2),
        "p90": round(float(np.percentile(totals, 90)), 2),
        "mean_cost": round(float(np.mean(totals)), 2),
        "prob_over_budget_pct": round(float(np.mean(totals > total_budget) * 100.0), 1),
        "histogram": histogram,
    }


def run_scenario_and_sensitivity_analysis(
    projects_df: pd.DataFrame,
    risk_df: pd.DataFrame,
    cost_shock_pct: float = 0.0,
    schedule_acceleration_pct: float = 0.0,
    risk_mitigation_pct: float = 0.0,
) -> dict[str, Any]:
    """D32 & D33: Escenarios What-If y análisis tornado de sensibilidad del portafolio."""
    if projects_df.empty:
        return {"scenarios": [], "sensitivity": []}

    total_budget = float(projects_df["budget"].astype(float).sum())
    total_actual = float(projects_df["total_actual_cost"].astype(float).sum())
    # Costo remanente realista basado en ETC (EAC - AC) por proyecto para no colapsar a $0 cuando AC > BAC
    etc_per_proj = []
    for _, row in projects_df.iterrows():
        b = float(row.get("budget", 0) or 0)
        ac = float(row.get("total_actual_cost", 0) or 0)
        cpi = float(row.get("cpi", 1.0) or 1.0)
        prog = float(row.get("latest_actual_progress", 50.0) or 50.0)
        eac_est = max(ac, b / max(cpi, 0.25)) if b > 0 else ac
        proj_etc = max(eac_est - ac, b * max(0.0, (100.0 - prog) / 100.0) * 0.25)
        etc_per_proj.append(proj_etc)
    remaining = max(float(sum(etc_per_proj)), total_budget * 0.12)
    total_emv = float((risk_df["probability"].astype(float) * risk_df["impact_cost"].astype(float)).sum()) if not risk_df.empty else 0.0
    avg_spi = float(projects_df["avg_spi"].astype(float).mean() or 1.0)

    def _eval(name: str, c_shock: float, s_accel: float, r_mit: float) -> dict[str, Any]:
        adjusted_remaining = remaining * (1.0 + c_shock / 100.0) * (1.0 + max(s_accel, 0.0) * 0.004)
        adjusted_emv = total_emv * (1.0 - np.clip(r_mit, 0.0, 90.0) / 100.0)
        projected_total = total_actual + adjusted_remaining + adjusted_emv
        projected_spi = round(min(1.25, avg_spi * (1.0 + s_accel / 100.0)), 3)
        return {
            "scenario": name,
            "projected_total_cost": round(projected_total, 2),
            "variance_vs_budget": round(projected_total - total_budget, 2),
            "projected_spi": projected_spi,
            "residual_risk_emv": round(adjusted_emv, 2),
        }

    scenarios = [
        _eval("Optimista (-5% costo, 50% mitigación)", -5.0, 5.0, 50.0),
        _eval("Base Actual", 0.0, 0.0, 0.0),
        _eval("Estrés (+15% inflación, sin mitigación)", 15.0, -5.0, 0.0),
        _eval("Personalizado (What-If)", cost_shock_pct, schedule_acceleration_pct, risk_mitigation_pct),
    ]

    # D33: Análisis de sensibilidad (impacto +/- 15% por factor)
    base_cost = total_actual + remaining + total_emv
    sensitivity = [
        {
            "factor": "Costo Remanente (±15%)",
            "low_impact": round(base_cost - remaining * 0.15, 2),
            "high_impact": round(base_cost + remaining * 0.15, 2),
            "swing": round(remaining * 0.30, 2),
        },
        {
            "factor": "Materialización Riesgos EMV (±50%)",
            "low_impact": round(base_cost - total_emv * 0.5, 2),
            "high_impact": round(base_cost + total_emv * 0.5, 2),
            "swing": round(total_emv, 2),
        },
        {
            "factor": "Aceleración Cronograma (±10%)",
            "low_impact": round(base_cost - remaining * 0.04, 2),
            "high_impact": round(base_cost + remaining * 0.04, 2),
            "swing": round(remaining * 0.08, 2),
        },
    ]
    sensitivity.sort(key=lambda x: x["swing"], reverse=True)
    return {"scenarios": scenarios, "sensitivity": sensitivity}


def optimize_resource_allocation(
    projects_df: pd.DataFrame,
    extra_budget: float = 250000.0,
) -> dict[str, Any]:
    """
    D29 & D30: Optimización lineal (scipy.optimize.linprog) para asignar presupuesto
    de contingencia/recuperación maximizando el impacto en proyectos con menor SPI.
    """
    if projects_df.empty or extra_budget <= 0:
        return {"status": "NO_DATA", "total_allocated": 0.0, "allocations": []}

    working = projects_df.copy().reset_index(drop=True)
    n = len(working)

    # Prioridad (mayor utilidad marginal en proyectos con menor SPI y mayor presupuesto)
    spi_gap = np.maximum(1.05 - working["avg_spi"].astype(float).to_numpy(), 0.05)
    risk_weight = 1.0 + working["risk_count"].astype(float).to_numpy() * 0.15
    utility = spi_gap * risk_weight

    # linprog minimiza c^T x -> usamos -utility
    c = -utility
    A_ub = np.ones((1, n))
    b_ub = np.array([float(extra_budget)])

    # Tope individual por proyecto: hasta 45% de la bolsa o 25% de su presupuesto
    budgets = working["budget"].astype(float).to_numpy()
    upper_bounds = np.minimum(extra_budget * 0.45, np.maximum(budgets * 0.25, 25000.0))
    bounds = [(0.0, float(ub)) for ub in upper_bounds]

    res = linprog(c=c, A_ub=A_ub, b_ub=b_ub, bounds=bounds, method="highs")

    allocs = res.x if res.success else np.zeros(n)
    allocations = []
    for idx, row in working.iterrows():
        assigned = round(float(allocs[idx]), 2)
        if assigned > 0.01:
            spi_now = float(row["avg_spi"])
            expected_lift = round(min(0.18, (assigned / max(float(row["budget"]), 1.0)) * 0.8), 3)
            allocations.append(
                {
                    "project_id": str(row["project_id"]),
                    "project_name": str(row["project_name"]),
                    "current_spi": round(spi_now, 2),
                    "allocated_budget": assigned,
                    "expected_spi_after": round(min(1.15, spi_now + expected_lift), 2),
                    "priority_score": round(float(utility[idx]), 3),
                }
            )

    allocations.sort(key=lambda x: x["allocated_budget"], reverse=True)
    return {
        "status": "OPTIMAL" if res.success else "FALLBACK",
        "available_pool": round(float(extra_budget), 2),
        "total_allocated": round(sum(a["allocated_budget"] for a in allocations), 2),
        "allocations": allocations,
    }

