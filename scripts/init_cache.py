"""Подготовка SQL-правила для необязательного кэша Redis."""
from backend.database import SQL_DIR, connect


def main():
    """Установка триггера версий описаний товаров."""
    with connect() as conn:
        path = SQL_DIR / "cache.sql"
        conn.execute(path.read_text(encoding="utf-8"))
    print(
        "Триггер версии описания готов. "
        "Данные товаров сохранены."
    )


if __name__ == "__main__":
    main()
