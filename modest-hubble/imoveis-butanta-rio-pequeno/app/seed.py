from __future__ import annotations

from pathlib import Path

from app.auth import hash_password
from app.database import create_user, get_user_by_email

DEMO_USER_EMAIL = "corretor@butantariopequeno.com.br"
DEMO_USER_PASSWORD = "Demo@2026"
DEMO_USER_NAME = "Imobiliária Butantã & Rio Pequeno"
DEMO_USER_WHATSAPP = "11998423100"


def seed_database(db_path: Path | None = None) -> None:
    """Garante apenas a conta de anunciante demo para acesso ao painel (sem imóveis mockados)."""
    user = get_user_by_email(DEMO_USER_EMAIL, db_path=db_path)
    if not user:
        create_user(
            name=DEMO_USER_NAME,
            email=DEMO_USER_EMAIL,
            whatsapp=DEMO_USER_WHATSAPP,
            password_hash=hash_password(DEMO_USER_PASSWORD),
            db_path=db_path,
        )
