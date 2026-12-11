from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import CATEGORIES, SCRAPE_INTERVAL_HOURS, SOURCE_MAP, SOURCES
from app.database import NewsDatabase
from app.scheduler import ScrapeScheduler

APP_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = APP_DIR / "templates"
STATIC_DIR = APP_DIR / "static"


def create_app(
    db: NewsDatabase | None = None,
    enable_scheduler: bool = True,
    auto_scrape_if_empty: bool = True,
) -> FastAPI:
    news_db = db or NewsDatabase()
    scrape_scheduler = ScrapeScheduler(db=news_db)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        bg_task: asyncio.Task[Any] | None = None
        if enable_scheduler:
            scrape_scheduler.start()
        if auto_scrape_if_empty:
            stats = news_db.get_stats()
            if stats["total_articles"] == 0:
                bg_task = asyncio.create_task(scrape_scheduler.run_scrape(trigger="startup_bootstrap"))
        try:
            yield
        finally:
            if bg_task and not bg_task.done():
                bg_task.cancel()
            if enable_scheduler:
                scrape_scheduler.shutdown()

    app = FastAPI(
        title="Radar IA Brasil",
        description="Feed clean das notícias mais relevantes sobre o mercado de Inteligência Artificial no Brasil.",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.state.db = news_db
    app.state.scheduler = scrape_scheduler

    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

    @app.get("/", response_class=HTMLResponse)
    async def home(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={
                "sources": SOURCES,
                "categories": CATEGORIES,
                "scrape_interval_hours": SCRAPE_INTERVAL_HOURS,
            },
        )

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "is_scraping": scrape_scheduler.is_scraping,
            "next_run": scrape_scheduler.next_run_iso,
        }

    @app.get("/api/news")
    async def list_news(
        source: str = Query(default="all"),
        category: str = Query(default="all"),
        search: str = Query(default=""),
        sort: str = Query(default="relevance", pattern="^(relevance|recent)$"),
        limit: int = Query(default=30, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ) -> dict[str, Any]:
        items, total = news_db.query_articles(
            source=source,
            category=category,
            search=search,
            sort=sort,
            limit=limit,
            offset=offset,
        )
        for item in items:
            src_cfg = SOURCE_MAP.get(item["source_slug"])
            item["source_accent"] = src_cfg.accent if src_cfg else "#334155"
        return {
            "items": items,
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_more": (offset + len(items)) < total,
        }

    @app.get("/api/stats")
    async def get_stats() -> dict[str, Any]:
        stats = news_db.get_stats()
        stats["scrape_interval_hours"] = SCRAPE_INTERVAL_HOURS
        stats["is_scraping"] = scrape_scheduler.is_scraping
        stats["next_run"] = scrape_scheduler.next_run_iso
        stats["configured_sources"] = [
            {
                "slug": s.slug,
                "name": s.name,
                "site_url": s.site_url,
                "accent": s.accent,
            }
            for s in SOURCES
        ]
        return stats

    @app.post("/api/scrape")
    async def trigger_scrape() -> JSONResponse:
        if scrape_scheduler.is_scraping:
            return JSONResponse(
                status_code=409,
                content={"status": "already_running", "message": "Uma atualização já está em andamento."},
            )
        result = await scrape_scheduler.run_scrape(trigger="manual_api")
        return JSONResponse(status_code=200, content=result)

    return app


app = create_app()
