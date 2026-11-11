from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session


def load_project_features(db: Session) -> pd.DataFrame:
    """D18: Extrae features consolidados por proyecto desde curated.mart_project_performance."""
    rows = db.execute(
        text("""
            SELECT
                project_key, project_id, project_name, project_type, status,
                budget::float AS budget,
                total_planned_cost::float AS total_planned_cost,
                total_actual_cost::float AS total_actual_cost,
                total_cost_variance::float AS total_cost_variance,
                avg_spi::float AS avg_spi,
                COALESCE(cpi, 1.0)::float AS cpi,
                COALESCE(latest_actual_progress, 0)::float AS latest_actual_progress,
                COALESCE(latest_planned_progress, 0)::float AS latest_planned_progress,
                risk_count::int AS risk_count,
                COALESCE(avg_risk_score, 0)::float AS avg_risk_score
            FROM curated.mart_project_performance
            ORDER BY project_key ASC
        """)
    ).mappings().all()
    return pd.DataFrame([dict(r) for r in rows])


def load_project_cost_timeseries(db: Session, project_id: str | None = None) -> pd.DataFrame:
    """Extrae serie mensual de costos desde curated.v_cost_dashboard."""
    where = "WHERE project_id = :project_id" if project_id else ""
    params = {"project_id": project_id} if project_id else {}
    rows = db.execute(
        text(f"""
            SELECT
                project_id,
                TO_CHAR(full_date, 'YYYY-MM') AS period,
                SUM(planned_cost)::float AS planned_cost,
                SUM(actual_cost)::float AS actual_cost
            FROM curated.v_cost_dashboard
            {where}
            GROUP BY project_id, 2
            ORDER BY project_id, 2 ASC
        """),
        params,
    ).mappings().all()
    return pd.DataFrame([dict(r) for r in rows])


def load_schedule_timeseries(db: Session, project_key: int | None = None) -> pd.DataFrame:
    """Extrae serie temporal de avance físico desde curated.fact_schedule."""
    where = "WHERE fs.project_key = :project_key" if project_key is not None else ""
    params = {"project_key": project_key} if project_key is not None else {}
    rows = db.execute(
        text(f"""
            SELECT
                fs.project_key,
                dd.full_date::text AS period,
                fs.planned_progress::float AS planned_progress,
                fs.actual_progress::float AS actual_progress,
                fs.spi::float AS spi
            FROM curated.fact_schedule fs
            JOIN curated.dim_date dd ON dd.date_key = fs.date_key
            {where}
            ORDER BY fs.project_key, dd.full_date ASC
        """),
        params,
    ).mappings().all()
    return pd.DataFrame([dict(r) for r in rows])


def load_equipment_maintenance_features(db: Session) -> pd.DataFrame:
    """Extrae features de confiabilidad por equipo desde curated.v_maintenance_dashboard."""
    rows = db.execute(
        text("""
            SELECT
                equipment_id,
                equipment_name,
                equipment_type,
                equipment_status,
                COUNT(*)::int AS event_count,
                SUM(CASE WHEN LOWER(maintenance_type) LIKE '%correct%' OR LOWER(maintenance_type) LIKE '%emerg%' THEN 1 ELSE 0 END)::int AS corrective_count,
                SUM(downtime_hours)::float AS total_downtime_hours,
                SUM(maintenance_cost)::float AS total_maintenance_cost
            FROM curated.v_maintenance_dashboard
            GROUP BY equipment_id, equipment_name, equipment_type, equipment_status
            ORDER BY total_downtime_hours DESC
        """)
    ).mappings().all()
    return pd.DataFrame([dict(r) for r in rows])


def load_risk_features(db: Session) -> pd.DataFrame:
    """Extrae matriz de riesgos cuantitativos desde curated.v_risk_dashboard."""
    rows = db.execute(
        text("""
            SELECT
                risk_id, project_id, project_name, risk_name, risk_category,
                probability::float AS probability,
                severity_score::float AS severity_score,
                impact_cost::float AS impact_cost,
                impact_days::int AS impact_days,
                risk_score::float AS risk_score,
                computed_risk_level
            FROM curated.v_risk_dashboard
            ORDER BY risk_score DESC
        """)
    ).mappings().all()
    return pd.DataFrame([dict(r) for r in rows])


def load_scada_readings_features(db: Session, limit: int = 1000) -> pd.DataFrame:
    """Extrae lecturas de telemetría SCADA desde raw.scada_readings para detección de anomalías (D27)."""
    rows = db.execute(
        text("""
            SELECT
                raw_id,
                equipment_id,
                sensor_type,
                reading_value::float AS reading_value,
                unit,
                reading_timestamp::text AS reading_timestamp,
                COALESCE(quality_flag, TRUE) AS quality_flag,
                location
            FROM raw.scada_readings
            WHERE reading_value IS NOT NULL
            ORDER BY reading_timestamp DESC
            LIMIT :limit
        """),
        {"limit": limit},
    ).mappings().all()
    return pd.DataFrame([dict(r) for r in rows])


def add_month_offset(ym: str, offset: int) -> str:
    """Suma `offset` meses a un periodo 'YYYY-MM'."""
    year, month = map(int, ym.split("-"))
    total_months = (year * 12 + (month - 1)) + offset
    new_year, new_month_idx = divmod(total_months, 12)
    return f"{new_year:04d}-{new_month_idx + 1:02d}"

