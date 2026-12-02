import asyncio
from datetime import datetime, timezone
import logging

from backend.core.database import SessionLocal
from backend.models.platform_models import EtlSchedule
from backend.services.etl_service import launch_etl_pipeline

logger = logging.getLogger("prometheus.scheduler")

_scheduler_task: asyncio.Task | None = None
_last_fired_minute: dict[int, str] = {}


def _match_cron_field(expr: str, value: int) -> bool:
    """Evalúa un campo cron estándar (*, */n, a, a-b, a,b)."""
    expr = expr.strip()
    if expr == "*":
        return True
    for part in expr.split(","):
        part = part.strip()
        if not part:
            continue
        if "/" in part:
            base, step_str = part.split("/", 1)
            step = max(int(step_str), 1)
            if base == "*":
                if value % step == 0:
                    return True
            elif "-" in base:
                lo, hi = map(int, base.split("-", 1))
                if lo <= value <= hi and (value - lo) % step == 0:
                    return True
            else:
                start = int(base)
                if value >= start and (value - start) % step == 0:
                    return True
        elif "-" in part:
            lo, hi = map(int, part.split("-", 1))
            if lo <= value <= hi:
                return True
        else:
            if int(part) == value:
                return True
    return False


def cron_matches(cron_expression: str, dt: datetime) -> bool:
    """Retorna True si `dt` (UTC) satisface la expresión cron de 5 campos (min hour dom mon dow)."""
    parts = cron_expression.strip().split()
    if len(parts) != 5:
        return False
    minute_f, hour_f, dom_f, mon_f, dow_f = parts
    # Cron dow: 0=Sunday..6=Saturday (Python weekday(): 0=Monday..6=Sunday)
    cron_dow = (dt.weekday() + 1) % 7
    try:
        return (
            _match_cron_field(minute_f, dt.minute)
            and _match_cron_field(hour_f, dt.hour)
            and _match_cron_field(dom_f, dt.day)
            and _match_cron_field(mon_f, dt.month)
            and (_match_cron_field(dow_f, cron_dow) or (cron_dow == 0 and _match_cron_field(dow_f, 7)))
        )
    except ValueError:
        return False


def run_due_schedules(now: datetime | None = None) -> list[str]:
    """Revisa `app.etl_schedules` habilitados y dispara los que correspondan al minuto actual."""
    dt = now or datetime.now(timezone.utc)
    minute_key = dt.strftime("%Y-%m-%d %H:%M")
    triggered: list[str] = []

    db = SessionLocal()
    try:
        schedules = db.query(EtlSchedule).filter(EtlSchedule.is_enabled.is_(True)).all()
        for sc in schedules:
            if _last_fired_minute.get(sc.schedule_id) == minute_key:
                continue
            if cron_matches(sc.cron_expression, dt):
                _last_fired_minute[sc.schedule_id] = minute_key
                logger.info("Cron schedule '%s' (%s) due — launching mode=%s", sc.name, sc.cron_expression, sc.mode)
                if sc.mode in ("api", "csv", "excel", "postgres"):
                    launch_etl_pipeline(db, mode=sc.mode, actor=f"cron:{sc.name}")
                elif sc.mode == "ml_train":
                    from pipelines.ml_training_pipeline import run_ml_training_pipeline

                    run_ml_training_pipeline(db=db)
                triggered.append(sc.name)
    finally:
        db.close()
    return triggered


async def _scheduler_loop(interval_seconds: int = 60) -> None:
    logger.info("Background ETL Cron Scheduler started (tick=%ss)", interval_seconds)
    while True:
        try:
            await asyncio.to_thread(run_due_schedules)
        except asyncio.CancelledError:
            break
        except Exception as exc:  # pragma: no cover - defensive loop guard
            logger.error("Scheduler tick failed: %s", exc)
        await asyncio.sleep(interval_seconds)


def start_scheduler() -> None:
    global _scheduler_task
    if _scheduler_task is None or _scheduler_task.done():
        _scheduler_task = asyncio.create_task(_scheduler_loop())


async def stop_scheduler() -> None:
    global _scheduler_task
    if _scheduler_task is not None and not _scheduler_task.done():
        _scheduler_task.cancel()
        try:
            await _scheduler_task
        except asyncio.CancelledError:
            pass
    _scheduler_task = None
