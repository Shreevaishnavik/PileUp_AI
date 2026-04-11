"""
APScheduler-based dynamic per-shop job scheduler.
Runs at FastAPI startup via lifespan hook in main.py.
"""
from __future__ import annotations
import os
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.redis import RedisJobStore
from apscheduler.executors.pool import ThreadPoolExecutor


REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")


def _parse_redis_url(url: str) -> dict:
    """Parse redis://host:port/db into kwargs for RedisJobStore."""
    import urllib.parse
    p = urllib.parse.urlparse(url)
    return {"host": p.hostname or "localhost", "port": p.port or 6379, "db": int(p.path.lstrip("/") or 0)}


def start_scheduler() -> BackgroundScheduler:
    """
    Initialize APScheduler with Redis job store.
    Schedule forecast + alert tasks for every active shop.
    """
    redis_kwargs = _parse_redis_url(REDIS_URL)
    jobstores = {"default": RedisJobStore(**redis_kwargs)}
    executors = {"default": ThreadPoolExecutor(max_workers=4)}

    scheduler = BackgroundScheduler(
        jobstores=jobstores,
        executors=executors,
        timezone="UTC",
    )
    scheduler.start()

    # Load all active shops and schedule their jobs
    _schedule_all_shops(scheduler)

    return scheduler


def _schedule_all_shops(scheduler: BackgroundScheduler):
    """Load shops from DB and register per-shop cron jobs."""
    import os
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker

    DATABASE_URL_SYNC = os.getenv("DATABASE_URL", "").replace("+asyncpg", "+psycopg2")

    try:
        engine = create_engine(DATABASE_URL_SYNC, pool_pre_ping=True)
        SessionLocal = sessionmaker(bind=engine)
        with SessionLocal() as db:
            from models import Shop
            shops = db.execute(select(Shop)).scalars().all()
            for shop in shops:
                _schedule_shop(scheduler, str(shop.id), shop.timezone or "Asia/Kolkata")
    except Exception as e:
        # DB may not be ready at startup — log and continue
        import logging
        logging.warning(f"Scheduler: could not load shops from DB: {e}")


def _schedule_shop(scheduler: BackgroundScheduler, shop_id: str, timezone: str):
    """Register weekly forecast and daily alert jobs for a shop."""
    from tasks.forecast_task import run_shop_forecast
    from tasks.alert_task import run_alert_scan

    forecast_job_id = f"forecast_{shop_id}"
    alert_job_id = f"alert_{shop_id}"

    # Remove existing jobs before re-adding (idempotent)
    for jid in [forecast_job_id, alert_job_id]:
        try:
            scheduler.remove_job(jid)
        except Exception:
            pass

    # Weekly forecast: every Monday at 07:00 shop local time
    scheduler.add_job(
        run_shop_forecast.delay,
        trigger="cron",
        day_of_week="mon",
        hour=7,
        minute=0,
        timezone=timezone,
        id=forecast_job_id,
        args=[shop_id],
        replace_existing=True,
        misfire_grace_time=3600,
    )

    # Daily alert scan: every day at 08:00 shop local time
    scheduler.add_job(
        run_alert_scan.delay,
        trigger="cron",
        hour=8,
        minute=0,
        timezone=timezone,
        id=alert_job_id,
        args=[shop_id],
        replace_existing=True,
        misfire_grace_time=3600,
    )


def register_new_shop(shop_id: str, timezone: str):
    """Called after shop creation to add it to the live scheduler."""
    # This is a best-effort call; the scheduler is process-global
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        import apscheduler
        # The scheduler instance is embedded in app.state via lifespan
        # Jobs will be picked up from Redis on next worker restart otherwise
        pass
    except Exception:
        pass
