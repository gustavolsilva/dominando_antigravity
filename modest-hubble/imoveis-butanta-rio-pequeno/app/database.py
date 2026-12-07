from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.auth import build_whatsapp_url, normalize_whatsapp
from app.config import DATA_DIR, DB_PATH, UPLOADS_DIR
from app.uploads import delete_uploaded_file


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    target = db_path or DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _ensure_property_columns(conn: sqlite3.Connection) -> None:
    """Migra bancos existentes adicionando colunas de rastreio de portais."""
    existing_cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(properties)").fetchall()
    }
    migrations = [
        ("source_type", "TEXT NOT NULL DEFAULT 'anunciante'"),
        ("source_portal", "TEXT NOT NULL DEFAULT ''"),
        ("external_url", "TEXT NOT NULL DEFAULT ''"),
        ("last_scraped_at", "TEXT NOT NULL DEFAULT ''"),
    ]
    for col_name, col_def in migrations:
        if col_name not in existing_cols:
            conn.execute(f"ALTER TABLE properties ADD COLUMN {col_name} {col_def};")


def init_db(db_path: Path | None = None) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                whatsapp TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS properties (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                transaction_type TEXT NOT NULL CHECK(transaction_type IN ('venda', 'aluguel')),
                property_type TEXT NOT NULL,
                region TEXT NOT NULL,
                neighborhood TEXT NOT NULL,
                address_hint TEXT NOT NULL DEFAULT '',
                price REAL NOT NULL,
                iptu REAL NOT NULL DEFAULT 0,
                condo_fee REAL NOT NULL DEFAULT 0,
                area_sqm REAL NOT NULL DEFAULT 0,
                bedrooms INTEGER NOT NULL DEFAULT 0,
                suites INTEGER NOT NULL DEFAULT 0,
                bathrooms INTEGER NOT NULL DEFAULT 0,
                parking_spaces INTEGER NOT NULL DEFAULT 0,
                amenities TEXT NOT NULL DEFAULT '[]',
                description TEXT NOT NULL DEFAULT '',
                contact_whatsapp TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'disponivel' CHECK(status IN ('disponivel', 'vendido', 'alugado')),
                source_type TEXT NOT NULL DEFAULT 'anunciante',
                source_portal TEXT NOT NULL DEFAULT '',
                external_url TEXT NOT NULL DEFAULT '',
                last_scraped_at TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS property_photos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                property_id INTEGER NOT NULL,
                file_url TEXT NOT NULL,
                is_cover INTEGER NOT NULL DEFAULT 0,
                sort_order INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (property_id) REFERENCES properties(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS scrape_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                started_at TEXT NOT NULL,
                finished_at TEXT NOT NULL,
                status TEXT NOT NULL,
                total_found INTEGER NOT NULL DEFAULT 0,
                total_saved INTEGER NOT NULL DEFAULT 0,
                portal_summary TEXT NOT NULL DEFAULT '[]'
            );

            CREATE INDEX IF NOT EXISTS idx_properties_region ON properties(region);
            CREATE INDEX IF NOT EXISTS idx_properties_neighborhood ON properties(neighborhood);
            CREATE INDEX IF NOT EXISTS idx_properties_transaction ON properties(transaction_type);
            CREATE INDEX IF NOT EXISTS idx_properties_status ON properties(status);
            CREATE INDEX IF NOT EXISTS idx_photos_property ON property_photos(property_id);
            """
        )
        _ensure_property_columns(conn)
        conn.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_properties_external_url
            ON properties(external_url)
            WHERE external_url != '';
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_properties_source_type ON properties(source_type);"
        )


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

def create_user(
    name: str,
    email: str,
    whatsapp: str,
    password_hash: str,
    db_path: Path | None = None,
) -> dict[str, Any]:
    now = _utc_now()
    clean_email = email.strip().lower()
    clean_whatsapp = normalize_whatsapp(whatsapp)
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO users (name, email, whatsapp, password_hash, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (name.strip(), clean_email, clean_whatsapp, password_hash, now),
        )
        user_id = cur.lastrowid
        row = conn.execute(
            "SELECT id, name, email, whatsapp, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    return dict(row)


def get_user_by_email(email: str, db_path: Path | None = None) -> dict[str, Any] | None:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (email.strip().lower(),),
        ).fetchone()
    return dict(row) if row else None


def get_user_by_id(user_id: int, db_path: Path | None = None) -> dict[str, Any] | None:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT id, name, email, whatsapp, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    return dict(row) if row else None


# ---------------------------------------------------------------------------
# Properties
# ---------------------------------------------------------------------------

def _serialize_property(
    row: sqlite3.Row,
    photos: list[dict[str, Any]],
) -> dict[str, Any]:
    item = dict(row)
    try:
        item["amenities"] = json.loads(item.get("amenities") or "[]")
    except json.JSONDecodeError:
        item["amenities"] = []

    item["photos"] = photos
    cover = next((p["file_url"] for p in photos if p["is_cover"]), None)
    if not cover and photos:
        cover = photos[0]["file_url"]
    item["cover_photo"] = cover

    effective_phone = item.get("contact_whatsapp") or item.get("owner_whatsapp") or ""
    item["effective_whatsapp"] = normalize_whatsapp(effective_phone)
    item["whatsapp_url"] = build_whatsapp_url(
        effective_phone,
        title=item["title"],
        transaction_type=item["transaction_type"],
        neighborhood=item["neighborhood"],
        region=item["region"],
        price=float(item["price"]),
    )

    price_val = float(item.get("price") or 0)
    condo_val = float(item.get("condo_fee") or 0)
    iptu_val = float(item.get("iptu") or 0)
    monthly_extra = round(condo_val + iptu_val, 2)
    item["monthly_extra_costs"] = monthly_extra
    item["total_monthly_cost"] = (
        round(price_val + monthly_extra, 2)
        if item.get("transaction_type") == "aluguel"
        else monthly_extra
    )
    return item


def _fetch_photos_map(
    conn: sqlite3.Connection,
    property_ids: list[int],
) -> dict[int, list[dict[str, Any]]]:
    if not property_ids:
        return {}
    placeholders = ",".join("?" for _ in property_ids)
    rows = conn.execute(
        f"""
        SELECT id, property_id, file_url, is_cover, sort_order, created_at
        FROM property_photos
        WHERE property_id IN ({placeholders})
        ORDER BY is_cover DESC, sort_order ASC, id ASC
        """,
        property_ids,
    ).fetchall()
    result: dict[int, list[dict[str, Any]]] = {pid: [] for pid in property_ids}
    for r in rows:
        result[r["property_id"]].append(
            {
                "id": r["id"],
                "property_id": r["property_id"],
                "file_url": r["file_url"],
                "is_cover": bool(r["is_cover"]),
                "sort_order": r["sort_order"],
                "created_at": r["created_at"],
            }
        )
    return result


def list_properties(
    *,
    transaction_type: str | None = None,
    region: str | None = None,
    neighborhood: str | None = None,
    property_type: str | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    min_bedrooms: int | None = None,
    min_parking: int | None = None,
    status: str | None = "disponivel",
    source_type: str | None = None,
    source_portal: str | None = None,
    search: str | None = None,
    owner_id: int | None = None,
    sort: str = "recent",
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []

    if transaction_type:
        clauses.append("p.transaction_type = ?")
        params.append(transaction_type)
    if region:
        clauses.append("p.region = ?")
        params.append(region)
    if neighborhood:
        clauses.append("p.neighborhood = ?")
        params.append(neighborhood)
    if property_type:
        clauses.append("p.property_type = ?")
        params.append(property_type)
    if min_price is not None:
        clauses.append("p.price >= ?")
        params.append(min_price)
    if max_price is not None:
        clauses.append("p.price <= ?")
        params.append(max_price)
    if min_bedrooms is not None:
        clauses.append("p.bedrooms >= ?")
        params.append(min_bedrooms)
    if min_parking is not None:
        clauses.append("p.parking_spaces >= ?")
        params.append(min_parking)
    if status and status != "all":
        clauses.append("p.status = ?")
        params.append(status)
    if source_type and source_type != "all":
        clauses.append("p.source_type = ?")
        params.append(source_type)
    if source_portal:
        clauses.append("p.source_portal = ?")
        params.append(source_portal)
    if owner_id is not None:
        clauses.append("p.user_id = ?")
        params.append(owner_id)
    if search:
        term = f"%{search.strip()}%"
        clauses.append(
            "(p.title LIKE ? OR p.description LIKE ? OR p.neighborhood LIKE ? OR p.address_hint LIKE ? OR p.amenities LIKE ? OR p.source_portal LIKE ?)"
        )
        params.extend([term, term, term, term, term, term])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    order_map = {
        "recent": "p.created_at DESC, p.id DESC",
        "price_asc": "p.price ASC, p.id DESC",
        "price_desc": "p.price DESC, p.id DESC",
        "area_desc": "p.area_sqm DESC, p.id DESC",
    }
    order_sql = order_map.get(sort, order_map["recent"])

    with get_connection(db_path) as conn:
        rows = conn.execute(
            f"""
            SELECT p.*, u.name AS owner_name, u.whatsapp AS owner_whatsapp
            FROM properties p
            JOIN users u ON u.id = p.user_id
            {where_sql}
            ORDER BY {order_sql}
            """,
            params,
        ).fetchall()
        prop_ids = [r["id"] for r in rows]
        photos_map = _fetch_photos_map(conn, prop_ids)

    return [_serialize_property(r, photos_map.get(r["id"], [])) for r in rows]


def get_property_by_id(property_id: int, db_path: Path | None = None) -> dict[str, Any] | None:
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT p.*, u.name AS owner_name, u.whatsapp AS owner_whatsapp
            FROM properties p
            JOIN users u ON u.id = p.user_id
            WHERE p.id = ?
            """,
            (property_id,),
        ).fetchone()
        if not row:
            return None
        photos_map = _fetch_photos_map(conn, [property_id])
    return _serialize_property(row, photos_map.get(property_id, []))


def create_property(
    *,
    user_id: int,
    title: str,
    transaction_type: str,
    property_type: str,
    region: str,
    neighborhood: str,
    address_hint: str,
    price: float,
    iptu: float,
    condo_fee: float,
    area_sqm: float,
    bedrooms: int,
    suites: int,
    bathrooms: int,
    parking_spaces: int,
    amenities: list[str],
    description: str,
    contact_whatsapp: str,
    status: str = "disponivel",
    source_type: str = "anunciante",
    source_portal: str = "",
    external_url: str = "",
    last_scraped_at: str = "",
    photo_urls: list[str] | None = None,
    cover_index: int = 0,
    db_path: Path | None = None,
) -> dict[str, Any]:
    now = _utc_now()
    clean_phone = normalize_whatsapp(contact_whatsapp)
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO properties (
                user_id, title, transaction_type, property_type, region, neighborhood,
                address_hint, price, iptu, condo_fee, area_sqm, bedrooms, suites,
                bathrooms, parking_spaces, amenities, description, contact_whatsapp,
                status, source_type, source_portal, external_url, last_scraped_at,
                created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                title.strip(),
                transaction_type,
                property_type,
                region,
                neighborhood,
                address_hint.strip(),
                price,
                iptu,
                condo_fee,
                area_sqm,
                bedrooms,
                suites,
                bathrooms,
                parking_spaces,
                json.dumps(amenities, ensure_ascii=False),
                description.strip(),
                clean_phone,
                status,
                source_type,
                source_portal.strip(),
                external_url.strip(),
                last_scraped_at,
                now,
                now,
            ),
        )
        property_id = cur.lastrowid

        urls = photo_urls or []
        safe_cover = cover_index if 0 <= cover_index < len(urls) else 0
        for idx, url in enumerate(urls):
            conn.execute(
                """
                INSERT INTO property_photos (property_id, file_url, is_cover, sort_order, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (property_id, url, 1 if idx == safe_cover else 0, idx, now),
            )

    prop = get_property_by_id(property_id, db_path=db_path)
    assert prop is not None
    return prop


def upsert_scraped_property(
    *,
    user_id: int,
    title: str,
    transaction_type: str,
    property_type: str,
    region: str,
    neighborhood: str,
    address_hint: str,
    price: float,
    iptu: float,
    condo_fee: float,
    area_sqm: float,
    bedrooms: int,
    suites: int,
    bathrooms: int,
    parking_spaces: int,
    amenities: list[str],
    description: str,
    contact_whatsapp: str,
    source_portal: str,
    external_url: str,
    photo_urls: list[str] | None = None,
    db_path: Path | None = None,
) -> tuple[dict[str, Any], bool]:
    """Insere ou atualiza um imóvel coletado de portal externo. Retorna (imóvel, is_new)."""
    now = _utc_now()
    clean_url = external_url.strip()
    clean_phone = normalize_whatsapp(contact_whatsapp)

    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT id FROM properties WHERE external_url = ?",
            (clean_url,),
        ).fetchone()

        if existing:
            prop_id = int(existing["id"])
            conn.execute(
                """
                UPDATE properties
                SET title = ?, transaction_type = ?, property_type = ?, region = ?,
                    neighborhood = ?, address_hint = ?, price = ?, iptu = ?, condo_fee = ?,
                    area_sqm = ?, bedrooms = ?, suites = ?, bathrooms = ?, parking_spaces = ?,
                    amenities = ?, description = ?, contact_whatsapp = ?, source_portal = ?,
                    last_scraped_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    title.strip(),
                    transaction_type,
                    property_type,
                    region,
                    neighborhood,
                    address_hint.strip(),
                    price,
                    iptu,
                    condo_fee,
                    area_sqm,
                    bedrooms,
                    suites,
                    bathrooms,
                    parking_spaces,
                    json.dumps(amenities, ensure_ascii=False),
                    description.strip(),
                    clean_phone,
                    source_portal.strip(),
                    now,
                    now,
                    prop_id,
                ),
            )
            if photo_urls:
                existing_photo_urls = {
                    r["file_url"]
                    for r in conn.execute(
                        "SELECT file_url FROM property_photos WHERE property_id = ?",
                        (prop_id,),
                    ).fetchall()
                }
                has_photos = len(existing_photo_urls) > 0
                for idx, url in enumerate(photo_urls[:6]):
                    if url and url not in existing_photo_urls:
                        conn.execute(
                            """
                            INSERT INTO property_photos (property_id, file_url, is_cover, sort_order, created_at)
                            VALUES (?, ?, ?, ?, ?)
                            """,
                            (prop_id, url, 1 if (not has_photos and idx == 0) else 0, idx, now),
                        )
                        existing_photo_urls.add(url)
                        has_photos = True
            prop = get_property_by_id(prop_id, db_path=db_path)
            assert prop is not None
            return prop, False

    prop = create_property(
        user_id=user_id,
        title=title,
        transaction_type=transaction_type,
        property_type=property_type,
        region=region,
        neighborhood=neighborhood,
        address_hint=address_hint,
        price=price,
        iptu=iptu,
        condo_fee=condo_fee,
        area_sqm=area_sqm,
        bedrooms=bedrooms,
        suites=suites,
        bathrooms=bathrooms,
        parking_spaces=parking_spaces,
        amenities=amenities,
        description=description,
        contact_whatsapp=clean_phone,
        status="disponivel",
        source_type="portal",
        source_portal=source_portal,
        external_url=clean_url,
        last_scraped_at=now,
        photo_urls=(photo_urls or [])[:6],
        cover_index=0,
        db_path=db_path,
    )
    return prop, True


def update_property(
    property_id: int,
    updates: dict[str, Any],
    db_path: Path | None = None,
) -> dict[str, Any] | None:
    allowed_fields = {
        "title",
        "transaction_type",
        "property_type",
        "region",
        "neighborhood",
        "address_hint",
        "price",
        "iptu",
        "condo_fee",
        "area_sqm",
        "bedrooms",
        "suites",
        "bathrooms",
        "parking_spaces",
        "amenities",
        "description",
        "contact_whatsapp",
        "status",
    }
    set_clauses: list[str] = []
    params: list[Any] = []

    for key, value in updates.items():
        if key not in allowed_fields:
            continue
        if key == "amenities":
            value = json.dumps(value, ensure_ascii=False)
        elif key == "contact_whatsapp":
            value = normalize_whatsapp(value)
        elif isinstance(value, str):
            value = value.strip()
        set_clauses.append(f"{key} = ?")
        params.append(value)

    if not set_clauses:
        return get_property_by_id(property_id, db_path=db_path)

    set_clauses.append("updated_at = ?")
    params.append(_utc_now())
    params.append(property_id)

    with get_connection(db_path) as conn:
        conn.execute(
            f"UPDATE properties SET {', '.join(set_clauses)} WHERE id = ?",
            params,
        )
    return get_property_by_id(property_id, db_path=db_path)


def delete_property(property_id: int, db_path: Path | None = None) -> bool:
    with get_connection(db_path) as conn:
        photos = conn.execute(
            "SELECT file_url FROM property_photos WHERE property_id = ?",
            (property_id,),
        ).fetchall()
        cur = conn.execute("DELETE FROM properties WHERE id = ?", (property_id,))
        deleted = cur.rowcount > 0

    if deleted:
        for row in photos:
            delete_uploaded_file(row["file_url"])
    return deleted


def add_property_photos(
    property_id: int,
    photo_urls: list[str],
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    now = _utc_now()
    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT COUNT(*) AS cnt, COALESCE(MAX(sort_order), -1) AS max_order FROM property_photos WHERE property_id = ?",
            (property_id,),
        ).fetchone()
        has_any = existing["cnt"] > 0
        next_order = int(existing["max_order"]) + 1

        for idx, url in enumerate(photo_urls):
            is_cover = 1 if (not has_any and idx == 0) else 0
            conn.execute(
                """
                INSERT INTO property_photos (property_id, file_url, is_cover, sort_order, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (property_id, url, is_cover, next_order + idx, now),
            )
        photos_map = _fetch_photos_map(conn, [property_id])
    return photos_map.get(property_id, [])


def set_cover_photo(property_id: int, photo_id: int, db_path: Path | None = None) -> bool:
    with get_connection(db_path) as conn:
        exists = conn.execute(
            "SELECT id FROM property_photos WHERE id = ? AND property_id = ?",
            (photo_id, property_id),
        ).fetchone()
        if not exists:
            return False
        conn.execute(
            "UPDATE property_photos SET is_cover = 0 WHERE property_id = ?",
            (property_id,),
        )
        conn.execute(
            "UPDATE property_photos SET is_cover = 1 WHERE id = ? AND property_id = ?",
            (photo_id, property_id),
        )
    return True


def delete_property_photo(property_id: int, photo_id: int, db_path: Path | None = None) -> bool:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT file_url, is_cover FROM property_photos WHERE id = ? AND property_id = ?",
            (photo_id, property_id),
        ).fetchone()
        if not row:
            return False
        conn.execute(
            "DELETE FROM property_photos WHERE id = ? AND property_id = ?",
            (photo_id, property_id),
        )
        if row["is_cover"]:
            next_photo = conn.execute(
                "SELECT id FROM property_photos WHERE property_id = ? ORDER BY sort_order ASC, id ASC LIMIT 1",
                (property_id,),
            ).fetchone()
            if next_photo:
                conn.execute(
                    "UPDATE property_photos SET is_cover = 1 WHERE id = ?",
                    (next_photo["id"],),
                )
    delete_uploaded_file(row["file_url"])
    return True


def count_properties(db_path: Path | None = None) -> int:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM properties").fetchone()
    return int(row["cnt"])


# ---------------------------------------------------------------------------
# Scrape runs history
# ---------------------------------------------------------------------------

def record_scrape_run(
    *,
    started_at: str,
    finished_at: str,
    status: str,
    total_found: int,
    total_saved: int,
    portal_summary: list[dict[str, Any]],
    db_path: Path | None = None,
) -> dict[str, Any]:
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO scrape_runs (started_at, finished_at, status, total_found, total_saved, portal_summary)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                started_at,
                finished_at,
                status,
                total_found,
                total_saved,
                json.dumps(portal_summary, ensure_ascii=False),
            ),
        )
        run_id = cur.lastrowid
        row = conn.execute("SELECT * FROM scrape_runs WHERE id = ?", (run_id,)).fetchone()
    data = dict(row)
    data["portal_summary"] = json.loads(data["portal_summary"])
    return data


def get_latest_scrape_runs(limit: int = 5, db_path: Path | None = None) -> list[dict[str, Any]]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM scrape_runs ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    result = []
    for r in rows:
        item = dict(r)
        try:
            item["portal_summary"] = json.loads(item["portal_summary"] or "[]")
        except json.JSONDecodeError:
            item["portal_summary"] = []
        result.append(item)
    return result
