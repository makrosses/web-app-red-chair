"""Необязательные E2E-тесты при доступности PostgreSQL и Redis."""

import uuid

import pytest

from backend import shop
from backend.database import SQL_DIR, connect, row


def _db_available() -> bool:
    try:
        with connect() as conn:
            conn.execute("SELECT 1")
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not _db_available(),
    reason="PostgreSQL database is not reachable with current .env settings",
)


def test_full_furniture_order_lifecycle_in_postgres():
    with connect() as conn:
        for fn in ("schema.sql", "admin_schema.sql", "payments_schema.sql", "cache.sql"):
            conn.execute((SQL_DIR / fn).read_text(encoding="utf-8"))

    suffix = uuid.uuid4().hex[:8]
    phone = f"+7999{int(suffix[:7], 16) % 10000000:07d}"
    model = f"TEST-{suffix}"
    token = f"tok-{suffix}"

    with connect() as conn:
        u = conn.execute(
            "INSERT INTO users (phone, points_balance) VALUES (%s, 500) RETURNING id",
            (phone,),
        ).fetchone()
        user_id = int(u["id"])
        p = conn.execute(
            """
            INSERT INTO products (name, name_en, model, brand, category, category_en, description, price)
            VALUES ('Тестовый стул', 'Test Chair', %s, 'Красный стул', 'Стулья', 'Chairs', 'Тест', 1000.00)
            RETURNING id
            """,
            (model,),
        ).fetchone()
        product_id = int(p["id"])
        v = conn.execute(
            """
            INSERT INTO product_variants (product_id, variant_name, variant_name_en, stock, price)
            VALUES (%s, 'Красный бархат', 'Red velvet', 5, 1200.00)
            RETURNING id
            """,
            (product_id,),
        ).fetchone()
        variant_id = int(v["id"])

    try:
        shop.change_cart(user_id, variant_id, 2)
        order_id = shop.checkout(user_id, token, "Иван Тестов", "г. Москва, ул. Тестовая, 1", 400)
        assert shop.checkout(user_id, token, "Иван Тестов", "г. Москва, ул. Тестовая, 1", 400) == order_id

        shop.transition_order(order_id, "accepted")
        shop.transition_order(order_id, "completed")
        completed = row("SELECT * FROM orders WHERE id=%s", (order_id,))
        assert completed["points_earned"] == 100
    finally:
        with connect() as conn:
            conn.execute("DELETE FROM points_ledger WHERE user_id = %s", (user_id,))
            conn.execute("DELETE FROM order_items WHERE order_id IN (SELECT id FROM orders WHERE user_id = %s)", (user_id,))
            conn.execute("DELETE FROM orders WHERE user_id = %s", (user_id,))
            conn.execute("DELETE FROM cart_items WHERE user_id = %s", (user_id,))
            conn.execute("DELETE FROM product_variants WHERE id = %s", (variant_id,))
            conn.execute("DELETE FROM products WHERE id = %s", (product_id,))
            conn.execute("DELETE FROM users WHERE id = %s", (user_id,))
