from __future__ import annotations

import asyncio
import importlib
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_imoveis.db"
    uploads_dir = tmp_path / "uploads"
    monkeypatch.setenv("APP_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("APP_DB_PATH", str(db_file))
    monkeypatch.setenv("APP_UPLOADS_DIR", str(uploads_dir))
    monkeypatch.setenv("ENABLE_SCRAPER_SCHEDULER", "0")

    import app.config as config_mod
    import app.database as db_mod
    import app.main as main_mod
    import app.uploads as uploads_mod

    importlib.reload(config_mod)
    importlib.reload(uploads_mod)
    importlib.reload(db_mod)
    importlib.reload(main_mod)

    with TestClient(main_mod.app) as test_client:
        yield test_client


def test_homepage_no_mocked_properties_and_apartments_in_meta(client: TestClient):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Butantã" in resp.text

    meta = client.get("/api/meta").json()
    assert "Butantã" in meta["regions"]
    assert "Rio Pequeno" in meta["regions"]
    assert "Apartamento" in meta["property_types"]
    assert "Cobertura" in meta["property_types"]
    assert "Studio / Kitnet" in meta["property_types"]

    # Sem imóveis mockados no banco inicial
    props = client.get("/api/properties").json()
    assert props["total"] == 0


def test_register_create_apartment_with_condo_costs_and_whatsapp(client: TestClient):
    unauth = client.post("/api/properties", data={"title": "Teste"})
    assert unauth.status_code == 401

    reg = client.post(
        "/api/auth/register",
        json={
            "name": "Carlos Corretor",
            "email": "carlos@butanta.com.br",
            "whatsapp": "(11) 98765-4321",
            "password": "SenhaForte123",
        },
    )
    assert reg.status_code == 201
    assert reg.json()["user"]["whatsapp"] == "5511987654321"

    fake_jpg = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"
    fake_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    create_resp = client.post(
        "/api/properties",
        data={
            "title": "Apartamento Moderno com Varanda no Jardim Bonfiglioli",
            "transaction_type": "aluguel",
            "property_type": "Apartamento",
            "region": "Butantã",
            "neighborhood": "Jardim Bonfiglioli",
            "address_hint": "A 8 min do Metrô Butantã",
            "price": "3200",
            "iptu": "180",
            "condo_fee": "620",
            "area_sqm": "78",
            "bedrooms": "2",
            "suites": "1",
            "bathrooms": "2",
            "parking_spaces": "1",
            "amenities": json.dumps(["Varanda / Sacada", "Elevador", "Aceita Pets"]),
            "description": "Apartamento iluminado próximo à USP.",
            "contact_whatsapp": "",
            "cover_index": "1",
        },
        files=[
            ("photos", ("sala.jpg", fake_jpg, "image/jpeg")),
            ("photos", ("varanda.png", fake_png, "image/png")),
        ],
    )
    assert create_resp.status_code == 201
    prop = create_resp.json()
    assert prop["property_type"] == "Apartamento"
    assert prop["condo_fee"] == 620.0
    assert prop["iptu"] == 180.0
    assert prop["monthly_extra_costs"] == 800.0
    assert prop["total_monthly_cost"] == 4000.0
    assert len(prop["photos"]) == 2
    assert prop["cover_photo"].endswith(".png")
    assert prop["whatsapp_url"].startswith("https://wa.me/5511987654321?text=")

    # Filtrar por Apartamento e região Butantã
    filtered = client.get(
        "/api/properties",
        params={"region": "Butantã", "property_type": "Apartamento", "transaction_type": "aluguel"},
    ).json()
    assert filtered["total"] == 1

    # Alterar status para alugado -> sai da listagem 'disponivel'
    prop_id = prop["id"]
    status_resp = client.patch(f"/api/properties/{prop_id}/status", json={"status": "alugado"})
    assert status_resp.status_code == 200
    assert client.get("/api/properties").json()["total"] == 0
    assert client.get("/api/my-properties").json()["total"] == 1

    # Excluir imóvel
    assert client.delete(f"/api/properties/{prop_id}").status_code == 200
    assert client.get(f"/api/properties/{prop_id}").status_code == 404


def test_reject_invalid_photo_format(client: TestClient):
    client.post(
        "/api/auth/register",
        json={
            "name": "Ana",
            "email": "ana@riopequeno.com.br",
            "whatsapp": "11911112222",
            "password": "Password123",
        },
    )
    resp = client.post(
        "/api/properties",
        data={
            "title": "Apartamento no Jardim Adalgisa",
            "transaction_type": "aluguel",
            "property_type": "Apartamento",
            "region": "Rio Pequeno",
            "neighborhood": "Jardim Adalgisa",
            "price": "2800",
        },
        files=[("photos", ("arquivo.txt", b"nao-e-imagem", "text/plain"))],
    )
    assert resp.status_code == 400


def test_scraper_apartments_condo_iptu_blocked_and_deduplication(tmp_path: Path):
    from app.database import list_properties
    from app.scraper import PortalTarget, run_portal_scrape

    db_file = tmp_path / "scraper_test.db"

    json_ld_html = """
    <html><head>
    <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@type": "ItemList",
      "itemListElement": [
        {
          "@type": "ListItem",
          "position": 1,
          "item": {
            "@type": "Apartment",
            "name": "Apartamento 2 quartos no Jardim Bonfiglioli",
            "url": "https://portal-a.example.com/imovel/101",
            "description": "Apartamento amplo com 2 quartos, Condomínio R$ 750 e IPTU R$ 150 no Jardim Bonfiglioli.",
            "image": "https://portal-a.example.com/img/101.jpg",
            "numberOfRooms": 2,
            "numberOfBathroomsTotal": 2,
            "floorSize": {"@type": "QuantitativeValue", "value": 68},
            "offers": {"@type": "Offer", "price": 540000}
          }
        }
      ]
    }
    </script>
    </head><body></body></html>
    """

    html_cards_page = """
    <html><body>
      <article class="property-card">
        <a href="/imovel/202">
          <img src="https://portal-b.example.com/img/202.jpg" />
          <h3>Apartamento com varanda na Vila São Francisco</h3>
          <span>Aluguel R$ 2.900</span>
          <span>Cond. R$ 680 • IPTU R$ 120</span>
          <span>72 m² • 2 quartos • 2 banheiros • 1 vaga</span>
        </a>
      </article>
    </body></html>
    """

    def handler(request: httpx.Request) -> httpx.Response:
        if "portal-a" in str(request.url):
            return httpx.Response(200, text=json_ld_html)
        if "portal-b" in str(request.url):
            return httpx.Response(200, text=html_cards_page)
        return httpx.Response(403, text="<html><title>Attention Required! | Cloudflare</title></html>")

    transport = httpx.MockTransport(handler)
    targets = [
        PortalTarget("Portal A", "Butantã", "venda", "https://portal-a.example.com/butanta", default_property_type="Apartamento"),
        PortalTarget("Portal B", "Rio Pequeno", "aluguel", "https://portal-b.example.com/rio-pequeno", default_property_type="Apartamento"),
        PortalTarget("Portal Bloqueado", "Butantã", "venda", "https://blocked.example.com/butanta"),
    ]

    run1 = asyncio.run(run_portal_scrape(targets=targets, db_path=db_file, transport=transport))
    assert run1["status"] == "partial"
    assert run1["total_found"] == 2
    assert run1["total_saved"] == 2

    portal_props = list_properties(source_type="portal", db_path=db_file)
    assert len(portal_props) == 2
    by_portal = {p["source_portal"]: p for p in portal_props}

    apt_a = by_portal["Portal A"]
    assert apt_a["property_type"] == "Apartamento"
    assert apt_a["condo_fee"] == 750.0
    assert apt_a["iptu"] == 150.0
    assert apt_a["monthly_extra_costs"] == 900.0
    assert apt_a["total_monthly_cost"] == 900.0

    apt_b = by_portal["Portal B"]
    assert apt_b["property_type"] == "Apartamento"
    assert apt_b["price"] == 2900.0
    assert apt_b["condo_fee"] == 680.0
    assert apt_b["iptu"] == 120.0
    assert apt_b["total_monthly_cost"] == 3700.0

    # Rodar novamente não duplica
    asyncio.run(run_portal_scrape(targets=targets, db_path=db_file, transport=transport))
    assert len(list_properties(source_type="portal", db_path=db_file)) == 2


def test_scraper_status_and_source_filter_api(client: TestClient):
    status_resp = client.get("/api/scraper/status")
    assert status_resp.status_code == 200
    data = status_resp.json()
    assert data["interval_hours"] == 2
    assert data["timezone"] == "America/Sao_Paulo"
