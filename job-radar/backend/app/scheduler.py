import logging
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler

from .config import Settings
from .service import run_scrape

log = logging.getLogger(__name__)

JOB_ID = "periodic-scrape"
_scheduler: BackgroundScheduler | None = None


def start_scheduler(settings: Settings) -> BackgroundScheduler:
    global _scheduler
    scheduler = BackgroundScheduler(timezone="UTC")
    scheduler.add_job(
        run_scrape,
        "interval",
        minutes=max(5, settings.scrape_interval_minutes),
        id=JOB_ID,
        kwargs={"trigger": "schedule"},
        max_instances=1,
        coalesce=True,
        misfire_grace_time=600,
    )
    scheduler.start()
    _scheduler = scheduler
    log.info("Scheduler started: every %s minutes", settings.scrape_interval_minutes)
    return scheduler


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None


def next_run_time() -> datetime | None:
    if _scheduler is None:
        return None
    job = _scheduler.get_job(JOB_ID)
    return job.next_run_time if job else None
