"""Модульные и интеграционные тесты мебельного магазина «Красный стул»."""

from decimal import Decimal
from io import BytesIO
from pathlib import Path

from PIL import Image
from fastapi import UploadFile
from fastapi.testclient import TestClient
import pytest

from backend import i18n, legal, payments, security, shop
from backend.main import app


def test_locales_loaded_and_symmetric():
    assert "ru" in i18n.CATALOGS and "en" in i18n.CATALOGS
    assert set(i18n.CATALOGS["ru"]) == set(i18n.CATALOGS["en"])
    token = i18n.current_language.set("ru")
    try:
        assert i18n.t("site.name") == "Красный стул"
    finally:
        i18n.current_language.reset(token)
    token = i18n.current_language.set("en")
    try:
        assert i18n.t("site.name") == "Red Chair"
    finally:
        i18n.current_language.reset(token)


def test_legal_pages_whitelist():
    for slug in ("terms", "privacy", "cookies", "delivery-returns", "seller"):
        doc = legal.page(slug)
        assert doc is not None
        assert doc["legal_slug"] == slug
    assert legal.page("../etc/passwd") is None
    assert legal.page("unknown") is None


def test_security_validators():
    assert security.phone_number("8 (900) 123-45-67") == "+79001234567"
    assert security.phone_number("+7 999 000 11 22") == "+79990001122"
    with pytest.raises(ValueError):
        security.phone_number("12345")

    assert security.safe_next("/cart?x=1") == "/cart?x=1"
    assert security.safe_next("https://evil.example") == "/"
    assert security.safe_next("//evil.example") == "/"
    assert security.safe_next("/\\evil") == "/"

    assert security.integer("42") == 42
    with pytest.raises(ValueError):
        security.integer("abc")

    assert security.price_value("14990,5") == Decimal("14990.50")
    with pytest.raises(ValueError):
        security.price_value("-10")


@pytest.mark.anyio
async def test_save_photo_converts_to_webp_and_cleans_up():
    buf = BytesIO()
    img = Image.new("RGB", (64, 64), (158, 42, 43))
    img.save(buf, format="PNG")
    buf.seek(0)
    upload = UploadFile(filename="chair.png", file=buf)
    url = await security.save_photo(upload)
    assert url is not None and url.startswith("/static/uploads/") and url.endswith(".webp")
    saved_path = security.FRONTEND_DIR / url.lstrip("/")
    assert saved_path.is_file()
    with Image.open(saved_path) as converted:
        assert converted.format == "WEBP"
    security.remove_unused_photo(url)
    assert not saved_path.exists()


@pytest.mark.anyio
async def test_save_photo_rejects_too_small_image():
    buf = BytesIO()
    Image.new("RGB", (16, 16), (0, 0, 0)).save(buf, format="PNG")
    buf.seek(0)
    upload = UploadFile(filename="tiny.png", file=buf)
    with pytest.raises(ValueError):
        await security.save_photo(upload)


def test_points_limit_and_whole():
    assert shop.whole(Decimal("123.99")) == 123
    assert shop.points_limit(Decimal("10000.00"), 5000) == 3000
    assert shop.points_limit(Decimal("10000.00"), 1200) == 1200
    assert shop.points_limit(Decimal("10000.00"), 0) == 0


def test_payments_settings_requires_test_key(monkeypatch):
    monkeypatch.setenv("PAYMENTS_ENABLED", "true")
    monkeypatch.setenv("YOOKASSA_SHOP_ID", "123456")
    monkeypatch.setenv("YOOKASSA_SECRET_KEY", "live_forbidden_key")
    monkeypatch.setenv("APP_BASE_URL", "http://127.0.0.1:8000")
    with pytest.raises(payments.PaymentError):
        payments.settings()

    monkeypatch.setenv("YOOKASSA_SECRET_KEY", "test_valid_demo_key")
    shop_id, secret, base = payments.settings()
    assert shop_id == "123456"
    assert secret == "test_valid_demo_key"
    assert base == "http://127.0.0.1:8000"


def test_http_routes_legal_catalog_product_and_csrf(monkeypatch):
    from backend import catalog_search, guest_cart

    fake_product = {
        "id": 1,
        "name": "Стул «Красный»",
        "name_en": "Red Chair",
        "model": "KS-01",
        "brand": "Красный стул",
        "category": "Стулья",
        "category_en": "Chairs",
        "description": "Описание",
        "description_en": "Description",
        "price": Decimal("8990.00"),
        "photo": "/static/products/hero-furniture.png",
        "is_active": True,
        "stock": 5,
        "price_low": Decimal("8990.00"),
        "price_high": Decimal("8990.00"),
    }
    fake_variants = [
        {
            "id": 11,
            "product_id": 1,
            "variant_name": "Алый велюр",
            "variant_name_en": "Scarlet velvet",
            "stock": 5,
            "price": None,
            "effective_price": Decimal("8990.00"),
        }
    ]

    monkeypatch.setattr(
        catalog_search,
        "search",
        lambda q="", brand="", model="", category="": {
            "products": [fake_product],
            "categories": [{"category": "Стулья"}],
            "brands": [{"brand": "Красный стул"}],
            "models": [{"model": "KS-01"}],
            "q": q,
            "brand": brand,
            "model": model,
            "category": category,
            "found": 1,
        },
    )
    monkeypatch.setattr(guest_cart, "prepare", lambda session: None)
    monkeypatch.setattr(guest_cart, "count", lambda session: 0)
    monkeypatch.setattr("backend.main.current_user", lambda request: None)
    monkeypatch.setattr("backend.main.admin_auth.authenticated", lambda session: False)
    monkeypatch.setattr(
        "backend.main.rows",
        lambda query, params=(): fake_variants if params == (1,) else [],
    )

    class FakeReader:
        async def product(self, pid):
            return (dict(fake_product) if pid == 1 else None), "BYPASS"

        async def close(self):
            return None

    monkeypatch.setattr("backend.catalog.CatalogReader", FakeReader)

    with TestClient(app) as client:
        r_cat = client.get("/")
        assert r_cat.status_code == 200
        assert "Красный стул" in r_cat.text
        assert "private, no-store" in r_cat.headers.get("cache-control", "")

        r_en = client.get("/", headers={"Accept-Language": "en-US,en;q=0.9"})
        assert r_en.status_code == 200
        assert "Red Chair" in r_en.text

        r_prod = client.get("/products/1")
        assert r_prod.status_code == 200
        assert r_prod.headers.get("X-Backend-Cache") == "BYPASS"
        assert "Алый велюр" in r_prod.text

        r_missing = client.get("/products/999")
        assert r_missing.status_code == 404

        r_legal = client.get("/legal/cookies")
        assert r_legal.status_code == 200
        assert "redchair-theme" in r_legal.text

        r_legal_404 = client.get("/legal/not-a-page")
        assert r_legal_404.status_code == 404

        r_csrf = client.post("/cart/add", data={"variant_id": "11", "quantity": "1"})
        assert r_csrf.status_code == 403
