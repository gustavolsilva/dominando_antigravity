from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
APP_DIR = BASE_DIR / "app"
DATA_DIR = Path(os.getenv("APP_DATA_DIR", str(BASE_DIR / "data")))
DB_PATH = Path(os.getenv("APP_DB_PATH", str(DATA_DIR / "imoveis.db")))
UPLOADS_DIR = Path(os.getenv("APP_UPLOADS_DIR", str(BASE_DIR / "uploads")))
STATIC_DIR = APP_DIR / "static"
TEMPLATES_DIR = APP_DIR / "templates"

SECRET_KEY = os.getenv(
    "APP_SECRET_KEY",
    "dev-secret-key-casas-butanta-rio-pequeno-sp-change-me",
)
SESSION_COOKIE_NAME = "casas_brp_session"
SESSION_MAX_AGE_SECONDS = 60 * 60 * 24 * 7  # 7 dias

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_IMAGE_CONTENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
}
MAX_IMAGE_SIZE_BYTES = 8 * 1024 * 1024  # 8 MB por imagem
MAX_PHOTOS_PER_PROPERTY = 12

# Configurações do Web Scraper (de 2 em 2 horas)
PORTAL_CONTACT_WHATSAPP = os.getenv("PORTAL_CONTACT_WHATSAPP", "11998423100")
ENABLE_SCRAPER_SCHEDULER = os.getenv("ENABLE_SCRAPER_SCHEDULER", "1").lower() in {"1", "true", "yes"}
SCRAPER_INTERVAL_HOURS = 2
SCRAPER_TIMEZONE = "America/Sao_Paulo"
PORTAL_SYSTEM_EMAIL = "portais@butantariopequeno.com.br"
PORTAL_SYSTEM_NAME = "Agregador de Portais • Butantã & Rio Pequeno"

REGIONS_NEIGHBORHOODS: dict[str, list[str]] = {
    "Butantã": [
        "Butantã",
        "Jardim Bonfiglioli",
        "Jardim Peri Peri",
        "Jardim Previdência",
        "Vila Gomes",
        "Vila Indiana",
        "Jardim Rizzo",
        "Jardim Rolinópolis",
        "City Butantã",
        "Caxingui",
        "Vila Pirajussara",
        "Jardim Christie",
    ],
    "Rio Pequeno": [
        "Rio Pequeno",
        "Vila São Francisco",
        "Jardim Esmeralda",
        "Jardim Ester",
        "Jardim Ester Yolanda",
        "Parque dos Príncipes",
        "Jardim Adalgisa",
        "Vila Polopoli",
        "Jardim D'Abril",
        "Jardim Rio Pequeno",
        "Vila Domingos",
        "Jardim Sarah",
    ],
}

PROPERTY_TYPES: list[str] = [
    "Casa Térrea",
    "Sobrado",
    "Casa em Condomínio",
    "Casa de Vila",
    "Apartamento",
    "Cobertura",
    "Studio / Kitnet",
]

TRANSACTION_TYPES: list[str] = ["venda", "aluguel"]

PROPERTY_STATUSES: list[str] = ["disponivel", "vendido", "alugado"]

AMENITIES_LIST: list[str] = [
    "Quintal",
    "Churrasqueira",
    "Área Gourmet",
    "Piscina",
    "Jardim",
    "Varanda / Sacada",
    "Elevador",
    "Academia",
    "Salão de Festas",
    "Aceita Pets",
    "Mobiliada",
    "Portaria 24h",
    "Próximo ao Metrô Butantã",
    "Próximo à USP",
    "Home Office",
    "Energia Solar",
]
