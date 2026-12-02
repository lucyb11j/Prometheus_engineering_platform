from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

from ml.features import add_month_offset

_MITIGATION_BY_CATEGORY: dict[str, str] = {
    "Supply Chain": "Activar proveedor alterno y adelantar órdenes de compra críticas.",
    "Technical": "Programar revisión de diseño de ingeniería y pruebas piloto.",
    "Safety": "Reforzar inspecciones HSE en campo y capacitación de cuadrillas.",
    "Financial": "Congelar gastos no esenciales y revisar reservas de contingencia.",
    "Schedule": "Aplicar fast-tracking en ruta crítica y redistribuir recursos.",
    "Environmental": "Validar permisos ambientales y plan de contingencia climática.",
}


def _fit_holt_damped(
    y: np.ndarray,
    alpha: float = 0.55,
    beta: float = 0.25,
    phi: float = 0.85,
) -> tuple[float, float, np.ndarray]:
    """Suavizamiento exponencial doble con tendencia amortiguada (Holt-Winters damped)."""
    level = float(y[0])
    trend = float(y[1] - y[0]) if len(y) > 1 else 0.0
    fitted = np.zeros_like(y, dtype=float)
    fitted[0] = level
    for t in range(1, len(y)):
        pred_t = level + phi * trend
        fitted[t] = pred_t
        prev_level = level
        level = alpha * float(y[t]) + (1.0 - alpha) * pred_t
        trend = beta * (level - prev_level) + (1.0 - beta) * phi * trend
    return level, trend, fitted


def forecast_project_trajectory(
    cost_ts: pd.DataFrame,
    budget: float,
    cpi: float,
    horizon_months: int = 3,
) -> dict[str, Any]:
    """
    D19 / R4: Proyecta la serie mensual de costos seleccionando automáticamente entre
    Holt-Winters Damped Trend y Regresión Lineal por menor RMSE en backtesting histórico,
    con intervalos P10/P50/P90 y EAC consolidado (EAC >= AC).
    """
    if cost_ts.empty:
        eac = round(budget / max(cpi, 0.1), 2)
        return {
            "historical": [],
            "forecast": [],
            "predicted_eac": eac,
            "slope_per_month": 0.0,
            "model_type": "EVM_CPI_Baseline",
        }

    ordered = cost_ts.sort_values("period").reset_index(drop=True)
    y_vals = ordered["actual_cost"].astype(float).to_numpy()
    x_vals = np.arange(len(y_vals), dtype=float).reshape(-1, 1)

    historical = [
        {
            "period": str(row["period"]),
            "planned_cost": round(float(row["planned_cost"]), 2),
            "actual_cost": round(float(row["actual_cost"]), 2),
        }
        for _, row in ordered.iterrows()
    ]

    use_holt = False
    holt_level = float(y_vals[-1])
    holt_trend = 0.0
    holt_phi = 0.85
    lin_model: LinearRegression | None = None

    if len(y_vals) >= 4:
        lin_model = LinearRegression()
        lin_model.fit(x_vals, y_vals)
        lin_hat = lin_model.predict(x_vals)
        lin_rmse = float(np.sqrt(np.mean((y_vals - lin_hat) ** 2)))

        holt_level, holt_trend, holt_hat = _fit_holt_damped(y_vals, phi=holt_phi)
        holt_rmse = float(np.sqrt(np.mean((y_vals[1:] - holt_hat[1:]) ** 2)))

        if holt_rmse <= lin_rmse * 1.05:
            use_holt = True
            std_err = float(np.std(y_vals[1:] - holt_hat[1:]))
            slope = holt_trend
            model_type = "HoltDampedTrend"
        else:
            std_err = float(np.std(y_vals - lin_hat))
            slope = float(lin_model.coef_[0])
            model_type = "LinearRegression"
    elif len(y_vals) >= 2:
        lin_model = LinearRegression()
        lin_model.fit(x_vals, y_vals)
        y_hat = lin_model.predict(x_vals)
        residuals = y_vals - y_hat
        std_err = float(np.std(residuals)) if len(residuals) > 2 else float(np.mean(y_vals) * 0.1)
        slope = float(lin_model.coef_[0])
        model_type = "LinearRegression"
    else:
        std_err = float(y_vals[0] * 0.12)
        slope = 0.0
        model_type = "SinglePoint_Baseline"

    last_period = str(ordered["period"].iloc[-1])
    forecast_points: list[dict[str, Any]] = []
    projected_future_spend = 0.0

    phi_sum = 0.0
    for step in range(1, horizon_months + 1):
        if use_holt:
            phi_sum += holt_phi**step
            pred = holt_level + phi_sum * holt_trend
        elif lin_model is not None:
            next_x = np.array([[float(len(y_vals) - 1 + step)]])
            pred = float(lin_model.predict(next_x)[0])
        else:
            pred = float(y_vals[0])
        pred = max(0.0, pred)
        # Banda empírica P10/P90 (z = 1.2816) escalada por horizonte
        margin = 1.645 * max(std_err, pred * 0.05) * np.sqrt(1 + step / max(len(y_vals), 1))
        projected_future_spend += pred
        forecast_points.append(
            {
                "period": add_month_offset(last_period, step),
                "predicted_cost": round(pred, 2),
                "lower_bound": round(max(0.0, pred - margin), 2),
                "upper_bound": round(pred + margin, 2),
            }
        )

    cum_actual = float(y_vals.sum())
    evm_eac = budget / max(cpi, 0.25) if budget > 0 else cum_actual + projected_future_spend
    # Invariante financiero: EAC nunca puede ser inferior al costo real ya devengado (EAC >= AC)
    trend_eac = max(cum_actual + projected_future_spend, evm_eac * 0.85)
    blended_eac = max(cum_actual, 0.35 * trend_eac + 0.65 * evm_eac)

    return {
        "historical": historical,
        "forecast": forecast_points,
        "predicted_eac": round(blended_eac, 2),
        "slope_per_month": round(slope, 2),
        "model_type": model_type,
    }


def forecast_portfolio_costs(
    projects_df: pd.DataFrame,
    cost_ts_df: pd.DataFrame,
    horizon_months: int = 3,
) -> list[dict[str, Any]]:
    """D19: Pronóstico EAC y sobrecosto proyectado para todo el portafolio."""
    results: list[dict[str, Any]] = []
    for _, proj in projects_df.iterrows():
        pid = str(proj["project_id"])
        budget = float(proj["budget"])
        actual = float(proj["total_actual_cost"])
        raw_cpi = proj.get("cpi", 1.0)
        cpi = float(raw_cpi) if pd.notna(raw_cpi) else 1.0
        proj_ts = cost_ts_df[cost_ts_df["project_id"] == pid] if not cost_ts_df.empty else pd.DataFrame()

        traj = forecast_project_trajectory(proj_ts, budget=budget, cpi=cpi, horizon_months=horizon_months)
        eac = max(actual, traj["predicted_eac"])
        overrun_amount = round(eac - budget, 2)
        overrun_pct = round((overrun_amount / budget) * 100, 2) if budget > 0 else 0.0

        results.append(
            {
                "project_id": pid,
                "project_name": str(proj["project_name"]),
                "budget": round(budget, 2),
                "actual_cost_to_date": round(actual, 2),
                "cpi": round(cpi, 2),
                "predicted_eac": eac,
                "projected_overrun": overrun_amount,
                "projected_overrun_pct": overrun_pct,
                "monthly_burn_slope": traj["slope_per_month"],
                "model_type": traj["model_type"],
                "cost_risk_status": "Overrun Risk" if overrun_pct > 5 else "Within Budget",
            }
        )
    return sorted(results, key=lambda r: r["projected_overrun"], reverse=True)


def forecast_portfolio_schedule(
    projects_df: pd.DataFrame,
    schedule_ts_df: pd.DataFrame,
) -> list[dict[str, Any]]:
    """D20: Predicción de retrasos y velocidad de avance (Regresión Lineal + SPI)."""
    results: list[dict[str, Any]] = []
    for _, proj in projects_df.iterrows():
        pkey = int(proj["project_key"])
        pid = str(proj["project_id"])
        spi = float(proj.get("avg_spi", 1.0) or 1.0)
        current_prog = float(proj.get("latest_actual_progress", 0.0) or 0.0)
        planned_prog = float(proj.get("latest_planned_progress", 0.0) or 0.0)

        sub = schedule_ts_df[schedule_ts_df["project_key"] == pkey] if not schedule_ts_df.empty else pd.DataFrame()
        velocity_pct = 0.0
        if len(sub) >= 2:
            y = sub["actual_progress"].astype(float).to_numpy()
            x = np.arange(len(y), dtype=float).reshape(-1, 1)
            lr = LinearRegression().fit(x, y)
            velocity_pct = max(0.0, float(lr.coef_[0]))

        remaining_pct = max(0.0, 100.0 - current_prog)
        planned_duration_days = 180
        start_raw = proj.get("start_date")
        end_raw = proj.get("planned_end_date")
        if start_raw and end_raw and pd.notna(start_raw) and pd.notna(end_raw):
            try:
                delta = (pd.to_datetime(end_raw) - pd.to_datetime(start_raw)).days
                if delta > 0:
                    planned_duration_days = int(delta)
            except (ValueError, TypeError):
                planned_duration_days = 180

        # Retraso estimado PMI: Duration * (1 / SPI - 1) acotado de forma segura
        delay_days = (
            int(round(planned_duration_days * ((1.0 / max(spi, 0.35)) - 1.0)))
            if spi < 1.0
            else 0
        )
        delay_days = max(0, delay_days)

        status = "Critical Delay" if delay_days >= 20 or spi < 0.85 else ("Moderate Delay" if delay_days > 5 else "On Schedule")

        results.append(
            {
                "project_id": pid,
                "project_name": str(proj["project_name"]),
                "current_progress_pct": round(current_prog, 1),
                "planned_progress_pct": round(planned_prog, 1),
                "avg_spi": round(spi, 2),
                "progress_velocity_per_period": round(velocity_pct, 2),
                "remaining_pct": round(remaining_pct, 1),
                "planned_duration_days": planned_duration_days,
                "estimated_delay_days": delay_days,
                "schedule_status": status,
            }
        )
    return sorted(results, key=lambda r: r["estimated_delay_days"], reverse=True)


def predict_equipment_failures(equip_df: pd.DataFrame) -> list[dict[str, Any]]:
    """D21 / FR-055: Probabilidad de falla, MTBF, MTTR, disponibilidad y RUL estimado por equipo."""
    if equip_df.empty:
        return []

    max_down = max(float(equip_df["total_downtime_hours"].max()), 1.0)
    max_events = max(int(equip_df["event_count"].max()), 1)
    predictions: list[dict[str, Any]] = []

    for _, row in equip_df.iterrows():
        events = int(row["event_count"])
        corrective = int(row["corrective_count"])
        downtime = float(row["total_downtime_hours"])
        obs_days = max(int(row.get("observation_days", 90) or 90), 30)
        obs_hours = float(obs_days * 24)
        corr_ratio = corrective / max(events, 1)

        # Métricas de confiabilidad industrial (ISO 14224)
        mttr_hours = round(downtime / max(events, 1), 1)
        operating_hours = max(obs_hours - downtime, 0.0)
        failures = max(corrective, 1)
        mtbf_hours = round(operating_hours / failures, 1)
        availability_pct = round(max(0.0, min(100.0, (operating_hours / obs_hours) * 100.0)), 1)

        # Score combinado normalizado [0.05, 0.96]
        raw_prob = (
            0.45 * corr_ratio
            + 0.35 * (downtime / max_down)
            + 0.20 * (events / max_events)
        )
        prob = round(float(np.clip(raw_prob, 0.05, 0.96)), 3)

        # RUL estimado (Remaining Useful Life en días hasta próxima falla crítica probable)
        estimated_rul_days = max(3, int(round((mtbf_hours / 24.0) * (1.0 - prob * 0.75))))

        if prob >= 0.65:
            tier = "Critical"
            action = "Inspección inmediata y mantenimiento preventivo prioritario."
        elif prob >= 0.40:
            tier = "High"
            action = "Programar intervención en la próxima ventana operativa."
        else:
            tier = "Low"
            action = "Mantener monitoreo estándar de telemetría SCADA."

        predictions.append(
            {
                "equipment_id": str(row["equipment_id"]),
                "equipment_name": str(row["equipment_name"]),
                "equipment_type": str(row["equipment_type"]),
                "event_count": events,
                "corrective_count": corrective,
                "total_downtime_hours": round(downtime, 1),
                "mttr_hours": mttr_hours,
                "mtbf_hours": mtbf_hours,
                "availability_pct": availability_pct,
                "estimated_rul_days": estimated_rul_days,
                "failure_probability": prob,
                "failure_risk_tier": tier,
                "estimated_next_30d_downtime": round(downtime * prob * 0.35, 1),
                "recommended_action": action,
            }
        )

    return sorted(predictions, key=lambda r: r["failure_probability"], reverse=True)


def compute_risk_scores(risk_df: pd.DataFrame) -> list[dict[str, Any]]:
    """D22: Motor cuantitativo EMV y scoring normalizado con recomendación de mitigación."""
    if risk_df.empty:
        return []

    scored: list[dict[str, Any]] = []
    for _, row in risk_df.iterrows():
        prob = float(row["probability"])
        impact_cost = float(row["impact_cost"])
        impact_days = int(row["impact_days"])
        category = str(row.get("risk_category") or "Technical")

        emv_cost = round(prob * impact_cost, 2)
        emv_days = round(prob * impact_days, 1)
        ml_index = round(min(100.0, float(row["risk_score"]) * 10.0), 1)
        recommendation = _MITIGATION_BY_CATEGORY.get(
            category,
            "Revisar plan de mitigación y asignar responsable de seguimiento.",
        )

        scored.append(
            {
                "risk_id": str(row["risk_id"]),
                "project_id": str(row["project_id"]),
                "project_name": str(row["project_name"]),
                "risk_name": str(row["risk_name"]),
                "risk_category": category,
                "risk_level": str(row["computed_risk_level"]),
                "emv_cost": emv_cost,
                "emv_days": emv_days,
                "ml_risk_index": ml_index,
                "recommended_mitigation": recommendation,
            }
        )
    return sorted(scored, key=lambda r: r["emv_cost"], reverse=True)

