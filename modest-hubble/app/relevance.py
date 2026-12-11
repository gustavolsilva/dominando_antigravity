from __future__ import annotations

import math
import re
import unicodedata
from datetime import datetime, timezone
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING_QUERY_PREFIXES = ("utm_", "fbclid", "gclid", "mc_", "ref", "source")

# Termos fortes que garantem que a notícia trata de Inteligência Artificial
STRONG_AI_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\binteligencia artificial\b"),
    re.compile(r"\bartificial intelligence\b"),
    re.compile(r"\bchatgpt\b"),
    re.compile(r"\bopenai\b"),
    re.compile(r"\banthropic\b"),
    re.compile(r"\bclaude\b"),
    re.compile(r"\bgemini\b"),
    re.compile(r"\bdeepseek\b"),
    re.compile(r"\bperplexity\b"),
    re.compile(r"\bmistral\b"),
    re.compile(r"\bgrok\b"),
    re.compile(r"\bxai\b"),
    re.compile(r"\bmeta ai\b"),
    re.compile(r"\bapple intelligence\b"),
    re.compile(r"\bcopilot\b"),
    re.compile(r"\bmidjourney\b"),
    re.compile(r"\bsora\b"),
    re.compile(r"\bllm[s]?\b"),
    re.compile(r"\bmodelos? de linguagem\b"),
    re.compile(r"\bmachine learning\b"),
    re.compile(r"\baprendizado de maquina\b"),
    re.compile(r"\bdeep learning\b"),
    re.compile(r"\bredes? neurais?\b"),
    re.compile(r"\bia generativa\b"),
    re.compile(r"\bgenerative ai\b"),
    re.compile(r"\bagentes? de ia\b"),
    re.compile(r"\bai agent[s]?\b"),
    re.compile(r"\bchatbot[s]?\b"),
    re.compile(r"\bdeepfake[s]?\b"),
    re.compile(r"\bnvidia\b"),
    re.compile(r"\bllama\b"),
    re.compile(r"\bgpt-[345o]\b"),
    re.compile(r"\b(?:usando|com|de|da|em|para|pela|sobre)\s+ia\b"),
    re.compile(r"\bia\s+(?:generativa|no|na|em|para|pode|cria|ajuda|muda|revoluciona|substitui)\b"),
    re.compile(r"^ia\b"),
    re.compile(r"\b(?:ai)\s+(?:model|models|chip|chips|agent|agents|startup|startups|safety)\b"),
)

# Sinais de alto impacto no mercado de IA (aumentam score de relevância)
HIGH_IMPACT_KEYWORDS: tuple[tuple[str, float], ...] = (
    ("openai", 9.0),
    ("anthropic", 9.0),
    ("claude", 8.0),
    ("gemini", 8.0),
    ("deepseek", 8.5),
    ("nvidia", 8.0),
    ("chatgpt", 7.0),
    ("meta ai", 7.0),
    ("google", 5.0),
    ("microsoft", 5.0),
    ("amazon", 4.5),
    ("apple", 4.5),
    ("investimento", 7.5),
    ("aporte", 7.0),
    ("bilhoes", 7.5),
    ("bilhao", 7.0),
    ("mercado", 6.5),
    ("empresas", 5.5),
    ("corporativ", 5.5),
    ("startup", 6.5),
    ("regulacao", 7.5),
    ("regulamentacao", 7.5),
    ("lei de ia", 8.0),
    ("pl da ia", 8.0),
    ("brasil", 7.0),
    ("brasileir", 6.5),
    ("data center", 7.5),
    ("datacenter", 7.5),
    ("gpu", 6.5),
    ("chip", 6.0),
    ("semicondutor", 6.5),
    ("agente", 6.5),
    ("agentes", 6.5),
    ("modelo", 5.0),
    ("llm", 7.0),
    ("open source", 6.0),
    ("codigo aberto", 6.0),
    ("soberania", 6.0),
    ("seguranca", 5.5),
    ("ciberseguranca", 5.5),
    ("emprego", 5.5),
    ("trabalho", 5.0),
    ("produtividade", 5.0),
    ("pesquisa", 5.0),
    ("lancamento", 5.5),
    ("lanca", 5.0),
)

CATEGORY_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "Infraestrutura & Chips",
        (
            "nvidia",
            "gpu",
            "chip",
            "chips",
            "semicondutor",
            "data center",
            "datacenter",
            "nuvem",
            "cloud",
            "energia",
            "hardware",
            "servidor",
            "supercomputador",
            "tpu",
            "amd",
            "intel",
            "tsmc",
        ),
    ),
    (
        "Regulação & Sociedade",
        (
            "regulacao",
            "regulamentacao",
            "lei",
            "governo",
            "congresso",
            "senado",
            "privacidade",
            "lgpd",
            "etica",
            "direitos autorais",
            "copyright",
            "deepfake",
            "golpe",
            "fraude",
            "seguranca",
            "ciberseguranca",
            "soberania",
            "processo",
            "justica",
            "emprego",
            "demissao",
            "eleic",
            "extremista",
            "terrorist",
        ),
    ),
    (
        "Mercado & Negócios",
        (
            "mercado",
            "bilhoes",
            "bilhao",
            "milhoes",
            "investimento",
            "aporte",
            "startup",
            "startups",
            "empresas",
            "corporativ",
            "ceo",
            "receita",
            "lucro",
            "acoes",
            "bolsa",
            "valuation",
            "fusao",
            "aquisicao",
            "patrocin",
            "economia",
            "banco",
            "varejo",
            "mineracao",
            "industria",
            "negocios",
            "parceria",
        ),
    ),
    (
        "Modelos & LLMs",
        (
            "llm",
            "modelo de linguagem",
            "modelos de linguagem",
            "gpt",
            "claude",
            "gemini",
            "deepseek",
            "llama",
            "mistral",
            "grok",
            "openai",
            "anthropic",
            "open source",
            "codigo aberto",
            "benchmark",
            "raciocinio",
            "multimodal",
            "criptografia",
            "algoritmo",
            "pesquisa",
            "cientist",
        ),
    ),
    (
        "Ferramentas & Produtos",
        (
            "ferramenta",
            "como fazer",
            "como usar",
            "tutorial",
            "app",
            "aplicativo",
            "funcao",
            "recurso",
            "atualizacao",
            "assistente",
            "agente",
            "copilot",
            "chatgpt",
            "video",
            "imagem",
            "audio",
            "design",
            "roteiro",
            "produtividade",
        ),
    ),
)


def strip_accents(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text or "")
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def normalize_text(text: str) -> str:
    clean = strip_accents(text).lower()
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean


def canonicalize_url(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return ""
    parts = urlsplit(url)
    scheme = parts.scheme.lower() or "https"
    netloc = parts.netloc.lower()
    path = parts.path.rstrip("/") or "/"
    filtered_query = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=False)
        if not any(k.lower().startswith(pref) for pref in TRACKING_QUERY_PREFIXES)
    ]
    query = urlencode(sorted(filtered_query))
    return urlunsplit((scheme, netloc, path, query, ""))


def is_ai_relevant(title: str, summary: str = "", dedicated_ai_source: bool = False) -> bool:
    """Verifica se a notícia pertence efetivamente ao ecossistema de IA."""
    norm_title = normalize_text(title)
    norm_all = normalize_text(f"{title} {summary}")

    if not norm_title or len(norm_title) < 12:
        return False

    for pattern in STRONG_AI_PATTERNS:
        if pattern.search(norm_title):
            return True

    if dedicated_ai_source:
        # Mesmo em editorias dedicadas, garante um mínimo de relação ou aceita se não for ruído de menu/promo
        noise_markers = ("assine", "newsletter", "anuncie", "politica de privacidade", "termos de uso")
        if any(m in norm_title for m in noise_markers):
            return False
        return True

    # Para feeds gerais, exige correspondência forte no título ou 2+ sinais no resumo
    matches_in_all = sum(1 for pattern in STRONG_AI_PATTERNS if pattern.search(norm_all))
    return matches_in_all >= 2


def _keyword_matches(text: str, keyword: str) -> bool:
    if keyword.endswith(("corporativ", "patrocin", "eleic", "terrorist", "cientist", "brasileir")):
        return re.search(rf"\b{re.escape(keyword)}", text) is not None
    return re.search(rf"\b{re.escape(keyword)}\b", text) is not None


def classify_category(title: str, summary: str = "") -> str:
    """Classifica a notícia em uma das categorias editoriais do portal."""
    norm_title = normalize_text(title)
    norm_summary = normalize_text(summary)

    best_category = "Mercado & Negócios"
    best_score = -1.0

    for category, keywords in CATEGORY_RULES:
        score = 0.0
        for kw in keywords:
            if _keyword_matches(norm_title, kw):
                score += 2.5
            elif _keyword_matches(norm_summary, kw):
                score += 1.0
        if score > best_score:
            best_score = score
            best_category = category

    if best_score <= 0:
        return "Modelos & LLMs"
    return best_category


def compute_relevance_score(
    title: str,
    summary: str = "",
    published_at: datetime | None = None,
    has_image: bool = False,
    now: datetime | None = None,
) -> float:
    """Calcula relevância de 0 a 100 combinando recência, sinais de mercado de IA e completude."""
    now = now or datetime.now(timezone.utc)
    norm_title = normalize_text(title)
    norm_summary = normalize_text(summary)

    # 1. Base editorial
    score = 32.0

    # 2. Peso dos termos de alto impacto no mercado de IA (capado em 36 pontos)
    kw_points = 0.0
    for kw, weight in HIGH_IMPACT_KEYWORDS:
        if kw in norm_title:
            kw_points += weight
        elif kw in norm_summary:
            kw_points += weight * 0.45
    score += min(36.0, kw_points)

    # 3. Fator de recência (até 26 pontos, com decaimento exponencial suave de meia-vida ~72h)
    if published_at is not None:
        if published_at.tzinfo is None:
            published_at = published_at.replace(tzinfo=timezone.utc)
        age_hours = max(0.0, (now - published_at).total_seconds() / 3600.0)
        recency_points = 26.0 * math.exp(-age_hours / 96.0)
        score += recency_points
    else:
        score += 10.0

    # 4. Completude (resumo rico + imagem)
    if len((summary or "").strip()) >= 50:
        score += 3.5
    if has_image:
        score += 2.5

    # Penaliza conteúdos puramente virais/tutoriais rasos para dar prioridade ao mercado de IA
    soft_penalties = ("trend dos anos", "pegadinha", "meme", "viraliza na web")
    if any(p in norm_title for p in soft_penalties):
        score -= 10.0

    return round(max(10.0, min(99.0, score)), 1)
