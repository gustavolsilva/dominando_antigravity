from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from app.config import DB_PATH


@dataclass
class ArticleRecord:
    title: str
    url: str
    canonical_url: str
    source_slug: str
    source_name: str
    summary: str
    category: str
    image_url: str | None
    published_at: str | None
    scraped_at: str
    relevance_score: float


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    canonical_url TEXT NOT NULL UNIQUE,
    source_slug TEXT NOT NULL,
    source_name TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT 'Mercado & Negócios',
    image_url TEXT,
    published_at TEXT,
    scraped_at TEXT NOT NULL,
    relevance_score REAL NOT NULL DEFAULT 50.0
);

CREATE INDEX IF NOT EXISTS idx_articles_relevance ON articles (relevance_score DESC, published_at DESC);
CREATE INDEX IF NOT EXISTS idx_articles_published ON articles (published_at DESC);
CREATE INDEX IF NOT EXISTS idx_articles_source ON articles (source_slug);
CREATE INDEX IF NOT EXISTS idx_articles_category ON articles (category);

CREATE TABLE IF NOT EXISTS scrape_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    trigger TEXT NOT NULL DEFAULT 'scheduler',
    total_fetched INTEGER NOT NULL DEFAULT 0,
    total_inserted INTEGER NOT NULL DEFAULT 0,
    total_updated INTEGER NOT NULL DEFAULT 0,
    details_json TEXT NOT NULL DEFAULT '{}'
);
"""


class NewsDatabase:
    def __init__(self, db_path: Path | str = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA_SQL)

    def upsert_articles(self, articles: list[ArticleRecord]) -> tuple[int, int]:
        """Insere novos artigos ou atualiza metadados existentes. Retorna (inseridos, atualizados)."""
        inserted = 0
        updated = 0
        with self.connect() as conn:
            for item in articles:
                existing = conn.execute(
                    "SELECT id, summary, image_url, published_at FROM articles WHERE canonical_url = ?",
                    (item.canonical_url,),
                ).fetchone()

                if existing is None:
                    conn.execute(
                        """
                        INSERT INTO articles (
                            title, url, canonical_url, source_slug, source_name,
                            summary, category, image_url, published_at, scraped_at, relevance_score
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            item.title,
                            item.url,
                            item.canonical_url,
                            item.source_slug,
                            item.source_name,
                            item.summary,
                            item.category,
                            item.image_url,
                            item.published_at,
                            item.scraped_at,
                            item.relevance_score,
                        ),
                    )
                    inserted += 1
                else:
                    best_summary = item.summary if item.summary else existing["summary"]
                    best_image = item.image_url or existing["image_url"]
                    best_pub = item.published_at or existing["published_at"]
                    conn.execute(
                        """
                        UPDATE articles
                        SET title = ?,
                            summary = ?,
                            category = ?,
                            image_url = ?,
                            published_at = ?,
                            scraped_at = ?,
                            relevance_score = ?
                        WHERE id = ?
                        """,
                        (
                            item.title,
                            best_summary,
                            item.category,
                            best_image,
                            best_pub,
                            item.scraped_at,
                            item.relevance_score,
                            existing["id"],
                        ),
                    )
                    updated += 1
        return inserted, updated

    def record_scrape_run(
        self,
        *,
        started_at: str,
        finished_at: str,
        status: str,
        trigger: str,
        total_fetched: int,
        total_inserted: int,
        total_updated: int,
        details: dict[str, Any],
    ) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO scrape_runs (
                    started_at, finished_at, status, trigger,
                    total_fetched, total_inserted, total_updated, details_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    started_at,
                    finished_at,
                    status,
                    trigger,
                    total_fetched,
                    total_inserted,
                    total_updated,
                    json.dumps(details, ensure_ascii=False),
                ),
            )
            return int(cur.lastrowid)

    def query_articles(
        self,
        *,
        source: str | None = None,
        category: str | None = None,
        search: str | None = None,
        sort: str = "relevance",
        limit: int = 36,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        where_clauses: list[str] = []
        params: list[Any] = []

        if source and source != "all":
            where_clauses.append("source_slug = ?")
            params.append(source)

        if category and category != "all":
            where_clauses.append("category = ?")
            params.append(category)

        if search and search.strip():
            like = f"%{search.strip()}%"
            where_clauses.append("(title LIKE ? OR summary LIKE ? OR source_name LIKE ?)")
            params.extend([like, like, like])

        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

        if sort == "recent":
            order_sql = "ORDER BY COALESCE(published_at, scraped_at) DESC, relevance_score DESC"
        else:
            order_sql = "ORDER BY relevance_score DESC, COALESCE(published_at, scraped_at) DESC"

        with self.connect() as conn:
            total = conn.execute(
                f"SELECT COUNT(*) AS cnt FROM articles {where_sql}",
                params,
            ).fetchone()["cnt"]

            rows = conn.execute(
                f"""
                SELECT id, title, url, canonical_url, source_slug, source_name,
                       summary, category, image_url, published_at, scraped_at, relevance_score
                FROM articles
                {where_sql}
                {order_sql}
                LIMIT ? OFFSET ?
                """,
                [*params, limit, offset],
            ).fetchall()

        return [dict(r) for r in rows], int(total)

    def get_stats(self) -> dict[str, Any]:
        with self.connect() as conn:
            total_articles = conn.execute("SELECT COUNT(*) AS cnt FROM articles").fetchone()["cnt"]
            by_source_rows = conn.execute(
                """
                SELECT source_slug, source_name, COUNT(*) AS count
                FROM articles
                GROUP BY source_slug, source_name
                ORDER BY count DESC
                """
            ).fetchall()
            by_category_rows = conn.execute(
                """
                SELECT category, COUNT(*) AS count
                FROM articles
                GROUP BY category
                ORDER BY count DESC
                """
            ).fetchall()
            last_run_row = conn.execute(
                """
                SELECT id, started_at, finished_at, status, trigger,
                       total_fetched, total_inserted, total_updated, details_json
                FROM scrape_runs
                ORDER BY id DESC
                LIMIT 1
                """
            ).fetchone()
            recent_runs_rows = conn.execute(
                """
                SELECT id, started_at, finished_at, status, trigger,
                       total_fetched, total_inserted, total_updated, details_json
                FROM scrape_runs
                ORDER BY id DESC
                LIMIT 6
                """
            ).fetchall()

        def format_run(row: sqlite3.Row | None) -> dict[str, Any] | None:
            if row is None:
                return None
            data = dict(row)
            try:
                data["details"] = json.loads(data.pop("details_json") or "{}")
            except json.JSONDecodeError:
                data["details"] = {}
            return data

        return {
            "total_articles": int(total_articles),
            "by_source": [dict(r) for r in by_source_rows],
            "by_category": [dict(r) for r in by_category_rows],
            "last_run": format_run(last_run_row),
            "recent_runs": [format_run(r) for r in recent_runs_rows],
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
