from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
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


def _build_warehouse_corpus(db: Session) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Construye un índice documental vivo desde el Data Warehouse para recuperación RAG."""
    projects_df = load_project_features(db)
    cost_ts_df = load_project_cost_timeseries(db)
    equip_df = load_equipment_maintenance_features(db)
    risk_df = load_risk_features(db)
    scada_df = load_scada_readings_features(db, limit=400)

    cost_forecasts = forecast_portfolio_costs(projects_df, cost_ts_df, horizon_months=3)
    equip_preds = predict_equipment_failures(equip_df)
    risk_scores = compute_risk_scores(risk_df)
    scada_anomalies = detect_scada_anomalies(scada_df, limit=5)

    docs: list[dict[str, Any]] = []

    for row in projects_df.to_dict(orient="records"):
        pid = str(row["project_id"])
        fc = next((c for c in cost_forecasts if c["project_id"] == pid), None)
        eac_val = fc["predicted_eac"] if fc else float(row.get("budget", 0))
        overrun = fc["projected_overrun"] if fc else 0.0
        docs.append(
            {
                "doc_id": f"project:{pid}",
                "intent": "schedule_status" if float(row.get("avg_spi", 1.0)) < 0.92 else "cost_forecast",
                "text": (
                    f"proyecto {pid} {row['project_name']} sector {row.get('project_type', '')} "
                    f"estado {row.get('status', '')} presupuesto budget {row['budget']} costo real {row['total_actual_cost']} "
                    f"eac proyectado {eac_val} sobrecosto overrun {overrun} spi cronograma retraso delay plazo {row['avg_spi']} "
                    f"cpi eficiencia costo {row.get('cpi', 1.0)} avance progreso {row.get('latest_actual_progress', 0)}%"
                ),
                "summary": (
                    f"**{row['project_name']}** ({pid}): SPI={float(row['avg_spi']):.2f}, "
                    f"CPI={float(row.get('cpi', 1.0)):.2f}, EAC=${eac_val:,.0f} (desvío ${overrun:,.0f}), "
                    f"avance {float(row.get('latest_actual_progress', 0)):.1f}%."
                ),
                "record": {**row, "predicted_eac": eac_val, "projected_overrun": overrun},
            }
        )

    for eq in equip_preds[:12]:
        docs.append(
            {
                "doc_id": f"equipment:{eq['equipment_id']}",
                "intent": "equipment_health",
                "text": (
                    f"equipo activo maquinaria scada mantenimiento sensor falla anomalia rul vida util "
                    f"{eq['equipment_id']} {eq['equipment_name']} {eq['equipment_type']} "
                    f"riesgo {eq['failure_risk_tier']} probabilidad {eq['failure_probability']} "
                    f"downtime {eq['total_downtime_hours']} rul {eq.get('estimated_rul_days', 30)} dias "
                    f"{eq['recommended_action']}"
                ),
                "summary": (
                    f"**{eq['equipment_name']}** ({eq['equipment_type']}): prob. falla "
                    f"{eq['failure_probability']*100:.1f}% ({eq['failure_risk_tier']}), "
                    f"RUL estimado {eq.get('estimated_rul_days', '-')} días, downtime {eq['total_downtime_hours']}h. "
                    f"Acción: {eq['recommended_action']}"
                ),
                "record": eq,
            }
        )

    for rk in risk_scores[:15]:
        docs.append(
            {
                "doc_id": f"risk:{rk['risk_id']}",
                "intent": "risk_monitoring",
                "text": (
                    f"riesgo risk amenaza mitigacion emv exposicion alerta contingencia "
                    f"{rk['risk_id']} {rk['risk_name']} {rk['project_name']} categoria {rk['risk_category']} "
                    f"nivel {rk['risk_level']} emv {rk['emv_cost']} dias {rk['emv_days']} {rk['recommended_mitigation']}"
                ),
                "summary": (
                    f"**{rk['risk_name']}** ({rk['project_name']}): nivel {rk['risk_level']}, "
                    f"EMV=${rk['emv_cost']:,.0f}, impacto {rk['emv_days']}d. "
                    f"Mitigación: {rk['recommended_mitigation']}"
                ),
                "record": rk,
            }
        )

    context = {
        "projects_df": projects_df,
        "cost_forecasts": cost_forecasts,
        "equip_preds": equip_preds,
        "risk_scores": risk_scores,
        "scada_anomalies": scada_anomalies,
    }
    return docs, context


def _retrieve_top_k(question: str, docs: list[dict[str, Any]], k: int = 5) -> list[dict[str, Any]]:
    """Recuperación vectorial TF-IDF (unigramas+bigramas) con similitud coseno."""
    if not docs:
        return []
    corpus = [d["text"] for d in docs]
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), lowercase=True)
    matrix = vectorizer.fit_transform(corpus + [question])
    q_vec = matrix[-1]
    doc_vecs = matrix[:-1]
    sims = cosine_similarity(q_vec, doc_vecs).flatten()

    ranked_indices = sims.argsort()[::-1][:k]
    hits: list[dict[str, Any]] = []
    for idx in ranked_indices:
        score = float(sims[idx])
        if score > 0.01:
            hit = dict(docs[int(idx)])
            hit["similarity_score"] = round(score, 4)
            hits.append(hit)
    return hits


def answer_copilot_question(db: Session, question: str) -> dict[str, Any]:
    """
    R6: Motor conversacional RAG (TF-IDF Vector Retrieval + Síntesis EVM/SCADA)
    fundamentado en datos vivos del Data Warehouse (29_AI_Copilot_Architecture).
    """
    q = question.strip().lower()
    docs, ctx = _build_warehouse_corpus(db)
    projects_df = ctx["projects_df"]
    cost_forecasts = ctx["cost_forecasts"]
    equip_preds = ctx["equip_preds"]
    risk_scores = ctx["risk_scores"]
    scada_anomalies = ctx["scada_anomalies"]

    # 1. Recuperación vectorial RAG sobre todos los hechos del Warehouse
    rag_hits = _retrieve_top_k(q, docs, k=5)

    # 2. Detección de intención primaria (combinando señales léxicas + intención dominante en top RAG)
    if any(k in q for k in ("equip", "falla", "scada", "manten", "sensor", "anomal", "machine", "rul")):
        intent = "equipment_health"
    elif any(k in q for k in ("riesg", "risk", "mitig", "emv", "alerta")):
        intent = "risk_monitoring"
    elif any(k in q for k in ("retras", "atras", "delay", "cronograma", "schedule", "spi", "plazo")):
        intent = "schedule_status"
    elif any(k in q for k in ("sobrecost", "presupuest", "cost", "eac", "cpi", "budget", "gasto")):
        intent = "cost_forecast"
    elif any(k in q for k in ("resumen", "ejecutiv", "portafolio", "summary", "general", "kpi")):
        intent = "executive_summary"
    elif rag_hits:
        intent = str(rag_hits[0]["intent"])
    else:
        intent = "executive_summary"

    # 3. Síntesis grounded con evidencia exacta del Warehouse + citas RAG con similarity_score
    if intent == "equipment_health" and equip_preds:
        top = equip_preds[0]
        citations = [
            {**e, "similarity_score": next((h["similarity_score"] for h in rag_hits if h["doc_id"] == f"equipment:{e['equipment_id']}"), 0.75)}
            for e in equip_preds[:5]
        ]
        answer = (
            f"[RAG Warehouse] El equipo con mayor riesgo operativo es **{top['equipment_name']}** ({top['equipment_type']}) "
            f"con **{top['failure_probability']*100:.1f}%** de probabilidad de falla ({top['failure_risk_tier']}), "
            f"RUL estimado de **{top.get('estimated_rul_days', '-')} días**, {top['corrective_count']} correctivos y "
            f"{top['total_downtime_hours']}h de downtime. Se detectaron {len(scada_anomalies)} anomalías SCADA recientes. "
            f"Acción recomendada: {top['recommended_action']}"
        )
        return {"intent": intent, "answer": answer, "citations": citations, "suggested_questions": SUGGESTED_QUESTIONS}

    if intent == "risk_monitoring" and risk_scores:
        top = risk_scores[0]
        total_emv = sum(r["emv_cost"] for r in risk_scores[:5])
        citations = [
            {**r, "similarity_score": next((h["similarity_score"] for h in rag_hits if h["doc_id"] == f"risk:{r['risk_id']}"), 0.75)}
            for r in risk_scores[:5]
        ]
        answer = (
            f"[RAG Warehouse] El riesgo con mayor exposición financiera (EMV) es **{top['risk_name']}** en **{top['project_name']}** "
            f"(nivel {top['risk_level']}, EMV **${top['emv_cost']:,.0f}**, impacto {top['emv_days']} días). "
            f"Los 5 riesgos principales acumulan **${total_emv:,.0f}** en exposición esperada. "
            f"Mitigación: {top['recommended_mitigation']}"
        )
        return {"intent": intent, "answer": answer, "citations": citations, "suggested_questions": SUGGESTED_QUESTIONS}

    if intent == "schedule_status" and not projects_df.empty:
        delayed = projects_df.sort_values("avg_spi", ascending=True).head(5).to_dict(orient="records")
        worst = delayed[0]
        at_risk = sum(1 for r in projects_df.to_dict(orient="records") if float(r["avg_spi"]) < 0.95)
        answer = (
            f"[RAG Warehouse] Se identificaron **{at_risk} proyectos** con atraso de cronograma (SPI < 0.95). "
            f"El caso más crítico es **{worst['project_name']}** ({worst['project_id']}) con SPI de **{float(worst['avg_spi']):.2f}** "
            f"y avance físico real de {float(worst['latest_actual_progress']):.1f}% frente a {float(worst['latest_planned_progress']):.1f}% planificado."
        )
        return {"intent": intent, "answer": answer, "citations": delayed, "suggested_questions": SUGGESTED_QUESTIONS}

    if intent == "cost_forecast" and cost_forecasts:
        top = cost_forecasts[0]
        over_count = sum(1 for f in cost_forecasts if f["projected_overrun"] > 0)
        answer = (
            f"[RAG Warehouse] Hay **{over_count} proyectos** con sobrecosto proyectado al cierre (EAC > BAC). "
            f"El desvío principal corresponde a **{top['project_name']}** ({top['project_id']}), con EAC estimado de "
            f"**${top['predicted_eac']:,.0f}** ({top['model_type']}) frente a presupuesto de **${top['budget']:,.0f}** "
            f"(+{top['projected_overrun_pct']}% / CPI {top['cpi']:.2f})."
        )
        return {"intent": intent, "answer": answer, "citations": cost_forecasts[:5], "suggested_questions": SUGGESTED_QUESTIONS}

    # Si hubo hits específicos por nombre de proyecto/equipo/riesgo en RAG, sintetizar directamente esos hechos
    if rag_hits and rag_hits[0]["similarity_score"] >= 0.18 and not any(k in q for k in ("resumen", "ejecutiv", "portafolio", "summary")):
        lines = " | ".join(h["summary"] for h in rag_hits[:3])
        citations = [{**h["record"], "similarity_score": h["similarity_score"]} for h in rag_hits[:5]]
        return {
            "intent": intent,
            "answer": f"[RAG Warehouse — Top {min(3, len(rag_hits))} hallazgos relevantes] {lines}",
            "citations": citations,
            "suggested_questions": SUGGESTED_QUESTIONS,
        }

    # Resumen ejecutivo consolidado
    total_budget = float(projects_df["budget"].sum()) if not projects_df.empty else 0.0
    total_actual = float(projects_df["total_actual_cost"].sum()) if not projects_df.empty else 0.0
    avg_spi = float(projects_df["avg_spi"].mean()) if not projects_df.empty else 1.0
    avg_cpi = float(projects_df["cpi"].mean()) if not projects_df.empty and "cpi" in projects_df.columns else 1.0
    answer = (
        f"[RAG Warehouse] El portafolio consolida **{len(projects_df)} proyectos** con presupuesto total (BAC) de **${total_budget:,.0f}**, "
        f"costo real acumulado (AC) de **${total_actual:,.0f}**, SPI promedio de **{avg_spi:.2f}** y CPI promedio de **{avg_cpi:.2f}**."
    )
    return {
        "intent": "executive_summary",
        "answer": answer,
        "citations": projects_df.head(5).to_dict(orient="records"),
        "suggested_questions": SUGGESTED_QUESTIONS,
    }
