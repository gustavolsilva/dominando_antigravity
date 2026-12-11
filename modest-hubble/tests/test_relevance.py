from datetime import datetime, timedelta, timezone

from app.relevance import (
    canonicalize_url,
    classify_category,
    compute_relevance_score,
    is_ai_relevant,
)


def test_canonicalize_url_strips_tracking_params():
    raw = "https://Canaltech.com.br/inteligencia-artificial/noticia/?utm_source=rss&utm_medium=feed&id=42#topo"
    assert canonicalize_url(raw) == "https://canaltech.com.br/inteligencia-artificial/noticia?id=42"


def test_is_ai_relevant_accepts_ai_and_rejects_unrelated():
    assert is_ai_relevant("OpenAI anuncia novo investimento bilionário em data centers de IA")
    assert is_ai_relevant("Anthropic lança atualização do Claude focada em agentes corporativos")
    assert not is_ai_relevant("Quanto custa o km rodado no carro elétrico mais econômico do Brasil")
    assert not is_ai_relevant("Anatel prorroga consulta sobre leilão de 6 GHz", "Regulação de espectro sem fio")


def test_classify_category():
    assert classify_category("NVIDIA anuncia nova geração de GPUs e data centers para IA") == "Infraestrutura & Chips"
    assert classify_category("Senado debate PL da IA e regulamentação de direitos autorais no Brasil") == "Regulação & Sociedade"
    assert classify_category("Startup brasileira de IA recebe aporte de R$ 200 milhões no mercado") == "Mercado & Negócios"
    assert classify_category("Anthropic revela novo modelo Claude com raciocínio avançado") == "Modelos & LLMs"
    # Regressão: 'lei' não pode dar match em 'brasileiro' e 'intel' não pode dar match em 'inteligência'
    assert classify_category("Google lança Gemini 4 Live com sotaque brasileiro e resposta 3x mais rápida") == "Modelos & LLMs"
    assert classify_category("Microsoft lança plataforma para capacitar professores em inteligência artificial") != "Infraestrutura & Chips"


def test_relevance_score_prioritizes_fresh_market_news():
    now = datetime(2026, 12, 6, 18, 0, tzinfo=timezone.utc)
    fresh_market = compute_relevance_score(
        title="OpenAI e NVIDIA lideram rodada de bilhões no mercado de IA no Brasil",
        summary="Investimentos em infraestrutura e modelos corporativos aceleram adoção no país.",
        published_at=now - timedelta(hours=2),
        has_image=True,
        now=now,
    )
    old_fluff = compute_relevance_score(
        title="Trend dos anos 80 viraliza na web com filtro",
        summary="",
        published_at=now - timedelta(days=10),
        has_image=False,
        now=now,
    )
    assert fresh_market > old_fluff + 20.0
    assert 10.0 <= old_fluff <= 99.0
    assert 10.0 <= fresh_market <= 99.0
