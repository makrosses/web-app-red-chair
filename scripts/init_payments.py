"""Подготовка таблицы оплаты с сохранением существующих заказов."""
from backend.database import SQL_DIR, connect


def main():
    """Обновление структуры базы для модуля оплаты."""
    with connect() as conn:
        conn.execute((SQL_DIR / 'payments_schema.sql').read_text(encoding='utf-8'))
    print('Таблица payments готова. Существующие заказы сохранены.')


if __name__ == '__main__':
    main()
