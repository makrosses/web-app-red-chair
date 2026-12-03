"""Подготовка таблиц и запуск приложения в контейнере."""

import os
import uvicorn

from backend.database import SQL_DIR, connect


def main():
    """Подготовка структуры базы и включённых дополнительных модулей."""
    with connect() as conn:
        for filename in ("schema.sql", "admin_schema.sql"):
            path = SQL_DIR / filename
            conn.execute(path.read_text(encoding="utf-8"))
        payments = os.getenv("PAYMENTS_ENABLED", "false")
        if payments.lower() == "true":
            path = SQL_DIR / "payments_schema.sql"
            conn.execute(path.read_text(encoding="utf-8"))
        if os.getenv("REDIS_URL", "").strip():
            path = SQL_DIR / "cache.sql"
            conn.execute(path.read_text(encoding="utf-8"))
    uvicorn.run(
        "backend.main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
    )


if __name__ == "__main__":
    main()
