from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from ml.anomaly import detect_scada_anomalies
from ml.features import (
    load_equipment_maintenance_features,
    load_project_cost_timeseries,
    load_project_features,
    load_risk_features,
    load_scada_readings_features,
)
from ml.forecasting import (
    compute_risk_scores,
    forecast_portfolio_costs,
    predict_equipment_failures,
)

SUGGESTED_QUESTIONS = [
    "¿Qué proyectos están sobre presupuesto o en riesgo de sobrecosto?",
    "¿Cuáles son los proyectos con mayor retraso en cronograma?",
    "¿Qué equipos tienen mayor probabilidad de falla o anomalías SCADA?",
    "Muéstrame los riesgos operativos más críticos y su mitigación",
    "Dame un resumen ejecutivo del portafolio",
]


def answer_copilot_question(db: Session, question: str) -> dict[str, Any]:
    """
    Motor conversacional basado en datos reales del Data Warehouse (29_AI_Copilot_Architecture).
    """
    q = question.strip().lower()
    projects_df = load_project_features(db)

    if any(k in q for k in ("equip", "falla", "scada", "manten", "sensor", "anomal", "machine")):
        equip_df = load_equipment_maintenance_features(db)
        preds = predict_equipment_failures(equip_df)[:5]
        scada_df = load_scada_readings_features(db, limit=400)
        anomalies = detect_scada_anomalies(scada_df, limit=3)

        if not preds:
            return {
                "intent": "equipment_health",
                "answer": "No hay registros suficientes de mantenimiento de equipos en este momento.",
                "citations": [],
                "suggested_questions": SUGGESTED_QUESTIONS,
            }

        top = preds[0]
        answer = (
            f"El equipo con mayor probabilidad de falla es **{top['equipment_name']}** ({top['equipment_type']}) "
            f"con **{top['failure_probability']*100:.1f}%** de riesgo ({top['failure_risk_tier']}), "
            f"acumulando {top['corrective_count']} mantenimientos correctivos y {top['total_downtime_hours']}h de inactividad. "
            f"Además se detectaron {len(anomalies)} anomalías recientes en telemetría SCADA. "
            f"Acción recomendada: {top['recommended_action']}"
        )
        return {
            "intent": "equipment_health",
            "answer": answer,
            "citations": preds,
            "suggested_questions": SUGGESTED_QUESTIONS,
        }

    if any(k in q for k in ("riesg", "risk", "mitig", "emv", "alerta")):
        risk_df = load_risk_features(db)
        scored = compute_risk_scores(risk_df)[:5]
        if not scored:
            return {
                "intent": "risk_monitoring",
                "answer": "No se encontraron riesgos activos registrados en el portafolio.",
                "citations": [],
                "suggested_questions": SUGGESTED_QUESTIONS,
            }
        total_emv = sum(r["emv_cost"] for r in scored)
        top = scored[0]
        answer = (
            f"El riesgo de mayor exposición financiera (EMV) es **{top['risk_name']}** en **{top['project_name']}** "
            f"(nivel {top['risk_level']}, EMV de **${top['emv_cost']:,.0f}** e impacto potencial de {top['emv_days']} días). "
            f"Los 5 riesgos principales suman una exposición de **${total_emv:,.0f}**. "
            f"Mitigación sugerida: {top['recommended_mitigation']}"
        )
        return {
            "intent": "risk_monitoring",
            "answer": answer,
            "citations": scored,
            "suggested_questions": SUGGESTED_QUESTIONS,
        }

    if any(k in q for k in ("retras", "atras", "delay", "cronograma", "schedule", "spi", "plazo")):
        delayed = projects_df.sort_values("avg_spi", ascending=True).head(5).to_dict(orient="records")
        if not delayed:
            return {
                "intent": "schedule_status",
                "answer": "No hay proyectos cargados para evaluar el cronograma.",
                "citations": [],
                "suggested_questions": SUGGESTED_QUESTIONS,
            }
        worst = delayed[0]
        at_risk = sum(1 for r in projects_df.to_dict(orient="records") if float(r["avg_spi"]) < 0.95)
        answer = (
            f"Hay **{at_risk} proyectos** con SPI por debajo de 0.95. El caso más crítico es **{worst['project_name']}** "
            f"({worst['project_id']}) con **SPI {float(worst['avg_spi']):.2f}** y avance real de {float(worst['latest_actual_progress']):.1f}% "
            f"(vs {float(worst['latest_planned_progress']):.1f}% planificado)."
        )
        return {
            "intent": "schedule_status",
            "answer": answer,
            "citations": delayed,
            "suggested_questions": SUGGESTED_QUESTIONS,
        }

    if any(k in q for k in ("costo", "presupuesto", "sobrecosto", "budget", "eac", "cost", "overrun", "finanz")):
        cost_ts_df = load_project_cost_timeseries(db)
        forecasts = forecast_portfolio_costs(projects_df, cost_ts_df, horizon_months=3)[:5]
        if not forecasts:
            return {
                "intent": "cost_forecast",
                "answer": "No hay datos financieros disponibles en el almacén curado.",
                "citations": [],
                "suggested_questions": SUGGESTED_QUESTIONS,
            }
        top = forecasts[0]
        overrun_cnt = sum(1 for f in forecasts if f["projected_overrun"] > 0)
        answer = (
            f"Se identificaron **{overrun_cnt} proyectos** del top 5 con proyección de sobrecosto. "
            f"El mayor desvío proyectado corresponde a **{top['project_name']}** ({top['project_id']}) con un EAC estimado de "
            f"**${top['predicted_eac']:,.0f}** frente a un presupuesto de **${top['budget']:,.0f}** "
            f"(variación de **${top['projected_overrun']:,.0f}** / {top['projected_overrun_pct']}%, CPI {top['cpi']:.2f})."
        )
        return {
            "intent": "cost_forecast",
            "answer": answer,
            "citations": forecasts,
            "suggested_questions": SUGGESTED_QUESTIONS,
        }

    # Resumen ejecutivo general por defecto
    total_projects = len(projects_df)
    total_budget = float(projects_df["budget"].sum()) if not projects_df.empty else 0.0
    total_actual = float(projects_df["total_actual_cost"].sum()) if not projects_df.empty else 0.0
    avg_spi = float(projects_df["avg_spi"].mean()) if not projects_df.empty else 1.0
    return {
        "intent": "executive_summary",
        "answer": (
            f"El portafolio actual consta de **{total_projects} proyectos** con un presupuesto consolidado de "
            f"**${total_budget:,.0f}**, costo real devengado de **${total_actual:,.0f}** y un **SPI promedio de {avg_spi:.2f}**. "
            "Puedes preguntarme específicamente por sobrecostos, retrasos, equipos SCADA o riesgos críticos."
        ),
        "citations": projects_df.head(5).to_dict(orient="records"),
        "suggested_questions": SUGGESTED_QUESTIONS,
    }

