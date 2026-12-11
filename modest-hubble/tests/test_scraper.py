from pathlib import Path

from app.config import SourceConfig
from app.database import ArticleRecord, NewsDatabase
from app.scraper import extract_opengraph_metadata, parse_html_listing, parse_rss_feed


def test_parse_html_listing_ignores_svg_placeholder_and_topic_links():
    src = SourceConfig(
        slug="sample",
        name="Portal IA",
        site_url="https://portal.com.br/",
        accent="#2563EB",
        html_url="https://portal.com.br/inteligencia-artificial/",
        dedicated_ai_html=True,
    )
    html_doc = """
    <html><body>
      <article>
        <a href="https://portal.com.br/topicos/inteligencia-artificial/">IA</a>
        <h2><a href="https://portal.com.br/noticias/openai-expande-operacao-no-brasil/">OpenAI expande operação no Brasil com foco corporativo</a></h2>
        <p>Empresa anuncia equipe local e parcerias estratégicas.</p>
        <img src="data:image/svg+xml,%3Csvg%3E%3C/svg%3E" data-lazy-src="https://portal.com.br/img/openai.jpg" />
        <time datetime="2026-12-06T12:00:00Z">06/12/2026</time>
      </article>
    </body></html>
    """
    items = parse_html_listing(html_doc, src)
    assert len(items) == 1
    assert items[0]["url"] == "https://portal.com.br/noticias/openai-expande-operacao-no-brasil/"
    assert items[0]["image_url"] == "https://portal.com.br/img/openai.jpg"
    assert items[0]["published_at"] is not None


def test_parse_rss_feed_extracts_entry_fields():
    src = SourceConfig(
        slug="rss_test",
        name="RSS Brasil",
        site_url="https://rssbrasil.com.br/",
        accent="#0F766E",
        rss_url="https://rssbrasil.com.br/feed/",
        dedicated_ai_rss=True,
    )
    xml = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel><title>RSS Brasil</title>
      <item>
        <title>Google lança novo Gemini para empresas brasileiras</title>
        <link>https://rssbrasil.com.br/gemini-empresas/?utm_source=rss</link>
        <description><![CDATA[<p><img src="https://rssbrasil.com.br/capas/gemini.png" />Novos recursos de agentes de IA chegam ao mercado.</p>]]></description>
        <pubDate>Sun, 06 Dec 2026 14:00:00 +0000</pubDate>
      </item>
    </channel></rss>
    """
    items = parse_rss_feed(xml, src)
    assert len(items) == 1
    assert items[0]["canonical_url"] == "https://rssbrasil.com.br/gemini-empresas"
    assert items[0]["image_url"] == "https://rssbrasil.com.br/capas/gemini.png"
    assert "agentes de IA" in items[0]["summary"]


def test_extract_opengraph_metadata_with_jsonld():
    page_html = """
    <html><head>
      <meta property="og:description" content="Análise sobre investimentos em IA generativa no Brasil." />
      <meta property="og:image" content="https://cdn.site.com.br/capa.jpg" />
      <script type="application/ld+json">{"@type": "NewsArticle", "datePublished": "2026-12-06T15:30:00-03:00"}</script>
    </head><body></body></html>
    """
    meta = extract_opengraph_metadata(page_html, "https://site.com.br/materia")
    assert meta["image_url"] == "https://cdn.site.com.br/capa.jpg"
    assert "investimentos" in meta["summary"]
    assert meta["published_at"] is not None


def test_database_deduplication_and_query(tmp_path: Path):
    db = NewsDatabase(tmp_path / "test.db")
    rec = ArticleRecord(
        title="Anthropic anuncia expansão de IA na América Latina",
        url="https://exemplo.com.br/anthropic",
        canonical_url="https://exemplo.com.br/anthropic",
        source_slug="tecnoblog",
        source_name="Tecnoblog",
        summary="Resumo inicial.",
        category="Mercado & Negócios",
        image_url=None,
        published_at="2026-12-06T12:00:00+00:00",
        scraped_at="2026-12-06T12:05:00+00:00",
        relevance_score=88.5,
    )
    ins1, upd1 = db.upsert_articles([rec])
    assert (ins1, upd1) == (1, 0)

    rec_updated = ArticleRecord(
        **{**rec.__dict__, "summary": "Resumo muito mais completo sobre investimentos no Brasil.", "image_url": "https://img.test/a.jpg"}
    )
    ins2, upd2 = db.upsert_articles([rec_updated])
    assert (ins2, upd2) == (0, 1)

    items, total = db.query_articles(source="tecnoblog", search="Anthropic")
    assert total == 1
    assert items[0]["image_url"] == "https://img.test/a.jpg"
    assert "muito mais completo" in items[0]["summary"]
