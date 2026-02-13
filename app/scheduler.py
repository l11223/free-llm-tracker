"""APScheduler configuration for periodic data refresh."""

import logging

from apscheduler.schedulers.background import BackgroundScheduler

from app.cache import DataCache
from app.config import REFRESH_INTERVAL_HOURS
from app.registry import ProviderRegistry

logger = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None


def _refresh_job(registry: ProviderRegistry, cache: DataCache) -> None:
    """Job function invoked by the scheduler."""
    logger.info("Scheduled refresh starting...")
    results = registry.refresh_all(cache)
    for name, status in results.items():
        logger.info("  %s: %s", name, status)
    logger.info("Scheduled refresh complete.")


def start_scheduler(registry: ProviderRegistry, cache: DataCache) -> BackgroundScheduler:
    """Create and start the background scheduler for periodic refresh."""
    global _scheduler
    if _scheduler is not None:
        return _scheduler

    _scheduler = BackgroundScheduler()
    _scheduler.add_job(
        _refresh_job,
        "interval",
        hours=REFRESH_INTERVAL_HOURS,
        args=[registry, cache],
        id="refresh_all",
        replace_existing=True,
    )
    _scheduler.start()
    logger.info("Scheduler started with interval of %.1f hours.", REFRESH_INTERVAL_HOURS)
    return _scheduler


def stop_scheduler() -> None:
    """Shut down the scheduler if running."""
    global _scheduler
    if _scheduler is not None:
        try:
            _scheduler.shutdown(wait=False)
        except Exception:
            logger.warning("Error shutting down scheduler", exc_info=True)
        _scheduler = None
        logger.info("Scheduler stopped.")
