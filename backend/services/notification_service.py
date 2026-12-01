"""
Servicio de Alertas Push y Notificaciones Webhook (FR-060).
Evalúa transgresiones de umbrales EVM (SPI/CPI < 0.85) y alertas críticas SCADA,
persiste en app.alert_notifications y despacha por Webhook HTTP (Slack/Teams/Custom)
cuando ALERT_WEBHOOK_URL está configurado.
"""

import logging
from typing import Any

import requests
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.core.config import settings
from backend.models.platform_models import AlertNotification

logger = logging.getLogger("prometheus.alerts")


def _dispatch_webhook(title: str, message: str, severity: str, category: str, entity_id: str) -> str:
    webhook_url = settings.ALERT_WEBHOOK_URL
    if not webhook_url:
        return "STORED"
    payload = {
        "text": f"[{severity.upper()}][{category}] {title} ({entity_id}) — {message}",
        "severity": severity,
        "category": category,
        "entity_id": entity_id,
        "title": title,
        "message": message,
    }
    try:
        resp = requests.post(webhook_url, json=payload, timeout=5)
        return "SENT" if 200 <= resp.status_code < 300 else f"HTTP_{resp.status_code}"
    except requests.RequestException as exc:
        logger.warning("Webhook delivery failed for %s: %s", entity_id, exc)
        return "FAILED"


def evaluate_and_dispatch_alerts(db: Session, spi_threshold: float = 0.85, cpi_threshold: float = 0.85) -> dict[str, Any]:
    """Evalúa umbrales EVM y SCADA críticos y dispara notificaciones auditadas."""
    created: list[dict[str, Any]] = []

    critical_projects = db.execute(
        text("""
            SELECT project_id, project_name, avg_spi::float AS spi, cpi::float AS cpi, performance_status
            FROM curated.v_project_dashboard
            WHERE avg_spi < :spi_thr OR cpi < :cpi_thr
            ORDER BY LEAST(avg_spi, cpi) ASC
        """),
        {"spi_thr": spi_threshold, "cpi_thr": cpi_threshold},
    ).mappings().all()

    channel = "webhook" if settings.ALERT_WEBHOOK_URL else "in_app"
    for p in critical_projects:
        title = f"Desviación crítica EVM en {p['project_name']}"
        msg = f"SPI={p['spi']:.2f} (umbral {spi_threshold}), CPI={p['cpi']:.2f} (umbral {cpi_threshold}), Estado={p['performance_status']}."
        status_str = _dispatch_webhook(title, msg, "Critical", "EVM", str(p["project_id"]))
        rec = AlertNotification(
            channel=channel,
            category="EVM",
            severity="Critical",
            entity_id=str(p["project_id"]),
            title=title,
            message=msg,
            delivery_status=status_str,
        )
        db.add(rec)
        created.append({"entity_id": p["project_id"], "category": "EVM", "severity": "Critical", "delivery_status": status_str, "title": title})

    scada_critical = db.execute(
        text("""
            SELECT alert_id, equipment_id, equipment_name, sensor_type, current_value::float, threshold::float, severity
            FROM curated.v_scada_alerts
            WHERE LOWER(severity) = 'critical'
            ORDER BY alert_timestamp DESC
            LIMIT 5
        """)
    ).mappings().all()

    for a in scada_critical:
        title = f"Alerta SCADA crítica en {a['equipment_name']} ({a['sensor_type']})"
        msg = f"Lectura {a['current_value']} superó umbral {a['threshold']} (ID {a['alert_id']})."
        status_str = _dispatch_webhook(title, msg, "Critical", "SCADA", str(a["equipment_id"]))
        rec = AlertNotification(
            channel=channel,
            category="SCADA",
            severity="Critical",
            entity_id=str(a["equipment_id"]),
            title=title,
            message=msg,
            delivery_status=status_str,
        )
        db.add(rec)
        created.append({"entity_id": a["equipment_id"], "category": "SCADA", "severity": "Critical", "delivery_status": status_str, "title": title})

    db.commit()
    return {
        "channel": channel,
        "webhook_configured": bool(settings.ALERT_WEBHOOK_URL),
        "dispatched_count": len(created),
        "alerts": created,
    }


def list_alert_notifications(db: Session, limit: int = 50) -> list[dict[str, Any]]:
    rows = (
        db.query(AlertNotification)
        .order_by(AlertNotification.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "notification_id": r.notification_id,
            "channel": r.channel,
            "category": r.category,
            "severity": r.severity,
            "entity_id": r.entity_id,
            "title": r.title,
            "message": r.message,
            "delivery_status": r.delivery_status,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
