"""Первичная подготовка отдельных настроек учебного магазина «Красный стул» на VPS (Глава 7)."""

import grp
import os
from pathlib import Path
import secrets
import subprocess


def main():
    """Создание роли PostgreSQL, базы furniture_store и закрытых файлов с новыми паролями."""
    directory = Path("/etc/krasny-stul")
    environment = directory / "environment"
    access = Path("/root/krasny-stul-access.txt")
    if os.geteuid() != 0 or environment.exists() or access.exists():
        raise SystemExit("Нужен root и отсутствие прежних файлов настроек.")

    group = grp.getgrnam("krasny").gr_gid
    directory.mkdir(mode=0o750)
    os.chown(directory, 0, group)

    db_password = secrets.token_hex(24)
    admin_password = secrets.token_urlsafe(24)
    sql = f"CREATE ROLE krasny_stul_shop LOGIN PASSWORD '{db_password}';\n"
    subprocess.run(
        ["runuser", "-u", "postgres", "--", "psql", "-v", "ON_ERROR_STOP=1"],
        input=sql,
        text=True,
        check=True,
        cwd="/tmp",
    )
    subprocess.run(
        ["runuser", "-u", "postgres", "--", "createdb", "--owner=krasny_stul_shop", "furniture_store"],
        check=True,
        cwd="/tmp",
    )

    domain = os.getenv("SHOP_DOMAIN", "krasny-stul-test.duckdns.org")
    values = {
        "DATABASE_URL": f"postgresql://krasny_stul_shop:{db_password}@127.0.0.1:5432/furniture_store",
        "SECRET_KEY": secrets.token_hex(48),
        "ADMIN_LOGIN": "admin",
        "ADMIN_PASSWORD": admin_password,
        "ADMIN_PHONE": "+79001234567",
        "ADMIN_SMS_DEMO_CODE": "654321",
        "COOKIE_SECURE": "true",
        "HOST": "127.0.0.1",
        "PORT": "8000",
        "REDIS_URL": "",
        "PAYMENTS_ENABLED": "false",
        "APP_BASE_URL": f"https://{domain}",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUNBUFFERED": "1",
    }

    descriptor = os.open(environment, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o640)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        output.write("".join(f"{key}={value}\n" for key, value in values.items()))
    os.chown(environment, 0, group)

    descriptor = os.open(access, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        output.write(
            f"URL: https://{domain}/admin/login\n"
            f"Login: admin\n"
            f"Password: {admin_password}\n"
            "Demo SMS code: 654321\n"
            "No real SMS or payment processing is enabled.\n"
        )
    print("Database and private environment file are ready. Passwords are not displayed.")


if __name__ == "__main__":
    main()
