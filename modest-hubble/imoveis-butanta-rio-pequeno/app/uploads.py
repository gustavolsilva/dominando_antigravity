from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile

from app.config import (
    ALLOWED_IMAGE_CONTENT_TYPES,
    ALLOWED_IMAGE_EXTENSIONS,
    MAX_IMAGE_SIZE_BYTES,
    UPLOADS_DIR,
)


async def save_uploaded_photo(upload: UploadFile) -> str:
    """Valida e salva uma foto enviada pelo anunciante, retornando a URL pública."""
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

    filename = upload.filename or "foto.jpg"
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Formato de imagem não suportado ({ext or 'desconhecido'}). Use JPG, PNG ou WEBP.",
        )

    if upload.content_type and upload.content_type.lower() not in ALLOWED_IMAGE_CONTENT_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Tipo MIME não suportado ({upload.content_type}). Envie uma imagem JPG, PNG ou WEBP.",
        )

    content = await upload.read()
    if not content:
        raise HTTPException(status_code=400, detail="Arquivo de imagem vazio.")
    if len(content) > MAX_IMAGE_SIZE_BYTES:
        raise HTTPException(
            status_code=400,
            detail="A imagem ultrapassa o limite máximo de 8 MB.",
        )

    safe_name = f"{uuid.uuid4().hex}{ext}"
    destination = UPLOADS_DIR / safe_name
    destination.write_bytes(content)
    return f"/uploads/{safe_name}"


def delete_uploaded_file(file_url: str) -> None:
    """Remove o arquivo físico se pertencer ao diretório de uploads do usuário."""
    if not file_url or not file_url.startswith("/uploads/"):
        return
    filename = Path(file_url).name
    target = (UPLOADS_DIR / filename).resolve()
    try:
        target.relative_to(UPLOADS_DIR.resolve())
    except ValueError:
        return
    if target.is_file():
        target.unlink(missing_ok=True)
