from __future__ import annotations

import asyncio
import logging
from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.config import ENABLE_SCRAPER_SCHEDULER, SCRAPER_INTERVAL_HOURS, SCRAPER_TIMEZONE
from app.scraper import run_portal_scrape

logger = logging.getLogger("casas_brp.scheduler")

JOB_ID = "portal_scraper_every_2h"
_scheduler: AsyncIOScheduler | None = None
_scrape_lock = asyncio.Lock()


async def _scheduled_scrape_job() -> None:
    if _scrape_lock.locked():
        logger.info("Coleta já em andamento; pulando disparo concorrente.")
        return
    async with _scrape_lock:
        try:
            await run_portal_scrape()
        except Exception:
            logger.exception("Erro inesperado na coleta agendada de 2 em 2 horas.")


async def trigger_scrape_now() -> dict[str, Any]:
    """Dispara uma coleta manual imediata com proteção contra concorrência."""
    async with _scrape_lock:
        return await run_portal_scrape()


def is_scrape_running() -> bool:
    return _scrape_lock.locked()


def start_scheduler() -> None:
    global _scheduler
    if not ENABLE_SCRAPER_SCHEDULER:
        logger.info("Agendador de scraping desativado via ENABLE_SCRAPER_SCHEDULER=0.")
        return
    if _scheduler is not None and _scheduler.running:
        return

    _scheduler = AsyncIOScheduler(timezone=SCRAPER_TIMEZONE)
    trigger = CronTrigger(hour=f"*/{SCRAPER_INTERVAL_HOURS}", minute=0, timezone=SCRAPER_TIMEZONE)
    _scheduler.add_job(
        _scheduled_scrape_job,
        trigger=trigger,
        id=JOB_ID,
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    _scheduler.start()
    logger.info(
        "Agendador de Web Scraping iniciado: execução a cada %d horas (%s).",
        SCRAPER_INTERVAL_HOURS,
        SCRAPER_TIMEZONE,
    )


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Agendador de Web Scraping encerrado.")
    _scheduler = None


def get_next_run_iso() -> str | None:
    if _scheduler is None or not _scheduler.running:
        return None
    job = _scheduler.get_job(JOB_ID)
    if job and job.next_run_time:
        return job.next_run_time.isoformat()
    return None
