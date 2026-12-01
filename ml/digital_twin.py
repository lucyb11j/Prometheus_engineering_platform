from datetime import datetime, timezone
from typing import Any
import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session


def build_digital_twin_snapshot(
    db: Session,
    load_factor_pct: float = 100.0,
    ambient_temp_delta: float = 0.0,
    window_days: int = 30,
) -> dict[str, Any]:
    """
    D37–D39: Construye el estado virtual del Gemelo Digital consolidando activos,
    telemetría IoT/SCADA, alertas activas y mantenimiento dentro de una ventana temporal
    móvil (`window_days` respecto a la última fecha registrada) para evitar degradación
    acumulativa irreversible.
    """
    assets_rows = db.execute(
        text("""
            WITH latest_readings AS (
                SELECT
                    fsr.equipment_key,
                    COUNT(*)::int AS reading_count,
                    MAX(fsr.reading_timestamp)::text AS last_seen_at,
                    ROUND(AVG(CASE WHEN LOWER(ds.sensor_type) LIKE '%temp%' THEN fsr.reading_value END)::numeric, 2)::float AS avg_temp,
                    ROUND(AVG(CASE WHEN LOWER(ds.sensor_type) LIKE '%vib%' THEN fsr.reading_value END)::numeric, 2)::float AS avg_vibration,
                    ROUND(AVG(CASE WHEN LOWER(ds.sensor_type) LIKE '%press%' THEN fsr.reading_value END)::numeric, 2)::float AS avg_pressure
                FROM curated.fact_scada_readings fsr
                JOIN curated.dim_sensor ds ON ds.sensor_key = fsr.sensor_key
                GROUP BY fsr.equipment_key
            ),
            alert_ref AS (
                SELECT COALESCE(MAX(alert_timestamp), NOW()) AS max_ts FROM curated.v_scada_alerts
            ),
            alert_agg AS (
                SELECT
                    sa.equipment_id,
                    COUNT(*)::int AS alert_count,
                    SUM(CASE WHEN LOWER(sa.severity) IN ('critical', 'high') THEN 1 ELSE 0 END)::int AS critical_alerts
                FROM curated.v_scada_alerts sa
                CROSS JOIN alert_ref ar
                WHERE sa.alert_timestamp >= ar.max_ts - make_interval(days => :window_days)
                GROUP BY sa.equipment_id
            ),
            maint_ref AS (
                SELECT COALESCE(MAX(full_date), CURRENT_DATE) AS max_dt FROM curated.v_maintenance_dashboard
            ),
            maint_agg AS (
                SELECT
                    m.equipment_id,
                    ROUND(COALESCE(SUM(m.downtime_hours), 0)::numeric, 1)::float AS downtime_hours,
                    ROUND(COALESCE(SUM(m.maintenance_cost), 0)::numeric, 2)::float AS maintenance_cost
                FROM curated.v_maintenance_dashboard m
                CROSS JOIN maint_ref mr
                WHERE m.full_date >= mr.max_dt - make_interval(days => :window_days)
                GROUP BY m.equipment_id
            )
            SELECT
                de.equipment_key,
                de.equipment_id,
                de.equipment_name,
                de.equipment_type,
                de.manufacturer,
                de.status AS physical_status,
                COALESCE(lr.reading_count, 0) AS reading_count,
                lr.last_seen_at,
                lr.avg_temp,
                lr.avg_vibration,
                lr.avg_pressure,
                COALESCE(aa.alert_count, 0) AS alert_count,
                COALESCE(aa.critical_alerts, 0) AS critical_alerts,
                COALESCE(ma.downtime_hours, 0.0) AS downtime_hours,
                COALESCE(ma.maintenance_cost, 0.0) AS maintenance_cost
            FROM curated.dim_equipment de
            LEFT JOIN latest_readings lr ON lr.equipment_key = de.equipment_key
            LEFT JOIN alert_agg aa ON aa.equipment_id = de.equipment_id
            LEFT JOIN maint_agg ma ON ma.equipment_id = de.equipment_id
            WHERE de.is_current = TRUE
            ORDER BY COALESCE(aa.critical_alerts, 0) DESC, COALESCE(ma.downtime_hours, 0) DESC, de.equipment_id ASC
        """),
        {"window_days": window_days},
    ).mappings().all()

    site_rows = db.execute(
        text("""
            SELECT
                dl.location_id,
                dl.country,
                dl.city,
                dl.site_name,
                COUNT(DISTINCT mp.project_id)::int AS project_count,
                ROUND(COALESCE(AVG(mp.avg_spi), 1.0)::numeric, 2)::float AS avg_site_spi,
                ROUND(COALESCE(SUM(mp.budget), 0)::numeric, 2)::float AS site_budget
            FROM curated.dim_location dl
            LEFT JOIN curated.dim_project dp ON dp.location_key = dl.location_key AND dp.is_current = TRUE
            LEFT JOIN curated.mart_project_performance mp ON mp.project_key = dp.project_key
            GROUP BY dl.location_id, dl.country, dl.city, dl.site_name
            ORDER BY project_count DESC, dl.site_name ASC
        """)
    ).mappings().all()

    # Simulación de estrés por carga operativa y temperatura ambiente sobre el gemelo
    load_penalty = max(0.0, (load_factor_pct - 100.0) * 0.35)
    temp_penalty = max(0.0, ambient_temp_delta * 1.1)

    assets: list[dict[str, Any]] = []
    for row in assets_rows:
        item = dict(row)
        base_health = 96.0
        if str(item["physical_status"]).lower() in ("maintenance", "inactive", "failed", "down"):
            base_health -= 22.0
        base_health -= float(item["critical_alerts"]) * 12.0
        base_health -= float(item["alert_count"]) * 3.0
        base_health -= min(25.0, float(item["downtime_hours"]) * 0.4)
        simulated_health = max(5.0, min(100.0, round(base_health - load_penalty - temp_penalty, 1)))

        if item["avg_temp"] is not None:
            item["simulated_temp"] = round(float(item["avg_temp"]) + ambient_temp_delta + (load_factor_pct - 100.0) * 0.15, 2)
        else:
            item["simulated_temp"] = None

        item["twin_health_score"] = simulated_health
        item["twin_state"] = (
            "Critical" if simulated_health < 55 else ("Degraded" if simulated_health < 80 else "Healthy")
        )
        assets.append(item)

    sites: list[dict[str, Any]] = []
    for s in site_rows:
        site = dict(s)
        spi = float(site["avg_site_spi"] or 1.0)
        site_health = round(max(20.0, min(100.0, spi * 95.0 - load_penalty * 0.4)), 1)
        site["site_health_score"] = site_health
        site["site_status"] = "Healthy" if site_health >= 85 else ("At Risk" if site_health >= 70 else "Critical")
        sites.append(site)

    total_assets = len(assets)
    healthy_count = sum(1 for a in assets if a["twin_state"] == "Healthy")
    critical_count = sum(1 for a in assets if a["twin_state"] == "Critical")
    total_alerts = sum(int(a["alert_count"]) for a in assets)
    avg_health = round(sum(a["twin_health_score"] for a in assets) / total_assets, 1) if total_assets else 100.0

    return {
        "summary": {
            "total_assets": total_assets,
            "healthy_assets": healthy_count,
            "critical_assets": critical_count,
            "avg_twin_health": avg_health,
            "active_scada_alerts": total_alerts,
            "connected_sites": len(sites),
            "load_factor_pct": load_factor_pct,
            "ambient_temp_delta": ambient_temp_delta,
        },
        "assets": assets,
        "sites": sites,
    }


def get_asset_twin_telemetry(db: Session, equipment_id: str, limit: int = 40) -> dict[str, Any] | None:
    """D36: Serie de telemetría IoT y alertas activas para un activo físico."""
    equip = db.execute(
        text("""
            SELECT equipment_key, equipment_id, equipment_name, equipment_type, manufacturer, status
            FROM curated.dim_equipment
            WHERE equipment_id = :equipment_id AND is_current = TRUE
            LIMIT 1
        """),
        {"equipment_id": equipment_id},
    ).mappings().first()

    if equip is None:
        return None

    readings = db.execute(
        text("""
            SELECT
                fsr.reading_timestamp::text AS timestamp,
                ds.sensor_type,
                fsr.reading_value::float AS value,
                ds.unit,
                fsr.quality_flag
            FROM curated.fact_scada_readings fsr
            JOIN curated.dim_sensor ds ON ds.sensor_key = fsr.sensor_key
            WHERE fsr.equipment_key = :equipment_key
            ORDER BY fsr.reading_timestamp DESC
            LIMIT :limit
        """),
        {"equipment_key": equip["equipment_key"], "limit": limit},
    ).mappings().all()

    ordered_readings = list(reversed([dict(r) for r in readings]))
    # Pivotar por índice temporal por tipo de sensor para graficar líneas separadas
    buckets: dict[str, dict[str, Any]] = {}
    sensor_types: list[str] = []
    for r in ordered_readings:
        ts_label = str(r["timestamp"])[:16]
        stype = str(r["sensor_type"])
        if stype not in sensor_types:
            sensor_types.append(stype)
        bucket = buckets.setdefault(ts_label, {"timestamp": ts_label})
        bucket[stype] = r["value"]

    alerts = db.execute(
        text("""
            SELECT alert_id, sensor_type, alert_type, threshold::float, current_value::float, unit, severity, alert_timestamp::text
            FROM curated.v_scada_alerts
            WHERE equipment_id = :equipment_id
            ORDER BY alert_timestamp DESC
            LIMIT 15
        """),
        {"equipment_id": equipment_id},
    ).mappings().all()

    return {
        "equipment": dict(equip),
        "telemetry": ordered_readings,
        "telemetry_series": list(buckets.values()),
        "sensor_types": sensor_types,
        "alerts": [dict(a) for a in alerts],
    }


def ingest_live_iot_reading(
    db: Session,
    equipment_id: str,
    sensor_type: str,
    reading_value: float,
    unit: str = "",
) -> dict[str, Any]:
    """D35: Ingesta una lectura IoT en tiempo real al Gemelo Digital y evalúa umbral anómalo."""
    equip = db.execute(
        text("SELECT equipment_key, equipment_name FROM curated.dim_equipment WHERE equipment_id = :eid AND is_current = TRUE LIMIT 1"),
        {"eid": equipment_id},
    ).mappings().first()

    if equip is None:
        raise ValueError(f"Equipment '{equipment_id}' not found")

    now = datetime.now(timezone.utc)
    batch_id = str(uuid.uuid4())
    date_key = int(now.strftime("%Y%m%d"))

    # Asegurar date_key mínimo en dim_date si la fecha no existe aún
    db.execute(
        text("""
            INSERT INTO curated.dim_date (date_key, full_date, year, quarter, month, month_name, week, day, day_name)
            VALUES (:dk, :fd, :yr, :qt, :mo, :mn, :wk, :dy, :dn)
            ON CONFLICT (date_key) DO NOTHING
        """),
        {
            "dk": date_key,
            "fd": now.date(),
            "yr": now.year,
            "qt": (now.month - 1) // 3 + 1,
            "mo": now.month,
            "mn": now.strftime("%B"),
            "wk": int(now.strftime("%W")) + 1,
            "dy": now.day,
            "dn": now.strftime("%A"),
        },
    )

    sensor = db.execute(
        text("SELECT sensor_key, unit FROM curated.dim_sensor WHERE LOWER(sensor_type) = LOWER(:st) LIMIT 1"),
        {"st": sensor_type},
    ).mappings().first()

    if sensor is None:
        sensor_key = db.execute(
            text("INSERT INTO curated.dim_sensor (sensor_type, unit) VALUES (:st, :un) RETURNING sensor_key"),
            {"st": sensor_type, "un": unit or "unit"},
        ).scalar_one()
    else:
        sensor_key = sensor["sensor_key"]

    db.execute(
        text("""
            INSERT INTO raw.scada_readings (equipment_id, sensor_type, reading_value, unit, reading_timestamp, quality_flag, batch_id, source_system, source_endpoint)
            VALUES (:eid, :st, :val, :un, :ts, TRUE, CAST(:bid AS UUID), 'iot_twin_stream', 'api_live')
        """),
        {"eid": equipment_id, "st": sensor_type, "val": reading_value, "un": unit, "ts": now, "bid": batch_id},
    )

    db.execute(
        text("""
            INSERT INTO curated.fact_scada_readings (equipment_key, sensor_key, date_key, reading_timestamp, reading_value, quality_flag, batch_id)
            VALUES (:ek, :sk, :dk, :ts, :val, TRUE, CAST(:bid AS UUID))
        """),
        {"ek": equip["equipment_key"], "sk": sensor_key, "dk": date_key, "ts": now, "val": reading_value, "bid": batch_id},
    )

    # Detección rápida contra histórico del mismo sensor
    stats = db.execute(
        text("""
            SELECT AVG(reading_value)::float AS mean_val, STDDEV_POP(reading_value)::float AS std_val
            FROM curated.fact_scada_readings
            WHERE sensor_key = :sk
        """),
        {"sk": sensor_key},
    ).mappings().first()

    mean_val = float(stats["mean_val"] or reading_value) if stats else reading_value
    std_val = float(stats["std_val"] or 0.0) if stats else 0.0
    is_anomaly = std_val > 0 and abs(reading_value - mean_val) > 2.5 * std_val

    if is_anomaly:
        db.execute(
            text("""
                INSERT INTO raw.scada_alerts (alert_id, equipment_id, sensor_type, alert_type, threshold, current_value, unit, alert_timestamp, severity, batch_id, source_system, source_endpoint)
                VALUES (:aid, :eid, :st, 'THRESHOLD_EXCEEDED', :thr, :val, :un, :ts, 'High', CAST(:bid AS UUID), 'iot_twin_stream', 'api_live')
            """),
            {
                "aid": f"LIVE-{batch_id[:8].upper()}",
                "eid": equipment_id,
                "st": sensor_type,
                "thr": round(mean_val + 2.5 * std_val, 2),
                "val": reading_value,
                "un": unit,
                "ts": now,
                "bid": batch_id,
            },
        )

    db.commit()
    return {
        "equipment_id": equipment_id,
        "equipment_name": equip["equipment_name"],
        "sensor_type": sensor_type,
        "reading_value": reading_value,
        "timestamp": now.isoformat(),
        "anomaly_triggered": is_anomaly,
    }
