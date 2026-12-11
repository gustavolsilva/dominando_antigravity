from pathlib import Path

from fastapi.testclient import TestClient

from app.database import ArticleRecord, NewsDatabase
from app.main import create_app


def _seed_db(db: NewsDatabase) -> None:
    db.upsert_articles(
        [
            ArticleRecord(
                title="NVIDIA bate recorde de receita com demanda global de chips de IA",
                url="https://canaltech.com.br/ia/nvidia-recorde",
                canonical_url="https://canaltech.com.br/ia/nvidia-recorde",
                source_slug="canaltech",
                source_name="Canaltech",
                summary="Infraestrutura de data centers impulsiona resultados no trimestre.",
                category="Infraestrutura & Chips",
                image_url="https://cdn.canaltech.com.br/nvidia.jpg",
                published_at="2026-12-06T16:00:00+00:00",
                scraped_at="2026-12-06T17:00:00+00:00",
                relevance_score=92.0,
            ),
            ArticleRecord(
                title="Startups brasileiras de IA aceleram captação em 2026",
                url="https://neofeed.com.br/startups-ia-2026",
                canonical_url="https://neofeed.com.br/startups-ia-2026",
                source_slug="neofeed",
                source_name="NeoFeed",
                summary="Fundos ampliam aportes em agentes corporativos.",
                category="Mercado & Negócios",
                image_url=None,
                published_at="2026-12-06T14:00:00+00:00",
                scraped_at="2026-12-06T17:00:00+00:00",
                relevance_score=84.0,
            ),
        ]
    )


def test_api_home_news_and_stats(tmp_path: Path):
    db = NewsDatabase(tmp_path / "api.db")
    _seed_db(db)

    app = create_app(db=db, enable_scheduler=True, auto_scrape_if_empty=False)
    with TestClient(app) as client:
        home = client.get("/")
        assert home.status_code == 200
        assert "Radar IA Brasil" in home.text

        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"
        assert health.json()["next_run"] is not None

        news = client.get("/api/news?sort=relevance")
        assert news.status_code == 200
        payload = news.json()
        assert payload["total"] == 2
        assert payload["items"][0]["source_slug"] == "canaltech"

        filtered = client.get("/api/news?source=neofeed&category=Mercado+%26+Neg%C3%B3cios")
        assert filtered.status_code == 200
        assert filtered.json()["total"] == 1

        stats = client.get("/api/stats")
        assert stats.status_code == 200
        sdata = stats.json()
        assert sdata["total_articles"] == 2
        assert sdata["scrape_interval_hours"] == 6
        assert sdata["next_run"] is not None
