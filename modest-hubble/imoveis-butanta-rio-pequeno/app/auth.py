from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from urllib.parse import quote

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.config import SECRET_KEY, SESSION_MAX_AGE_SECONDS

_serializer = URLSafeTimedSerializer(SECRET_KEY, salt="casas-brp-auth")
_PBKDF2_ITERATIONS = 120_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        _PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, iter_str, salt, expected_hex = stored_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
    except ValueError:
        return False

    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    )
    return hmac.compare_digest(dk.hex(), expected_hex)


def create_session_token(user_id: int) -> str:
    return _serializer.dumps({"uid": user_id})


def decode_session_token(token: str) -> int | None:
    if not token:
        return None
    try:
        data = _serializer.loads(token, max_age=SESSION_MAX_AGE_SECONDS)
        uid = data.get("uid")
        return int(uid) if uid is not None else None
    except (BadSignature, SignatureExpired, ValueError, TypeError):
        return None


def normalize_whatsapp(phone: str | None) -> str:
    """Retorna somente dígitos no padrão internacional brasileiro (55 + DDD + número)."""
    if not phone:
        return ""
    digits = re.sub(r"\D+", "", phone)
    if not digits:
        return ""
    if digits.startswith("0"):
        digits = digits.lstrip("0")
    if len(digits) in (10, 11):
        digits = f"55{digits}"
    return digits


def format_brl(value: float) -> str:
    formatted = f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if formatted.endswith(",00"):
        formatted = formatted[:-3]
    return f"R$ {formatted}"


def build_whatsapp_url(
    phone: str | None,
    *,
    title: str,
    transaction_type: str,
    neighborhood: str,
    region: str,
    price: float,
) -> str:
    normalized = normalize_whatsapp(phone)
    if not normalized:
        return ""
    finalidade = "venda" if transaction_type == "venda" else "aluguel"
    preco_fmt = format_brl(price)
    if transaction_type == "aluguel":
        preco_fmt = f"{preco_fmt}/mês"
    message = (
        f"Olá! Vi o imóvel \"{title}\" ({finalidade}) no bairro {neighborhood} "
        f"({region}, São Paulo) anunciado por {preco_fmt} no portal Casas Butantã & Rio Pequeno "
        f"e gostaria de mais informações."
    )
    return f"https://wa.me/{normalized}?text={quote(message)}"
