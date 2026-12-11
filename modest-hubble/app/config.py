from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
DB_PATH = DATA_DIR / "news.db"
LOG_PATH = LOGS_DIR / "scraper.log"

SCRAPE_INTERVAL_HOURS = 6
HTTP_TIMEOUT_SECONDS = 15.0
MAX_ENRICH_PER_SOURCE = 6
MAX_CONCURRENT_REQUESTS = 8

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)


@dataclass(frozen=True)
class SourceConfig:
    slug: str
    name: str
    site_url: str
    accent: str
    html_url: str | None = None
    rss_url: str | None = None
    dedicated_ai_html: bool = False
    dedicated_ai_rss: bool = False
    max_items: int = 20


SOURCES: tuple[SourceConfig, ...] = (
    SourceConfig(
        slug="canaltech",
        name="Canaltech",
        site_url="https://canaltech.com.br/inteligencia-artificial/",
        accent="#2563EB",
        html_url="https://canaltech.com.br/inteligencia-artificial/",
        rss_url="https://canaltech.com.br/rss/",
        dedicated_ai_html=True,
        dedicated_ai_rss=False,
        max_items=20,
    ),
    SourceConfig(
        slug="tecnoblog",
        name="Tecnoblog",
        site_url="https://tecnoblog.net/tema/inteligencia-artificial/",
        accent="#0F766E",
        html_url="https://tecnoblog.net/tema/inteligencia-artificial/",
        rss_url="https://tecnoblog.net/tema/inteligencia-artificial/feed/",
        dedicated_ai_html=True,
        dedicated_ai_rss=True,
        max_items=20,
    ),
    SourceConfig(
        slug="olhardigital",
        name="Olhar Digital",
        site_url="https://olhardigital.com.br/tag/inteligencia-artificial/",
        accent="#EA580C",
        html_url="https://olhardigital.com.br/tag/inteligencia-artificial/",
        rss_url="https://olhardigital.com.br/tag/inteligencia-artificial/feed/",
        dedicated_ai_html=True,
        dedicated_ai_rss=True,
        max_items=20,
    ),
    SourceConfig(
        slug="tecmundo",
        name="TecMundo",
        site_url="https://www.tecmundo.com.br/inteligencia-artificial",
        accent="#0284C7",
        html_url=None,
        rss_url="https://rss.tecmundo.com.br/feed",
        dedicated_ai_html=False,
        dedicated_ai_rss=False,
        max_items=20,
    ),
    SourceConfig(
        slug="neofeed",
        name="NeoFeed",
        site_url="https://neofeed.com.br/tag/inteligencia-artificial/",
        accent="#4F46E5",
        html_url="https://neofeed.com.br/tag/inteligencia-artificial/",
        rss_url=None,
        dedicated_ai_html=True,
        dedicated_ai_rss=False,
        max_items=16,
    ),
    SourceConfig(
        slug="mittechreview",
        name="MIT Tech Review BR",
        site_url="https://mittechreview.com.br/",
        accent="#B91C1C",
        html_url="https://mittechreview.com.br/",
        rss_url="https://mittechreview.com.br/feed/",
        dedicated_ai_html=False,
        dedicated_ai_rss=False,
        max_items=16,
    ),
    SourceConfig(
        slug="itforum",
        name="IT Forum",
        site_url="https://itforum.com.br/",
        accent="#7C3AED",
        html_url=None,
        rss_url="https://itforum.com.br/feed/",
        dedicated_ai_html=False,
        dedicated_ai_rss=False,
        max_items=15,
    ),
)

SOURCE_MAP: dict[str, SourceConfig] = {s.slug: s for s in SOURCES}

CATEGORIES: tuple[str, ...] = (
    "Mercado & Negócios",
    "Modelos & LLMs",
    "Ferramentas & Produtos",
    "Regulação & Sociedade",
    "Infraestrutura & Chips",
)
