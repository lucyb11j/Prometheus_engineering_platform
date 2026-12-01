from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session


def load_project_features(db: Session) -> pd.DataFrame:
    """D18: Extrae features consolidados por proyecto desde curated.mart_project_performance."""
    rows = db.execute(
        text("""
            SELECT
                mp.project_key, mp.project_id, mp.project_name, mp.project_type, mp.status,
                mp.budget::float AS budget,
                mp.total_planned_cost::float AS total_planned_cost,
                mp.total_actual_cost::float AS total_actual_cost,
                mp.total_cost_variance::float AS total_cost_variance,
                mp.avg_spi::float AS avg_spi,
                COALESCE(mp.cpi, 1.0)::float AS cpi,
                COALESCE(mp.latest_actual_progress, 0)::float AS latest_actual_progress,
                COALESCE(mp.latest_planned_progress, 0)::float AS latest_planned_progress,
                mp.risk_count::int AS risk_count,
                COALESCE(mp.avg_risk_score, 0)::float AS avg_risk_score,
                dp.start_date::text AS start_date,
                dp.planned_end_date::text AS planned_end_date
            FROM curated.mart_project_performance mp
            LEFT JOIN curated.dim_project dp ON dp.project_key = mp.project_key
            ORDER BY mp.project_key ASC
        """)
    ).mappings().all()
    return pd.DataFrame([dict(r) for r in rows])


def load_project_cost_timeseries(db: Session, project_id: str | None = None) -> pd.DataFrame:
    """Extrae serie mensual de costos desde curated.v_cost_dashboard (parametrizado seguro)."""
    rows = db.execute(
        text("""
            SELECT
                project_id,
                TO_CHAR(full_date, 'YYYY-MM') AS period,
                SUM(planned_cost)::float AS planned_cost,
                SUM(actual_cost)::float AS actual_cost
            FROM curated.v_cost_dashboard
            WHERE (:project_id IS NULL OR project_id = :project_id)
            GROUP BY project_id, 2
            ORDER BY project_id, 2 ASC
        """),
        {"project_id": project_id},
    ).mappings().all()
    return pd.DataFrame([dict(r) for r in rows])


def load_schedule_timeseries(db: Session, project_key: int | None = None) -> pd.DataFrame:
    """Extrae serie temporal de avance físico desde curated.fact_schedule (parametrizado seguro)."""
    rows = db.execute(
        text("""
            SELECT
                fs.project_key,
                dd.full_date::text AS period,
                fs.planned_progress::float AS planned_progress,
                fs.actual_progress::float AS actual_progress,
                fs.spi::float AS spi
            FROM curated.fact_schedule fs
            JOIN curated.dim_date dd ON dd.date_key = fs.date_key
            WHERE (:project_key IS NULL OR fs.project_key = :project_key)
            ORDER BY fs.project_key, dd.full_date ASC
        """),
        {"project_key": project_key},
    ).mappings().all()
    return pd.DataFrame([dict(r) for r in rows])


def load_equipment_maintenance_features(db: Session) -> pd.DataFrame:
    """Extrae features de confiabilidad (MTBF/MTTR/RUL) por equipo desde curated.v_maintenance_dashboard."""
    rows = db.execute(
        text("""
            WITH span AS (
                SELECT GREATEST(
                    COALESCE((MAX(full_date) - MIN(full_date))::int, 30),
                    30
                ) AS observation_days
                FROM curated.v_maintenance_dashboard
            )
            SELECT
                m.equipment_id,
                m.equipment_name,
                m.equipment_type,
                m.equipment_status,
                COUNT(*)::int AS event_count,
                SUM(CASE WHEN LOWER(m.maintenance_type) LIKE '%correct%' OR LOWER(m.maintenance_type) LIKE '%emerg%' THEN 1 ELSE 0 END)::int AS corrective_count,
                SUM(m.downtime_hours)::float AS total_downtime_hours,
                SUM(m.maintenance_cost)::float AS total_maintenance_cost,
                (SELECT observation_days FROM span)::int AS observation_days
            FROM curated.v_maintenance_dashboard m
            GROUP BY m.equipment_id, m.equipment_name, m.equipment_type, m.equipment_status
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
    """Extrae lecturas de telemetría SCADA desde curated.v_scada_readings (arquitectura Medallion)."""
    rows = db.execute(
        text("""
            SELECT
                reading_id AS raw_id,
                equipment_id,
                sensor_type,
                reading_value::float AS reading_value,
                unit,
                reading_timestamp::text AS reading_timestamp,
                COALESCE(quality_flag, TRUE) AS quality_flag,
                location
            FROM curated.v_scada_readings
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

