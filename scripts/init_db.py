"""Создание пустых таблиц в существующей базе."""
from backend.database import SQL_DIR, connect


def main():
    """Подготовка структуры базы без заполнения каталога."""
    with connect() as conn:
        for filename in ("schema.sql", "admin_schema.sql"):
            path = SQL_DIR / filename
            conn.execute(path.read_text(encoding="utf-8"))
        name = conn.info.dbname
    print(
        f"База {name}: таблицы готовы. "
        "Товары добавляются через панель администратора."
    )


if __name__ == "__main__":
    main()
