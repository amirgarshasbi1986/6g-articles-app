"""Optional in-process scheduler. Production should prefer systemd timers / cron."""
from __future__ import annotations

import logging

from backend.config import ENABLE_SCHEDULER, SCHEDULER_DAY, SCHEDULER_HOUR
from backend.pipeline import run_weekly_job

logger = logging.getLogger(__name__)
_scheduler = None


def init_scheduler():
    global _scheduler
    if not ENABLE_SCHEDULER:
        logger.info("In-process scheduler disabled (set ENABLE_SCHEDULER=true to turn on)")
        return None
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
    except ImportError:
        logger.warning("APScheduler not installed")
        return None
    _scheduler = BackgroundScheduler()
    _scheduler.add_job(run_weekly_job, "cron", day_of_week=SCHEDULER_DAY, hour=SCHEDULER_HOUR, id="weekly-6g")
    _scheduler.start()
    logger.info("Scheduler: every %s at %02d:00", SCHEDULER_DAY, SCHEDULER_HOUR)
    return _scheduler
