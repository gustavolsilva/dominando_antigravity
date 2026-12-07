from __future__ import annotations

import asyncio
import json
import logging
import re
import secrets
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from app.auth import hash_password
from app.config import (
    PORTAL_CONTACT_WHATSAPP,
    PORTAL_SYSTEM_EMAIL,
    PORTAL_SYSTEM_NAME,
    REGIONS_NEIGHBORHOODS,
)
from app.database import (
    create_user,
    get_user_by_email,
    init_db,
    record_scrape_run,
    upsert_scraped_property,
)

logger = logging.getLogger("casas_brp.scraper")

REQUEST_TIMEOUT_SECONDS = 15.0
MAX_LISTINGS_PER_TARGET = 40
SCRAPER_CONCURRENCY = 8

REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
}

ANTI_BOT_MARKERS = (
    "cf-challenge",
    "challenge-platform",
    "just a moment...",
    "attention required! | cloudflare",
    "g-recaptcha",
    "hcaptcha",
    "datadome",
    "verify you are human",
    "access denied",
)

NON_RESIDENTIAL_KEYWORDS = (
    "sala comercial",
    "conjunto comercial",
    "galpao",
    "terreno",
    "lote ",
    "ponto comercial",
    "loja ",
    "predio comercial",
    "escritorio comercial",
)

SKIP_IMG_SUBSTRINGS = (
    "logo",
    "icon",
    "avatar",
    "whatsapp",
    "facebook",
    "instagram",
    "placeholder",
    "loading",
    ".svg",
)


@dataclass(frozen=True)
class PortalTarget:
    portal: str
    region: str
    transaction_type: str  # "venda" | "aluguel" | "auto"
    url: str
    default_property_type: str = "Casa Térrea"
    filter_residential_only: bool = False


@dataclass
class ScrapedListing:
    portal: str
    title: str
    transaction_type: str
    property_type: str
    region: str
    neighborhood: str
    price: float
    external_url: str
    address_hint: str = ""
    iptu: float = 0.0
    condo_fee: float = 0.0
    area_sqm: float = 0.0
    bedrooms: int = 0
    suites: int = 0
    bathrooms: int = 0
    parking_spaces: int = 0
    description: str = ""
    amenities: list[str] = field(default_factory=list)
    photo_urls: list[str] = field(default_factory=list)


def _build_default_targets() -> list[PortalTarget]:
    targets: list[PortalTarget] = []

    key_hoods = [
        ("butanta", "Butantã"),
        ("jardim-bonfiglioli", "Butantã"),
        ("vila-indiana", "Butantã"),
        ("city-butanta", "Butantã"),
        ("caxingui", "Butantã"),
        ("vila-gomes", "Butantã"),
        ("rio-pequeno", "Rio Pequeno"),
        ("vila-sao-francisco", "Rio Pequeno"),
        ("parque-dos-principes", "Rio Pequeno"),
        ("jardim-esmeralda", "Rio Pequeno"),
        ("jardim-ester", "Rio Pequeno"),
    ]

    # 1. QuintoAndar — Casas e Apartamentos (compra + aluguel)
    for slug, reg in key_hoods:
        for tipo_slug, default_type in (("casa", "Casa Térrea"), ("apartamento", "Apartamento")):
            targets.append(
                PortalTarget(
                    portal="QuintoAndar",
                    region=reg,
                    transaction_type="aluguel",
                    url=f"https://www.quintoandar.com.br/alugar/imovel/{slug}-sao-paulo-sp-brasil/{tipo_slug}",
                    default_property_type=default_type,
                )
            )
            targets.append(
                PortalTarget(
                    portal="QuintoAndar",
                    region=reg,
                    transaction_type="venda",
                    url=f"https://www.quintoandar.com.br/comprar/imovel/{slug}-sao-paulo-sp-brasil/{tipo_slug}",
                    default_property_type=default_type,
                )
            )

    # 2. VivaReal — Casas e Apartamentos (venda + aluguel nos bairros que respondem 200)
    vr_hoods = [
        ("butanta", "Butantã"),
        ("jardim-bonfiglioli", "Butantã"),
        ("vila-indiana", "Butantã"),
        ("caxingui", "Butantã"),
        ("rio-pequeno", "Rio Pequeno"),
        ("parque-dos-principes", "Rio Pequeno"),
        ("jardim-esmeralda", "Rio Pequeno"),
    ]
    for slug, reg in vr_hoods:
        for tipo_slug, default_type in (
            ("casa_residencial", "Casa Térrea"),
            ("apartamento_residencial", "Apartamento"),
        ):
            targets.append(
                PortalTarget(
                    portal="VivaReal",
                    region=reg,
                    transaction_type="venda",
                    url=f"https://www.vivareal.com.br/venda/sp/sao-paulo/zona-oeste/{slug}/{tipo_slug}/",
                    default_property_type=default_type,
                )
            )
            targets.append(
                PortalTarget(
                    portal="VivaReal",
                    region=reg,
                    transaction_type="aluguel",
                    url=f"https://www.vivareal.com.br/aluguel/sp/sao-paulo/zona-oeste/{slug}/{tipo_slug}/",
                    default_property_type=default_type,
                )
            )

    # 3. ZAP Imóveis — Casas e Apartamentos (venda + aluguel)
    zap_hoods = [
        ("butanta", "Butantã"),
        ("caxingui", "Butantã"),
        ("rio-pequeno", "Rio Pequeno"),
        ("parque-dos-principes", "Rio Pequeno"),
    ]
    for slug, reg in zap_hoods:
        for tipo_slug, default_type in (("casas", "Casa Térrea"), ("apartamentos", "Apartamento")):
            targets.append(
                PortalTarget(
                    portal="ZAP Imóveis",
                    region=reg,
                    transaction_type="venda",
                    url=f"https://www.zapimoveis.com.br/venda/{tipo_slug}/sp+sao-paulo+zona-oeste+{slug}/",
                    default_property_type=default_type,
                )
            )
            targets.append(
                PortalTarget(
                    portal="ZAP Imóveis",
                    region=reg,
                    transaction_type="aluguel",
                    url=f"https://www.zapimoveis.com.br/aluguel/{tipo_slug}/sp+sao-paulo+zona-oeste+{slug}/",
                    default_property_type=default_type,
                )
            )

    # 4. Chaves na Mão — Casas e Apartamentos (venda + aluguel)
    cnm_hoods = [
        ("butanta", "Butantã"),
        ("jardim-bonfiglioli", "Butantã"),
        ("vila-indiana", "Butantã"),
        ("rio-pequeno", "Rio Pequeno"),
        ("vila-sao-francisco", "Rio Pequeno"),
        ("parque-dos-principes", "Rio Pequeno"),
    ]
    for slug, reg in cnm_hoods:
        for tipo_venda, tipo_aluguel, default_type in (
            ("casas-a-venda", "casas-para-alugar", "Casa Térrea"),
            ("apartamentos-a-venda", "apartamentos-para-alugar", "Apartamento"),
        ):
            targets.append(
                PortalTarget(
                    portal="Chaves na Mão",
                    region=reg,
                    transaction_type="venda",
                    url=f"https://www.chavesnamao.com.br/{tipo_venda}/sp-sao-paulo/{slug}/",
                    default_property_type=default_type,
                )
            )
            targets.append(
                PortalTarget(
                    portal="Chaves na Mão",
                    region=reg,
                    transaction_type="aluguel",
                    url=f"https://www.chavesnamao.com.br/{tipo_aluguel}/sp-sao-paulo/{slug}/",
                    default_property_type=default_type,
                )
            )

    # 5. Imobiliárias Locais do Butantã & Rio Pequeno (Casas + Apartamentos)
    targets.extend(
        [
            PortalTarget(
                portal="AA7 Imobiliária",
                region="Butantã",
                transaction_type="venda",
                url="https://www.aa7imobiliaria.com.br/imoveis/a-venda/casa/sao-paulo",
                default_property_type="Casa Térrea",
                filter_residential_only=True,
            ),
            PortalTarget(
                portal="AA7 Imobiliária",
                region="Butantã",
                transaction_type="venda",
                url="https://www.aa7imobiliaria.com.br/imoveis/a-venda/apartamento/sao-paulo",
                default_property_type="Apartamento",
                filter_residential_only=True,
            ),
            PortalTarget(
                portal="AA7 Imobiliária",
                region="Butantã",
                transaction_type="aluguel",
                url="https://www.aa7imobiliaria.com.br/imoveis/para-alugar/apartamento/sao-paulo",
                default_property_type="Apartamento",
                filter_residential_only=True,
            ),
            PortalTarget(
                portal="Diagonal Imóveis",
                region="Butantã",
                transaction_type="auto",
                url="https://www.diagonalimoveis.com.br/",
                default_property_type="Apartamento",
                filter_residential_only=True,
            ),
            PortalTarget(
                portal="Golf Imóveis",
                region="Rio Pequeno",
                transaction_type="venda",
                url="https://www.golfimoveis.com.br/imoveis/a-venda/casa",
                default_property_type="Casa Térrea",
                filter_residential_only=True,
            ),
            PortalTarget(
                portal="Golf Imóveis",
                region="Rio Pequeno",
                transaction_type="venda",
                url="https://www.golfimoveis.com.br/imoveis/a-venda/apartamento",
                default_property_type="Apartamento",
                filter_residential_only=True,
            ),
            PortalTarget(
                portal="Golf Imóveis",
                region="Rio Pequeno",
                transaction_type="aluguel",
                url="https://www.golfimoveis.com.br/imoveis/para-alugar/apartamento",
                default_property_type="Apartamento",
                filter_residential_only=True,
            ),
            PortalTarget(
                portal="Alonso Imóveis",
                region="Butantã",
                transaction_type="auto",
                url="https://alonsoimoveis.com.br/",
                default_property_type="Apartamento",
                filter_residential_only=True,
            ),
            PortalTarget(
                portal="Ventura Imóveis",
                region="Butantã",
                transaction_type="auto",
                url="https://venturaconsultoria.com/",
                default_property_type="Casa Térrea",
                filter_residential_only=True,
            ),
            PortalTarget(
                portal="Portal do Butantã",
                region="Butantã",
                transaction_type="auto",
                url="https://www.portaldobutantaimoveis.com.br/",
                default_property_type="Apartamento",
                filter_residential_only=True,
            ),
        ]
    )

    return targets


PORTAL_TARGETS: list[PortalTarget] = _build_default_targets()


def _normalize_text(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text or "")
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()


def classify_region_and_neighborhood(text: str, default_region: str) -> tuple[str, str] | None:
    """Identifica região e bairro entre os 24 bairros do Butantã e Rio Pequeno."""
    norm = _normalize_text(text)
    candidates: list[tuple[str, str]] = []
    for reg, hoods in REGIONS_NEIGHBORHOODS.items():
        for hood in hoods:
            candidates.append((reg, hood))
    candidates.sort(key=lambda item: len(item[1]), reverse=True)

    for reg, hood in candidates:
        if _normalize_text(hood) in norm:
            return reg, hood

    local_landmarks = (
        "butanta",
        "rio pequeno",
        "raposo tavares",
        "politecnica",
        "corifeu",
        "usp",
        "rolinopolis",
        "bonfiglioli",
        "previdencia",
        "parque dos principes",
        "vila sao francisco",
    )
    if any(lm in norm for lm in local_landmarks):
        fallback_hood = REGIONS_NEIGHBORHOODS.get(default_region, ["Butantã"])[0]
        return default_region, fallback_hood

    return None


def _is_non_residential(text: str) -> bool:
    norm = _normalize_text(text)
    if any(h in norm for h in ("apartamento", "cobertura", "studio", "kitnet", "sobrado", "casa terrea", "casa de vila")):
        return False
    return any(kw in norm for kw in NON_RESIDENTIAL_KEYWORDS)


def _infer_transaction(text: str, target_tx: str) -> str:
    if target_tx in ("venda", "aluguel"):
        return target_tx
    norm = _normalize_text(text)
    if any(w in norm for w in ("aluguel", "alugar", "locacao", "/mes")):
        return "aluguel"
    return "venda"


def infer_property_type(text: str, default_type: str = "Casa Térrea") -> str:
    norm = _normalize_text(text)
    if "cobertura" in norm:
        return "Cobertura"
    if any(k in norm for k in ("studio", "kitnet", "quitinete", "flat ")):
        return "Studio / Kitnet"
    if "apartamento" in norm or "apto " in norm or "apto." in norm:
        return "Apartamento"
    if "sobrado" in norm:
        return "Sobrado"
    if "casa em condominio" in norm or "casa de condominio" in norm:
        return "Casa em Condomínio"
    if "casa de vila" in norm:
        return "Casa de Vila"
    if "casa" in norm and default_type == "Apartamento":
        return "Casa Térrea"
    return default_type


def _parse_money_str(num_str: str) -> float:
    cleaned = num_str.replace(".", "").replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def parse_brl_price(raw: Any) -> float:
    if isinstance(raw, (int, float)):
        return float(raw) if raw > 0 else 0.0
    if not raw:
        return 0.0
    text = str(raw)
    match = re.search(r"R\$\s*([\d\.]+(?:,\d{1,2})?)", text)
    if match:
        return _parse_money_str(match.group(1))
    match = re.search(r"([\d]{1,3}(?:\.[\d]{3})+(?:,\d{1,2})?|[\d]{3,9}(?:,\d{1,2})?)", text)
    if not match:
        return 0.0
    return _parse_money_str(match.group(1))


def extract_condo_fee(text: str) -> float:
    """Extrai o valor mensal do condomínio quando presente no texto do anúncio."""
    if not text:
        return 0.0
    patterns = [
        r"(?:condom[ií]nio|cond\.?)\s*[:\-]?\s*R\$\s*([\d\.]+(?:,\d{1,2})?)",
        r"R\$\s*([\d\.]+(?:,\d{1,2})?)\s*(?:de\s+)?(?:condom[ií]nio|cond\.?)",
    ]
    for pat in patterns:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            val = _parse_money_str(m.group(1))
            if 50 <= val <= 30000:
                return val
    return 0.0


def extract_iptu(text: str) -> float:
    """Extrai o valor do IPTU quando presente no texto do anúncio."""
    if not text:
        return 0.0
    patterns = [
        r"IPTU\s*(?:mensal|anual)?\s*[:\-]?\s*R\$\s*([\d\.]+(?:,\d{1,2})?)",
        r"R\$\s*([\d\.]+(?:,\d{1,2})?)\s*(?:de\s+)?IPTU",
    ]
    for pat in patterns:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            val = _parse_money_str(m.group(1))
            if 10 <= val <= 50000:
                return val
    return 0.0


def _strip_extra_cost_snippets(text: str) -> str:
    """Remove trechos de Condomínio/IPTU antes de extrair o preço principal do imóvel."""
    cleaned = re.sub(
        r"(?:condom[ií]nio|cond\.?|IPTU)\s*(?:mensal|anual)?\s*[:\-]?\s*R\$\s*[\d\.]+(?:,\d{1,2})?",
        " ",
        text,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        r"R\$\s*[\d\.]+(?:,\d{1,2})?\s*(?:de\s+)?(?:condom[ií]nio|cond\.?|IPTU)",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    return cleaned


def _extract_int_pattern(text: str, patterns: list[str]) -> int:
    for pat in patterns:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            try:
                return int(m.group(1))
            except ValueError:
                continue
    return 0


def _extract_area(text: str) -> float:
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*m[²2]", text, flags=re.IGNORECASE)
    if not m:
        return 0.0
    try:
        return float(m.group(1).replace(",", "."))
    except ValueError:
        return 0.0


def is_blocked_response(status_code: int, html: str) -> bool:
    if status_code in (401, 403, 429, 503):
        return True
    sample = (html or "")[:6000].lower()
    return any(marker in sample for marker in ANTI_BOT_MARKERS)


def _is_valid_photo_url(url: str) -> bool:
    low = url.lower()
    if not low.startswith(("http://", "https://")):
        return False
    return not any(skip in low for skip in SKIP_IMG_SUBSTRINGS)


def _extract_images_from_obj(obj: Any, base_url: str) -> list[str]:
    urls: list[str] = []
    if isinstance(obj, str) and obj.strip():
        urls.append(urljoin(base_url, obj.strip()))
    elif isinstance(obj, list):
        for item in obj:
            urls.extend(_extract_images_from_obj(item, base_url))
    elif isinstance(obj, dict):
        for key in ("url", "contentUrl", "src", "image"):
            if key in obj:
                urls.extend(_extract_images_from_obj(obj[key], base_url))
    return [u for u in dict.fromkeys(urls) if _is_valid_photo_url(u)]


def _parse_json_ld_listings(soup: BeautifulSoup, target: PortalTarget) -> list[ScrapedListing]:
    listings: list[ScrapedListing] = []
    scripts = soup.find_all("script", attrs={"type": "application/ld+json"})

    def walk(node: Any) -> None:
        if isinstance(node, list):
            for el in node:
                walk(el)
            return
        if not isinstance(node, dict):
            return

        if "@graph" in node and isinstance(node["@graph"], list):
            walk(node["@graph"])

        node_type = str(node.get("@type", "")).lower()
        if node_type == "itemlist" and isinstance(node.get("itemListElement"), list):
            for el in node["itemListElement"]:
                if isinstance(el, dict):
                    walk(el.get("item", el))
            return

        is_property_node = any(
            t in node_type
            for t in (
                "residence",
                "house",
                "singlefamilyresidence",
                "apartment",
                "realestatelisting",
                "product",
                "offer",
            )
        )
        if not is_property_node:
            return

        title = str(node.get("name") or node.get("headline") or "").strip()
        url = str(node.get("url") or "").strip()
        offers = node.get("offers")
        if isinstance(offers, list) and offers:
            offers = offers[0]
        price = 0.0
        if isinstance(offers, dict):
            price = parse_brl_price(offers.get("price") or offers.get("lowPrice"))
            if not url and offers.get("url"):
                url = str(offers["url"]).strip()
        if price <= 0:
            price = parse_brl_price(node.get("price"))

        if not title or not url or price < 500:
            return

        full_url = urljoin(target.url, url)
        description = str(node.get("description") or "").strip()
        address_obj = node.get("address")
        addr_text = ""
        if isinstance(address_obj, dict):
            addr_text = " ".join(
                str(address_obj.get(k, ""))
                for k in ("streetAddress", "addressLocality", "addressRegion")
                if address_obj.get(k)
            ).strip()
        elif isinstance(address_obj, str):
            addr_text = address_obj.strip()

        combined_text = f"{title} {addr_text} {description} {full_url}"
        if target.filter_residential_only and _is_non_residential(combined_text):
            return

        location = classify_region_and_neighborhood(combined_text, target.region)
        if not location:
            return
        region, neighborhood = location

        area_sqm = 0.0
        floor_size = node.get("floorSize")
        if isinstance(floor_size, dict) and floor_size.get("value"):
            try:
                area_sqm = float(str(floor_size["value"]).replace(",", "."))
            except ValueError:
                area_sqm = 0.0
        if area_sqm <= 0:
            area_sqm = _extract_area(combined_text)

        bedrooms = 0
        if node.get("numberOfRooms"):
            try:
                bedrooms = int(node["numberOfRooms"])
            except (ValueError, TypeError):
                bedrooms = 0
        if bedrooms == 0:
            bedrooms = _extract_int_pattern(
                combined_text, [r"(\d+)\s*(?:quartos?|dormit[oó]rios?|dorms?|qtos?)"]
            )

        bathrooms = 0
        if node.get("numberOfBathroomsTotal"):
            try:
                bathrooms = int(node["numberOfBathroomsTotal"])
            except (ValueError, TypeError):
                bathrooms = 0
        if bathrooms == 0:
            bathrooms = _extract_int_pattern(combined_text, [r"(\d+)\s*(?:banheiros?|banh\.?)"])

        parking = _extract_int_pattern(combined_text, [r"(\d+)\s*(?:vagas?|garagens?)"])
        condo_fee = extract_condo_fee(combined_text)
        iptu = extract_iptu(combined_text)
        photos = _extract_images_from_obj(node.get("image"), target.url)
        tx = _infer_transaction(combined_text, target.transaction_type)
        prop_type = infer_property_type(combined_text, default_type=target.default_property_type)

        listings.append(
            ScrapedListing(
                portal=target.portal,
                title=title[:155],
                transaction_type=tx,
                property_type=prop_type,
                region=region,
                neighborhood=neighborhood,
                price=price,
                iptu=iptu,
                condo_fee=condo_fee,
                external_url=full_url,
                address_hint=addr_text[:180],
                area_sqm=area_sqm,
                bedrooms=bedrooms,
                bathrooms=bathrooms,
                parking_spaces=parking,
                description=description[:2000]
                or f"Oferta coletada automaticamente de {target.portal} na região do {region}.",
                photo_urls=photos,
            )
        )

    for script in scripts:
        raw_json = script.string or script.get_text()
        if not raw_json or not raw_json.strip():
            continue
        try:
            parsed = json.loads(raw_json)
            walk(parsed)
        except json.JSONDecodeError:
            continue

    return listings


def _extract_card_photo(card: Any, base_url: str) -> list[str]:
    photos: list[str] = []
    for img in card.find_all("img"):
        for attr in ("src", "data-src", "data-lazy-src", "data-original"):
            val = img.get(attr)
            if val and not str(val).startswith("data:"):
                resolved = urljoin(base_url, str(val).strip())
                if _is_valid_photo_url(resolved):
                    photos.append(resolved)
                    break
        if len(photos) >= 3:
            break
    return list(dict.fromkeys(photos))


def _parse_html_cards(soup: BeautifulSoup, target: PortalTarget) -> list[ScrapedListing]:
    """Extrator semântico para cards de casas e apartamentos em portais e imobiliárias locais."""
    listings: list[ScrapedListing] = []
    seen_urls: set[str] = set()

    cards = soup.select(
        "article, "
        "[data-testid*='card'], "
        "[class*='property-card'], "
        "[class*='imovel-card'], "
        "[class*='listing-card'], "
        "[class*='card-imovel'], "
        "[class*='item-imovel'], "
        "div[class*='imovel'], "
        "li[class*='card'], "
        "a[href*='/imovel/'], "
        "a[href*='/imoveis/']"
    )
    for card in cards:
        text = " ".join(card.get_text(" ", strip=True).split())
        if "R$" not in text or len(text) < 25 or len(text) > 2500:
            continue

        condo_fee = extract_condo_fee(text)
        iptu = extract_iptu(text)
        price = parse_brl_price(_strip_extra_cost_snippets(text))
        if price < 700:
            continue

        link = card if (card.name == "a" and card.get("href")) else None
        if link is None:
            for a in card.find_all("a", href=True):
                href_raw = a["href"].strip()
                if not href_raw or href_raw.startswith(("#", "javascript:", "tel:", "mailto:", "https://wa.me")):
                    continue
                link = a
                if any(k in href_raw.lower() for k in ("imovel", "imoveis", "casa", "apartamento", "sobrado", "detalhe")):
                    break
        if not link:
            continue

        href = urljoin(target.url, link["href"].strip())
        if href in seen_urls or not href.startswith(("http://", "https://")):
            continue

        combined = f"{text} {href}"
        if target.filter_residential_only and _is_non_residential(combined):
            continue

        location = classify_region_and_neighborhood(combined, target.region)
        if not location:
            continue
        region, neighborhood = location

        heading = card.find(["h2", "h3", "h4"])
        title = heading.get_text(" ", strip=True) if heading else link.get("title") or ""
        title = " ".join(title.split()).strip()
        prop_type = infer_property_type(combined, default_type=target.default_property_type)
        tx = _infer_transaction(combined, target.transaction_type)
        if len(title) < 8 or title.lower().startswith("r$"):
            action_label = "para alugar" if tx == "aluguel" else "à venda"
            title = f"{prop_type} {action_label} em {neighborhood} ({target.portal})"

        area_sqm = _extract_area(text)
        bedrooms = _extract_int_pattern(text, [r"(\d+)\s*(?:quartos?|dormit[oó]rios?|dorms?|qtos?|dorm\(s\))"])
        suites = _extract_int_pattern(text, [r"(\d+)\s*(?:su[ií]tes?|su[ií]te\(s\))"])
        bathrooms = _extract_int_pattern(text, [r"(\d+)\s*(?:banheiros?|banh\.?)"])
        parking = _extract_int_pattern(text, [r"(\d+)\s*(?:vagas?|garagens?)"])
        photos = _extract_card_photo(card, target.url)

        seen_urls.add(href)
        listings.append(
            ScrapedListing(
                portal=target.portal,
                title=title[:155],
                transaction_type=tx,
                property_type=prop_type,
                region=region,
                neighborhood=neighborhood,
                price=price,
                iptu=iptu,
                condo_fee=condo_fee,
                external_url=href,
                address_hint=f"{neighborhood}, {region} — São Paulo",
                area_sqm=area_sqm,
                bedrooms=bedrooms,
                suites=suites,
                bathrooms=bathrooms,
                parking_spaces=parking,
                description=f"Oferta pública coletada de {target.portal}. Confira todos os detalhes no anúncio original ou fale conosco pelo WhatsApp.",
                photo_urls=photos,
            )
        )
        if len(listings) >= MAX_LISTINGS_PER_TARGET:
            break

    return listings


def parse_portal_html(html: str, target: PortalTarget) -> list[ScrapedListing]:
    soup = BeautifulSoup(html, "html.parser")
    json_ld_items = _parse_json_ld_listings(soup, target)
    html_items = _parse_html_cards(soup, target)

    # Mescla por URL; se o card HTML trouxe condomínio/IPTU que não estava no JSON-LD, enriquece!
    unique: dict[str, ScrapedListing] = {}
    for item in json_ld_items:
        if item.external_url not in unique:
            unique[item.external_url] = item

    for item in html_items:
        if item.external_url in unique:
            existing = unique[item.external_url]
            if existing.condo_fee == 0 and item.condo_fee > 0:
                existing.condo_fee = item.condo_fee
            if existing.iptu == 0 and item.iptu > 0:
                existing.iptu = item.iptu
        elif len(unique) < MAX_LISTINGS_PER_TARGET:
            unique[item.external_url] = item

    return list(unique.values())


def _ensure_portal_system_user(db_path: Path | None = None) -> int:
    user = get_user_by_email(PORTAL_SYSTEM_EMAIL, db_path=db_path)
    if user:
        return int(user["id"])
    created = create_user(
        name=PORTAL_SYSTEM_NAME,
        email=PORTAL_SYSTEM_EMAIL,
        whatsapp=PORTAL_CONTACT_WHATSAPP,
        password_hash=hash_password(secrets.token_urlsafe(24)),
        db_path=db_path,
    )
    return int(created["id"])


async def fetch_target(
    client: httpx.AsyncClient,
    target: PortalTarget,
    semaphore: asyncio.Semaphore,
) -> tuple[PortalTarget, list[ScrapedListing], str, str]:
    """Retorna (target, listings, status, message). Status: 'ok' | 'blocked' | 'empty' | 'error'."""
    async with semaphore:
        try:
            resp = await client.get(target.url, follow_redirects=True)
        except httpx.HTTPError as exc:
            return target, [], "error", f"Erro de rede: {exc.__class__.__name__}"

    if is_blocked_response(resp.status_code, resp.text):
        return (
            target,
            [],
            "blocked",
            f"Proteção anti-bot/WAF detectada (HTTP {resp.status_code}); pulado respeitosamente.",
        )

    if resp.status_code >= 400:
        return target, [], "error", f"HTTP {resp.status_code}"

    listings = parse_portal_html(resp.text, target)
    if not listings:
        return target, [], "empty", "Página acessada, mas sem ofertas estruturadas no Butantã/Rio Pequeno."
    return target, listings, "ok", f"{len(listings)} oferta(s) extraída(s)"


async def run_portal_scrape(
    *,
    targets: list[PortalTarget] | None = None,
    db_path: Path | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Executa a coleta paralela controlada (Casas + Apartamentos) e salva no SQLite."""
    init_db(db_path=db_path)
    started_at = datetime.now(timezone.utc).isoformat()
    system_user_id = _ensure_portal_system_user(db_path=db_path)
    active_targets = targets if targets is not None else PORTAL_TARGETS

    portal_stats: dict[str, dict[str, Any]] = {}
    total_found = 0
    total_saved = 0
    seen_external_urls: set[str] = set()

    client_kwargs: dict[str, Any] = {
        "headers": REQUEST_HEADERS,
        "timeout": REQUEST_TIMEOUT_SECONDS,
    }
    if transport is not None:
        client_kwargs["transport"] = transport

    semaphore = asyncio.Semaphore(SCRAPER_CONCURRENCY)
    async with httpx.AsyncClient(**client_kwargs) as client:
        results = await asyncio.gather(
            *(fetch_target(client, t, semaphore) for t in active_targets)
        )

    for target, listings, status, message in results:
        stat = portal_stats.setdefault(
            target.portal,
            {
                "portal": target.portal,
                "found": 0,
                "saved": 0,
                "blocked_targets": 0,
                "error_targets": 0,
                "ok_targets": 0,
                "note": "",
            },
        )
        if status == "ok":
            stat["ok_targets"] += 1
        elif status == "blocked":
            stat["blocked_targets"] += 1
            stat["note"] = message
        elif status == "error":
            stat["error_targets"] += 1
            stat["note"] = message
        elif not stat["note"]:
            stat["note"] = message

        for item in listings:
            if item.external_url in seen_external_urls:
                continue
            seen_external_urls.add(item.external_url)
            total_found += 1
            stat["found"] += 1
            upsert_scraped_property(
                user_id=system_user_id,
                title=item.title,
                transaction_type=item.transaction_type,
                property_type=item.property_type,
                region=item.region,
                neighborhood=item.neighborhood,
                address_hint=item.address_hint,
                price=item.price,
                iptu=item.iptu,
                condo_fee=item.condo_fee,
                area_sqm=item.area_sqm,
                bedrooms=item.bedrooms,
                suites=item.suites,
                bathrooms=item.bathrooms,
                parking_spaces=item.parking_spaces,
                amenities=item.amenities,
                description=item.description,
                contact_whatsapp=PORTAL_CONTACT_WHATSAPP,
                source_portal=item.portal,
                external_url=item.external_url,
                photo_urls=item.photo_urls,
                db_path=db_path,
            )
            total_saved += 1
            stat["saved"] += 1

    summary_list = []
    for stat in portal_stats.values():
        if stat["found"] > 0:
            portal_status = "ok"
            stat["note"] = f"{stat['found']} oferta(s) coletada(s)"
        elif stat["blocked_targets"] > 0:
            portal_status = "blocked"
        elif stat["error_targets"] > 0:
            portal_status = "error"
        else:
            portal_status = "empty"
        summary_list.append(
            {
                "portal": stat["portal"],
                "status": portal_status,
                "found": stat["found"],
                "saved": stat["saved"],
                "note": stat["note"],
            }
        )

    any_ok = any(s["status"] == "ok" for s in summary_list)
    any_issue = any(s["status"] in ("blocked", "error") for s in summary_list)
    if any_ok and not any_issue:
        overall_status = "success"
    elif any_ok or total_saved > 0:
        overall_status = "partial"
    else:
        overall_status = "partial" if any(s["status"] == "blocked" for s in summary_list) else "error"

    finished_at = datetime.now(timezone.utc).isoformat()
    run_record = record_scrape_run(
        started_at=started_at,
        finished_at=finished_at,
        status=overall_status,
        total_found=total_found,
        total_saved=total_saved,
        portal_summary=summary_list,
        db_path=db_path,
    )
    logger.info(
        "Coleta finalizada (%s): %d encontradas, %d salvas.",
        overall_status,
        total_found,
        total_saved,
    )
    return run_record


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    result = asyncio.run(run_portal_scrape())
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
