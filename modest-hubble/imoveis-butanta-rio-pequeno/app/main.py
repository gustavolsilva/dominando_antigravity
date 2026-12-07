from __future__ import annotations

import json
import sqlite3
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from app.auth import (
    create_session_token,
    decode_session_token,
    hash_password,
    normalize_whatsapp,
    verify_password,
)
from app.config import (
    AMENITIES_LIST,
    MAX_PHOTOS_PER_PROPERTY,
    PROPERTY_STATUSES,
    PROPERTY_TYPES,
    REGIONS_NEIGHBORHOODS,
    SCRAPER_INTERVAL_HOURS,
    SCRAPER_TIMEZONE,
    SESSION_COOKIE_NAME,
    SESSION_MAX_AGE_SECONDS,
    STATIC_DIR,
    TEMPLATES_DIR,
    TRANSACTION_TYPES,
    UPLOADS_DIR,
)
from app.database import (
    add_property_photos,
    create_property,
    create_user,
    delete_property,
    delete_property_photo,
    get_latest_scrape_runs,
    get_property_by_id,
    get_user_by_email,
    get_user_by_id,
    init_db,
    list_properties,
    set_cover_photo,
    update_property,
)
from app.scheduler import (
    get_next_run_iso,
    is_scrape_running,
    start_scheduler,
    stop_scheduler,
    trigger_scrape_now,
)
from app.seed import DEMO_USER_EMAIL, DEMO_USER_PASSWORD, seed_database
from app.uploads import save_uploaded_photo


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    seed_database()
    start_scheduler()
    try:
        yield
    finally:
        stop_scheduler()


app = FastAPI(
    title="Casas Butantã & Rio Pequeno",
    description="Portal de venda e aluguel de casas nos bairros das regiões do Butantã e do Rio Pequeno (São Paulo - SP).",
    version="1.0.0",
    lifespan=lifespan,
)

UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


# ---------------------------------------------------------------------------
# Auth dependencies & schemas
# ---------------------------------------------------------------------------

class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=160)
    whatsapp: str = Field(..., min_length=8, max_length=30)
    password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)


class PropertyUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=5, max_length=160)
    transaction_type: str | None = None
    property_type: str | None = None
    region: str | None = None
    neighborhood: str | None = None
    address_hint: str | None = Field(default=None, max_length=200)
    price: float | None = Field(default=None, gt=0)
    iptu: float | None = Field(default=None, ge=0)
    condo_fee: float | None = Field(default=None, ge=0)
    area_sqm: float | None = Field(default=None, ge=0)
    bedrooms: int | None = Field(default=None, ge=0, le=30)
    suites: int | None = Field(default=None, ge=0, le=30)
    bathrooms: int | None = Field(default=None, ge=0, le=30)
    parking_spaces: int | None = Field(default=None, ge=0, le=30)
    amenities: list[str] | None = None
    description: str | None = Field(default=None, max_length=4000)
    contact_whatsapp: str | None = Field(default=None, max_length=30)
    status: str | None = None


class StatusUpdateRequest(BaseModel):
    status: str


def _set_session_cookie(response: Response, user_id: int) -> None:
    token = create_session_token(user_id)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=True,
        samesite="lax",
    )


def get_optional_user(request: Request) -> dict[str, Any] | None:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        return None
    user_id = decode_session_token(token)
    if not user_id:
        return None
    return get_user_by_id(user_id)


def require_user(user: dict[str, Any] | None = Depends(get_optional_user)) -> dict[str, Any]:
    if not user:
        raise HTTPException(status_code=401, detail="Faça login para acessar esta funcionalidade.")
    return user


def _validate_location(region: str, neighborhood: str) -> None:
    if region not in REGIONS_NEIGHBORHOODS:
        raise HTTPException(
            status_code=400,
            detail=f"Região inválida. Escolha entre: {', '.join(REGIONS_NEIGHBORHOODS.keys())}.",
        )
    if neighborhood not in REGIONS_NEIGHBORHOODS[region]:
        raise HTTPException(
            status_code=400,
            detail=f"Bairro '{neighborhood}' não pertence à região '{region}'.",
        )


def _validate_property_enums(
    *,
    transaction_type: str | None = None,
    property_type: str | None = None,
    status: str | None = None,
) -> None:
    if transaction_type is not None and transaction_type not in TRANSACTION_TYPES:
        raise HTTPException(status_code=400, detail="Finalidade inválida. Use 'venda' ou 'aluguel'.")
    if property_type is not None and property_type not in PROPERTY_TYPES:
        raise HTTPException(status_code=400, detail="Tipo de imóvel inválido.")
    if status is not None and status not in PROPERTY_STATUSES:
        raise HTTPException(status_code=400, detail="Status inválido.")


def _parse_amenities_field(raw: str) -> list[str]:
    if not raw or not raw.strip():
        return []
    raw_stripped = raw.strip()
    if raw_stripped.startswith("["):
        try:
            parsed = json.loads(raw_stripped)
            if isinstance(parsed, list):
                return [str(x).strip() for x in parsed if str(x).strip()]
        except json.JSONDecodeError:
            pass
    return [part.strip() for part in raw_stripped.split(",") if part.strip()]


# ---------------------------------------------------------------------------
# Web Page
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "demo_email": DEMO_USER_EMAIL,
            "demo_password": DEMO_USER_PASSWORD,
        },
    )


# ---------------------------------------------------------------------------
# Metadata
# ---------------------------------------------------------------------------

@app.get("/api/meta")
async def get_meta() -> dict[str, Any]:
    return {
        "regions": REGIONS_NEIGHBORHOODS,
        "property_types": PROPERTY_TYPES,
        "transaction_types": TRANSACTION_TYPES,
        "statuses": PROPERTY_STATUSES,
        "amenities": AMENITIES_LIST,
        "max_photos_per_property": MAX_PHOTOS_PER_PROPERTY,
    }


# ---------------------------------------------------------------------------
# Auth API
# ---------------------------------------------------------------------------

@app.post("/api/auth/register", status_code=201)
async def register(payload: RegisterRequest, response: Response) -> dict[str, Any]:
    if "@" not in payload.email or "." not in payload.email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Informe um e-mail válido.")
    if len(normalize_whatsapp(payload.whatsapp)) < 12:
        raise HTTPException(status_code=400, detail="Informe um número de WhatsApp válido com DDD.")

    try:
        user = create_user(
            name=payload.name,
            email=payload.email,
            whatsapp=payload.whatsapp,
            password_hash=hash_password(payload.password),
        )
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="Já existe uma conta cadastrada com este e-mail.")

    _set_session_cookie(response, user["id"])
    return {"user": user}


@app.post("/api/auth/login")
async def login(payload: LoginRequest, response: Response) -> dict[str, Any]:
    user_row = get_user_by_email(payload.email)
    if not user_row or not verify_password(payload.password, user_row["password_hash"]):
        raise HTTPException(status_code=401, detail="E-mail ou senha incorretos.")

    _set_session_cookie(response, user_row["id"])
    return {
        "user": {
            "id": user_row["id"],
            "name": user_row["name"],
            "email": user_row["email"],
            "whatsapp": user_row["whatsapp"],
            "created_at": user_row["created_at"],
        }
    }


@app.post("/api/auth/logout")
async def logout(response: Response) -> dict[str, str]:
    response.delete_cookie(key=SESSION_COOKIE_NAME)
    return {"status": "ok"}


@app.get("/api/auth/me")
async def auth_me(user: dict[str, Any] | None = Depends(get_optional_user)) -> dict[str, Any]:
    return {"user": user}


# ---------------------------------------------------------------------------
# Properties API
# ---------------------------------------------------------------------------

@app.get("/api/properties")
async def api_list_properties(
    transaction_type: str | None = Query(default=None),
    region: str | None = Query(default=None),
    neighborhood: str | None = Query(default=None),
    property_type: str | None = Query(default=None),
    min_price: float | None = Query(default=None, ge=0),
    max_price: float | None = Query(default=None, ge=0),
    min_bedrooms: int | None = Query(default=None, ge=0),
    min_parking: int | None = Query(default=None, ge=0),
    status: str | None = Query(default="disponivel"),
    source_type: str | None = Query(default=None),
    source_portal: str | None = Query(default=None),
    search: str | None = Query(default=None),
    sort: str = Query(default="recent"),
) -> dict[str, Any]:
    items = list_properties(
        transaction_type=transaction_type or None,
        region=region or None,
        neighborhood=neighborhood or None,
        property_type=property_type or None,
        min_price=min_price,
        max_price=max_price,
        min_bedrooms=min_bedrooms,
        min_parking=min_parking,
        status=status or "disponivel",
        source_type=source_type or None,
        source_portal=source_portal or None,
        search=search or None,
        sort=sort,
    )
    return {"items": items, "total": len(items)}


@app.get("/api/scraper/status")
async def api_scraper_status() -> dict[str, Any]:
    runs = get_latest_scrape_runs(limit=5)
    return {
        "interval_hours": SCRAPER_INTERVAL_HOURS,
        "timezone": SCRAPER_TIMEZONE,
        "is_running": is_scrape_running(),
        "next_run_at": get_next_run_iso(),
        "latest_run": runs[0] if runs else None,
        "recent_runs": runs,
    }


@app.post("/api/scraper/run")
async def api_scraper_run() -> dict[str, Any]:
    if is_scrape_running():
        raise HTTPException(status_code=409, detail="Uma coleta já está em andamento. Aguarde alguns segundos.")
    run_record = await trigger_scrape_now()
    return {
        "run": run_record,
        "next_run_at": get_next_run_iso(),
    }


@app.get("/api/my-properties")
async def api_my_properties(user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    items = list_properties(owner_id=user["id"], status="all", sort="recent")
    return {"items": items, "total": len(items)}


@app.get("/api/properties/{property_id}")
async def api_get_property(property_id: int) -> dict[str, Any]:
    prop = get_property_by_id(property_id)
    if not prop:
        raise HTTPException(status_code=404, detail="Imóvel não encontrado.")
    return prop


@app.post("/api/properties", status_code=201)
async def api_create_property(
    user: dict[str, Any] = Depends(require_user),
    title: str = Form(...),
    transaction_type: str = Form(...),
    property_type: str = Form(...),
    region: str = Form(...),
    neighborhood: str = Form(...),
    address_hint: str = Form(""),
    price: float = Form(...),
    iptu: float = Form(0.0),
    condo_fee: float = Form(0.0),
    area_sqm: float = Form(0.0),
    bedrooms: int = Form(0),
    suites: int = Form(0),
    bathrooms: int = Form(0),
    parking_spaces: int = Form(0),
    amenities: str = Form("[]"),
    description: str = Form(""),
    contact_whatsapp: str = Form(""),
    cover_index: int = Form(0),
    photos: list[UploadFile] = File(default=[]),
) -> dict[str, Any]:
    if len(title.strip()) < 5:
        raise HTTPException(status_code=400, detail="O título deve ter pelo menos 5 caracteres.")
    if price <= 0:
        raise HTTPException(status_code=400, detail="O valor do imóvel deve ser maior que zero.")
    _validate_property_enums(transaction_type=transaction_type, property_type=property_type)
    _validate_location(region, neighborhood)

    valid_uploads = [p for p in photos if p and p.filename]
    if len(valid_uploads) > MAX_PHOTOS_PER_PROPERTY:
        raise HTTPException(
            status_code=400,
            detail=f"Envie no máximo {MAX_PHOTOS_PER_PROPERTY} fotos por imóvel.",
        )

    saved_urls: list[str] = []
    for upload in valid_uploads:
        saved_urls.append(await save_uploaded_photo(upload))

    phone_to_save = contact_whatsapp.strip() or user["whatsapp"]
    prop = create_property(
        user_id=user["id"],
        title=title,
        transaction_type=transaction_type,
        property_type=property_type,
        region=region,
        neighborhood=neighborhood,
        address_hint=address_hint,
        price=price,
        iptu=max(0.0, iptu),
        condo_fee=max(0.0, condo_fee),
        area_sqm=max(0.0, area_sqm),
        bedrooms=max(0, bedrooms),
        suites=max(0, suites),
        bathrooms=max(0, bathrooms),
        parking_spaces=max(0, parking_spaces),
        amenities=_parse_amenities_field(amenities),
        description=description,
        contact_whatsapp=phone_to_save,
        photo_urls=saved_urls,
        cover_index=cover_index,
    )
    return prop


@app.put("/api/properties/{property_id}")
async def api_update_property(
    property_id: int,
    payload: PropertyUpdateRequest,
    user: dict[str, Any] = Depends(require_user),
) -> dict[str, Any]:
    existing = get_property_by_id(property_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Imóvel não encontrado.")
    if existing["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Você só pode editar imóveis cadastrados por você.")

    updates = payload.model_dump(exclude_unset=True)
    _validate_property_enums(
        transaction_type=updates.get("transaction_type"),
        property_type=updates.get("property_type"),
        status=updates.get("status"),
    )
    if "region" in updates or "neighborhood" in updates:
        target_region = updates.get("region", existing["region"])
        target_neighborhood = updates.get("neighborhood", existing["neighborhood"])
        _validate_location(target_region, target_neighborhood)

    updated = update_property(property_id, updates)
    assert updated is not None
    return updated


@app.patch("/api/properties/{property_id}/status")
async def api_update_property_status(
    property_id: int,
    payload: StatusUpdateRequest,
    user: dict[str, Any] = Depends(require_user),
) -> dict[str, Any]:
    existing = get_property_by_id(property_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Imóvel não encontrado.")
    if existing["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Você só pode alterar o status dos seus próprios imóveis.")
    _validate_property_enums(status=payload.status)

    updated = update_property(property_id, {"status": payload.status})
    assert updated is not None
    return updated


@app.delete("/api/properties/{property_id}")
async def api_delete_property(
    property_id: int,
    user: dict[str, Any] = Depends(require_user),
) -> dict[str, str]:
    existing = get_property_by_id(property_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Imóvel não encontrado.")
    if existing["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Você só pode excluir imóveis cadastrados por você.")

    delete_property(property_id)
    return {"status": "deleted"}


@app.post("/api/properties/{property_id}/photos", status_code=201)
async def api_add_photos(
    property_id: int,
    photos: list[UploadFile] = File(...),
    user: dict[str, Any] = Depends(require_user),
) -> dict[str, Any]:
    existing = get_property_by_id(property_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Imóvel não encontrado.")
    if existing["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Sem permissão para alterar fotos deste imóvel.")

    valid_uploads = [p for p in photos if p and p.filename]
    if not valid_uploads:
        raise HTTPException(status_code=400, detail="Selecione ao menos uma foto.")
    if len(existing["photos"]) + len(valid_uploads) > MAX_PHOTOS_PER_PROPERTY:
        raise HTTPException(
            status_code=400,
            detail=f"Limite máximo de {MAX_PHOTOS_PER_PROPERTY} fotos por imóvel excedido.",
        )

    saved_urls: list[str] = []
    for upload in valid_uploads:
        saved_urls.append(await save_uploaded_photo(upload))

    updated_photos = add_property_photos(property_id, saved_urls)
    return {"photos": updated_photos}


@app.patch("/api/properties/{property_id}/photos/{photo_id}/cover")
async def api_set_cover_photo(
    property_id: int,
    photo_id: int,
    user: dict[str, Any] = Depends(require_user),
) -> dict[str, Any]:
    existing = get_property_by_id(property_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Imóvel não encontrado.")
    if existing["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Sem permissão para alterar fotos deste imóvel.")

    ok = set_cover_photo(property_id, photo_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Foto não encontrada.")
    refreshed = get_property_by_id(property_id)
    assert refreshed is not None
    return refreshed


@app.delete("/api/properties/{property_id}/photos/{photo_id}")
async def api_delete_photo(
    property_id: int,
    photo_id: int,
    user: dict[str, Any] = Depends(require_user),
) -> dict[str, Any]:
    existing = get_property_by_id(property_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Imóvel não encontrado.")
    if existing["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Sem permissão para excluir fotos deste imóvel.")

    ok = delete_property_photo(property_id, photo_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Foto não encontrada.")
    refreshed = get_property_by_id(property_id)
    assert refreshed is not None
    return refreshed
