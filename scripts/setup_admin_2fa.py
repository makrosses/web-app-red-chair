"""Подготовка служебных таблиц административного входа."""
from backend.database import SQL_DIR, connect
from backend.admin_auth import credentials, masked_phone


def main():
    """Проверка настроек и создание таблиц административного входа."""
    login, _, phone, _, _ = credentials()
    with connect() as conn:
        conn.execute((SQL_DIR / 'admin_schema.sql').read_text(encoding='utf-8'))
    print('Учебное подтверждение по SMS настроено.')
    print('Логин администратора:', login)
    print('Телефон администратора:', masked_phone(phone))
    print('SMS не отправляется. Учебный код появится после верных логина и пароля.')
    print('Запустите сайт: python -m backend.main')


if __name__ == '__main__':
    main()
