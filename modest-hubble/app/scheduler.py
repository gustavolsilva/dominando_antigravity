from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.config import SCRAPE_INTERVAL_HOURS
from app.database import NewsDatabase
from app.scraper import NewsScraper

logger = logging.getLogger("radar_ia.scheduler")
SAO_PAULO_TZ = ZoneInfo("America/Sao_Paulo")


class ScrapeScheduler:
    """Gerencia a coleta automática a cada 6 horas (00h, 06h, 12h e 18h BRT) e execuções sob demanda."""

    def __init__(self, db: NewsDatabase | None = None, scraper: NewsScraper | None = None) -> None:
        self.db = db or NewsDatabase()
        self.scraper = scraper or NewsScraper(db=self.db)
        self._lock = asyncio.Lock()
        self._scheduler = AsyncIOScheduler(timezone=SAO_PAULO_TZ)
        self._started = False

    @property
    def is_scraping(self) -> bool:
        return self._lock.locked()

    @property
    def next_run_iso(self) -> str | None:
        if not self._started:
            return None
        job = self._scheduler.get_job("scrape_every_6h")
        if job and job.next_run_time:
            return job.next_run_time.isoformat()
        return None

    async def run_scrape(self, trigger: str = "scheduler") -> dict[str, Any]:
        if self._lock.locked():
            return {"status": "already_running", "message": "Uma coleta já está em andamento."}
        async with self._lock:
            return await self.scraper.run(trigger=trigger)

    def start(self) -> None:
        if self._started:
            return
        self._scheduler.add_job(
            self.run_scrape,
            trigger=CronTrigger(hour=f"*/{SCRAPE_INTERVAL_HOURS}", minute=0, timezone=SAO_PAULO_TZ),
            kwargs={"trigger": "scheduler_6h"},
            id="scrape_every_6h",
            name="Coleta automática de notícias de IA a cada 6 horas",
            replace_existing=True,
            misfire_grace_time=1800,
        )
        self._scheduler.start()
        self._started = True
        logger.info(
            "Agendador iniciado (a cada %dh — próxima execução: %s)",
            SCRAPE_INTERVAL_HOURS,
            self.next_run_iso,
        )

    def shutdown(self) -> None:
        if self._started:
            self._scheduler.shutdown(wait=False)
            self._started = False
            logger.info("Agendador encerrado.")
