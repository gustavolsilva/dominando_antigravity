from __future__ import annotations

import asyncio
import html
import json
import logging
import re
from calendar import timegm
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import urljoin, urlsplit

import feedparser
import httpx
from bs4 import BeautifulSoup

from app.config import (
    HTTP_TIMEOUT_SECONDS,
    LOG_PATH,
    LOGS_DIR,
    MAX_CONCURRENT_REQUESTS,
    MAX_ENRICH_PER_SOURCE,
    SOURCES,
    USER_AGENT,
    SourceConfig,
)
from app.database import ArticleRecord, NewsDatabase
from app.relevance import (
    canonicalize_url,
    classify_category,
    compute_relevance_score,
    is_ai_relevant,
)

LOGS_DIR.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("radar_ia.scraper")
if not logger.handlers:
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    fh = logging.FileHandler(LOG_PATH, encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(fh)
    logger.addHandler(sh)


DEFAULT_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
}

INVALID_IMAGE_SUBSTRINGS = (
    "data:image/svg+xml",
    "angle_right.svg",
    "logo",
    "avatar",
    "icon",
    "pixel",
    "blank.gif",
    "placeholder",
)

BAD_LINK_SUBSTRINGS = (
    "/topicos/",
    "/tag/",
    "/tema/",
    "/autor/",
    "/author/",
    "/categoria/",
    "/editorias/",
    "#",
)


def clean_html_text(raw: str | None, max_length: int = 280, strip_prefix: str | None = None) -> str:
    if not raw:
        return ""
    text = BeautifulSoup(raw, "html.parser").get_text(" ", strip=True)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    # Remove rodapés automáticos de RSS (WordPress / Yoast)
    text = re.sub(r"\s*O post\s+.+?\s+apareceu primeiro em\s+.*$", "", text, flags=re.IGNORECASE).strip()
    text = re.sub(r"\s*The post\s+.+?\s+appeared first on\s+.*$", "", text, flags=re.IGNORECASE).strip()
    if strip_prefix and text.lower().startswith(strip_prefix.lower()):
        remainder = text[len(strip_prefix) :].lstrip(" :-–—|.")
        if len(remainder) >= 24:
            text = remainder
    if len(text) > max_length:
        text = text[: max_length - 1].rsplit(" ", 1)[0].rstrip(".,;:") + "…"
    return text


def pick_valid_image(candidates: list[str | None], base_url: str) -> str | None:
    for raw in candidates:
        if not raw:
            continue
        url = raw.strip()
        if not url or url.startswith("data:"):
            continue
        lower = url.lower()
        if lower.endswith(".svg") or any(bad in lower for bad in INVALID_IMAGE_SUBSTRINGS):
            continue
        if url.startswith("//"):
            url = f"https:{url}"
        elif not url.startswith(("http://", "https://")):
            url = urljoin(base_url, url)
        return url
    return None


def parse_datetime_str(value: str | None) -> datetime | None:
    if not value:
        return None
    raw = value.strip()
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    try:
        dt = parsedate_to_datetime(raw)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        pass
    # Fallback para formatos brasileiros como 06/12/2026 ou 06/12/26
    match = re.search(r"(\d{2})/(\d{2})/(\d{2,4})", raw)
    if match:
        day, month, year = int(match.group(1)), int(match.group(2)), int(match.group(3))
        if year < 100:
            year += 2000
        try:
            return datetime(year, month, day, tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def is_article_url(url: str, base_url: str) -> bool:
    if not url:
        return False
    parsed = urlsplit(url)
    base_host = urlsplit(base_url).netloc.replace("www.", "")
    host = parsed.netloc.replace("www.", "")
    if not host or (base_host and base_host not in host):
        return False
    path = parsed.path.rstrip("/")
    if not path or path.count("/") < 1:
        return False
    lower_path = path.lower()
    if any(lower_path.endswith(b.rstrip("/")) or b in f"{lower_path}/" for b in BAD_LINK_SUBSTRINGS):
        return False
    return len(path) >= 12


def parse_html_listing(html_text: str, source: SourceConfig) -> list[dict[str, Any]]:
    """Extrai itens de notícia de páginas HTML de editorias brasileiras de IA."""
    soup = BeautifulSoup(html_text, "html.parser")
    base_url = source.html_url or source.site_url
    found: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    def register(title: str, href: str, summary: str, img_candidates: list[str | None], pub: datetime | None) -> None:
        title_clean = clean_html_text(title, max_length=180)
        if len(title_clean) < 16:
            return
        full_url = urljoin(base_url, href.strip())
        if not is_article_url(full_url, base_url):
            return
        canon = canonicalize_url(full_url)
        if canon in seen_urls:
            return
        seen_urls.add(canon)
        found.append(
            {
                "title": title_clean,
                "url": full_url,
                "canonical_url": canon,
                "summary": clean_html_text(summary, max_length=260),
                "image_url": pick_valid_image(img_candidates, base_url),
                "published_at": pub,
                "dedicated": source.dedicated_ai_html,
            }
        )

    # 1. Busca estruturada em <article>
    for art in soup.find_all("article"):
        heading = art.find(["h1", "h2", "h3", "h4"])
        anchor = None
        if heading:
            anchor = heading.find("a", href=True) or heading.find_parent("a", href=True)
        if anchor is None:
            for cand_a in art.find_all("a", href=True):
                if is_article_url(urljoin(base_url, cand_a["href"]), base_url):
                    anchor = cand_a
                    break
        if anchor is None:
            continue

        title = heading.get_text(" ", strip=True) if heading else anchor.get_text(" ", strip=True)
        p_el = art.find("p")
        summary = p_el.get_text(" ", strip=True) if p_el else ""

        img_candidates: list[str | None] = []
        for img in art.find_all("img"):
            img_candidates.extend(
                [
                    img.get("data-lazy-src"),
                    img.get("data-src"),
                    img.get("data-original"),
                    img.get("src"),
                ]
            )

        time_el = art.find("time")
        pub = parse_datetime_str(time_el.get("datetime") or time_el.get_text(" ", strip=True)) if time_el else None
        register(title, anchor["href"], summary, img_candidates, pub)

    # 2. Fallback para portais que não usam <article> (ex: Olhar Digital)
    if len(found) < 5:
        for heading in soup.find_all(["h2", "h3"]):
            anchor = heading.find("a", href=True) or heading.find_parent("a", href=True)
            if anchor is None:
                continue
            title = heading.get_text(" ", strip=True)
            container = heading.find_parent(["div", "li", "section"])
            summary = ""
            img_candidates = []
            pub = None
            if container:
                p_el = container.find("p")
                if p_el:
                    summary = p_el.get_text(" ", strip=True)
                img = container.find("img")
                if img:
                    img_candidates.extend(
                        [
                            img.get("data-lazy-src"),
                            img.get("data-src"),
                            img.get("src"),
                        ]
                    )
                time_el = container.find("time")
                if time_el:
                    pub = parse_datetime_str(time_el.get("datetime") or time_el.get_text(" ", strip=True))
            register(title, anchor["href"], summary, img_candidates, pub)

    return found[: source.max_items]


def parse_rss_feed(xml_text: str, source: SourceConfig) -> list[dict[str, Any]]:
    """Extrai itens de notícia de feeds RSS/Atom brasileiros."""
    parsed = feedparser.parse(xml_text)
    base_url = source.site_url
    found: list[dict[str, Any]] = []

    for entry in parsed.entries[: source.max_items * 2]:
        title = clean_html_text(entry.get("title", ""), max_length=180)
        link = (entry.get("link") or "").strip()
        if not title or not link:
            continue

        raw_summary = entry.get("summary") or entry.get("description") or ""
        summary = clean_html_text(raw_summary, max_length=260)

        img_candidates: list[str | None] = []
        for media in entry.get("media_content", []) or []:
            if isinstance(media, dict):
                img_candidates.append(media.get("url"))
        for thumb in entry.get("media_thumbnail", []) or []:
            if isinstance(thumb, dict):
                img_candidates.append(thumb.get("url"))
        for enc in entry.get("enclosures", []) or []:
            if isinstance(enc, dict) and "image" in (enc.get("type") or "image"):
                img_candidates.append(enc.get("href") or enc.get("url"))

        # Imagem embutida no HTML do resumo ou content:encoded
        html_blobs = [raw_summary]
        for content_block in entry.get("content", []) or []:
            if isinstance(content_block, dict) and content_block.get("value"):
                html_blobs.append(content_block["value"])
        for blob in html_blobs:
            if "<img" in blob:
                soup = BeautifulSoup(blob, "html.parser")
                img = soup.find("img")
                if img:
                    img_candidates.extend([img.get("data-src"), img.get("src")])

        pub: datetime | None = None
        if entry.get("published_parsed"):
            pub = datetime.fromtimestamp(timegm(entry["published_parsed"]), tz=timezone.utc)
        elif entry.get("updated_parsed"):
            pub = datetime.fromtimestamp(timegm(entry["updated_parsed"]), tz=timezone.utc)
        else:
            pub = parse_datetime_str(entry.get("published") or entry.get("updated"))

        found.append(
            {
                "title": title,
                "url": link,
                "canonical_url": canonicalize_url(link),
                "summary": summary,
                "image_url": pick_valid_image(img_candidates, base_url),
                "published_at": pub,
                "dedicated": source.dedicated_ai_rss,
            }
        )

    return found


def extract_opengraph_metadata(html_text: str, page_url: str) -> dict[str, Any]:
    """Extrai og:description, og:image e data de publicação de uma página de notícia."""
    soup = BeautifulSoup(html_text, "html.parser")

    def meta_content(*selectors: tuple[str, str]) -> str | None:
        for attr, val in selectors:
            tag = soup.find("meta", attrs={attr: val})
            if tag and tag.get("content"):
                return tag["content"].strip()
        return None

    description = meta_content(
        ("property", "og:description"),
        ("name", "description"),
        ("name", "twitter:description"),
    )
    image = pick_valid_image(
        [
            meta_content(("property", "og:image")),
            meta_content(("name", "twitter:image")),
        ],
        page_url,
    )
    pub_raw = meta_content(
        ("property", "article:published_time"),
        ("name", "publish-date"),
        ("property", "og:updated_time"),
    )
    published_at = parse_datetime_str(pub_raw)

    if published_at is None:
        for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
            try:
                payload = json.loads(script.string or "")
            except (TypeError, json.JSONDecodeError):
                continue
            nodes = payload if isinstance(payload, list) else [payload]
            for node in nodes:
                if isinstance(node, dict):
                    if "@graph" in node and isinstance(node["@graph"], list):
                        nodes.extend(node["@graph"])
                    if node.get("datePublished"):
                        published_at = parse_datetime_str(str(node["datePublished"]))
                        if published_at:
                            break
            if published_at:
                break

    return {
        "summary": clean_html_text(description, max_length=260) if description else "",
        "image_url": image,
        "published_at": published_at,
    }


class NewsScraper:
    def __init__(
        self,
        db: NewsDatabase | None = None,
        sources: tuple[SourceConfig, ...] = SOURCES,
        enrich_articles: bool = True,
    ) -> None:
        self.db = db or NewsDatabase()
        self.sources = sources
        self.enrich_articles = enrich_articles

    async def _enrich_item(
        self,
        client: httpx.AsyncClient,
        sem: asyncio.Semaphore,
        item: dict[str, Any],
    ) -> None:
        if item.get("summary") and item.get("image_url") and item.get("published_at"):
            return
        async with sem:
            try:
                resp = await client.get(item["url"], follow_redirects=True)
                if resp.status_code != 200:
                    return
                meta = extract_opengraph_metadata(resp.text, str(resp.url))
                if not item.get("summary") and meta["summary"]:
                    item["summary"] = meta["summary"]
                if not item.get("image_url") and meta["image_url"]:
                    item["image_url"] = meta["image_url"]
                if not item.get("published_at") and meta["published_at"]:
                    item["published_at"] = meta["published_at"]
            except Exception:
                return

    async def scrape_source(
        self,
        client: httpx.AsyncClient,
        sem: asyncio.Semaphore,
        source: SourceConfig,
    ) -> tuple[list[ArticleRecord], dict[str, Any]]:
        merged_by_url: dict[str, dict[str, Any]] = {}
        errors: list[str] = []
        methods_used: list[str] = []

        # 1. Scraping HTML direto da editoria de IA
        if source.html_url:
            try:
                async with sem:
                    resp = await client.get(source.html_url, follow_redirects=True)
                if resp.status_code == 200 and resp.text:
                    html_items = parse_html_listing(resp.text, source)
                    for item in html_items:
                        merged_by_url[item["canonical_url"]] = item
                    if html_items:
                        methods_used.append(f"html({len(html_items)})")
                else:
                    errors.append(f"HTML HTTP {resp.status_code}")
            except Exception as exc:
                errors.append(f"HTML {type(exc).__name__}: {exc}")

        # 2. RSS (complementa metadados de data/resumo/imagem e serve de fallback resiliente)
        if source.rss_url:
            try:
                async with sem:
                    resp = await client.get(source.rss_url, follow_redirects=True)
                if resp.status_code == 200 and resp.text:
                    rss_items = parse_rss_feed(resp.text, source)
                    if rss_items:
                        methods_used.append(f"rss({len(rss_items)})")
                    for item in rss_items:
                        canon = item["canonical_url"]
                        if canon in merged_by_url:
                            existing = merged_by_url[canon]
                            if len(item["summary"]) > len(existing["summary"]):
                                existing["summary"] = item["summary"]
                            if not existing["image_url"] and item["image_url"]:
                                existing["image_url"] = item["image_url"]
                            if not existing["published_at"] and item["published_at"]:
                                existing["published_at"] = item["published_at"]
                        else:
                            merged_by_url[canon] = item
                else:
                    errors.append(f"RSS HTTP {resp.status_code}")
            except Exception as exc:
                errors.append(f"RSS {type(exc).__name__}: {exc}")

        # 3. Filtragem por relevância no mercado de IA
        filtered: list[dict[str, Any]] = []
        for item in merged_by_url.values():
            if is_ai_relevant(
                item["title"],
                item.get("summary", ""),
                dedicated_ai_source=bool(item.get("dedicated")),
            ):
                filtered.append(item)

        # 4. Enriquecimento OpenGraph nos itens que ainda faltam imagem/resumo/data
        if self.enrich_articles:
            to_enrich = [
                it
                for it in filtered
                if not (it.get("summary") and it.get("image_url") and it.get("published_at"))
            ][:MAX_ENRICH_PER_SOURCE]
            if to_enrich:
                await asyncio.gather(*(self._enrich_item(client, sem, it) for it in to_enrich))

        # 5. Constrói ArticleRecords com categoria e score de relevância
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()
        records: list[ArticleRecord] = []

        for item in filtered[: source.max_items]:
            pub_dt: datetime | None = item.get("published_at")
            cleaned_summary = clean_html_text(
                item.get("summary", ""),
                max_length=260,
                strip_prefix=item["title"],
            )
            score = compute_relevance_score(
                title=item["title"],
                summary=cleaned_summary,
                published_at=pub_dt,
                has_image=bool(item.get("image_url")),
                now=now,
            )
            category = classify_category(item["title"], cleaned_summary)
            records.append(
                ArticleRecord(
                    title=item["title"],
                    url=item["url"],
                    canonical_url=item["canonical_url"],
                    source_slug=source.slug,
                    source_name=source.name,
                    summary=cleaned_summary or f"Matéria publicada em {source.name} sobre o mercado de inteligência artificial.",
                    category=category,
                    image_url=item.get("image_url"),
                    published_at=pub_dt.isoformat() if pub_dt else None,
                    scraped_at=now_iso,
                    relevance_score=score,
                )
            )

        status_info = {
            "source": source.name,
            "fetched": len(records),
            "methods": methods_used,
            "status": "ok" if records else ("partial" if not errors else "error"),
            "errors": errors,
        }
        return records, status_info

    async def run(self, trigger: str = "manual") -> dict[str, Any]:
        started_at = datetime.now(timezone.utc).isoformat()
        logger.info("Iniciando ciclo de web scraping (trigger=%s)...", trigger)

        sem = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
        all_records: list[ArticleRecord] = []
        source_details: dict[str, Any] = {}

        async with httpx.AsyncClient(headers=DEFAULT_HEADERS, timeout=HTTP_TIMEOUT_SECONDS) as client:
            tasks = [self.scrape_source(client, sem, src) for src in self.sources]
            results = await asyncio.gather(*tasks, return_exceptions=True)

        for src, result in zip(self.sources, results):
            if isinstance(result, Exception):
                logger.error("Erro inesperado na fonte %s: %s", src.name, result)
                source_details[src.slug] = {
                    "source": src.name,
                    "fetched": 0,
                    "methods": [],
                    "status": "error",
                    "errors": [str(result)],
                }
            else:
                records, info = result
                all_records.extend(records)
                source_details[src.slug] = info
                logger.info(
                    "Fonte %-20s -> %2d notícias de IA (%s)",
                    src.name,
                    len(records),
                    ", ".join(info["methods"]) or "sem dados",
                )

        inserted, updated = self.db.upsert_articles(all_records)
        finished_at = datetime.now(timezone.utc).isoformat()
        overall_status = "success" if all_records else "warning"

        run_id = self.db.record_scrape_run(
            started_at=started_at,
            finished_at=finished_at,
            status=overall_status,
            trigger=trigger,
            total_fetched=len(all_records),
            total_inserted=inserted,
            total_updated=updated,
            details=source_details,
        )

        summary = {
            "run_id": run_id,
            "status": overall_status,
            "trigger": trigger,
            "started_at": started_at,
            "finished_at": finished_at,
            "total_fetched": len(all_records),
            "total_inserted": inserted,
            "total_updated": updated,
            "sources": source_details,
        }
        logger.info(
            "Scraping concluído (run_id=%d): %d coletadas, %d novas, %d atualizadas.",
            run_id,
            len(all_records),
            inserted,
            updated,
        )
        return summary


def main() -> None:
    scraper = NewsScraper()
    result = asyncio.run(scraper.run(trigger="cli"))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
