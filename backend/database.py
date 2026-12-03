"""Подключение к PostgreSQL с представлением каждой строки в виде словаря."""

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row

BASE_DIR = Path(__file__).resolve().parents[1]
FRONTEND_DIR = BASE_DIR / "frontend"
SQL_DIR = BASE_DIR / "database"
load_dotenv(BASE_DIR / ".env")
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:123@127.0.0.1:5432/furniture_store",
)
if os.getenv("DB_HOST"):
    DATABASE_URL = make_conninfo(
        host=os.environ["DB_HOST"],
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "furniture_store"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", "123"),
    )


def connect():
    """Создание соединения с завершением транзакции через with."""
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def rows(query, params=()):
    """Чтение нескольких строк параметризованным запросом."""
    with connect() as conn:
        return conn.execute(query, params).fetchall()


def row(query, params=()):
    """Чтение одной строки или возврат None."""
    with connect() as conn:
        return conn.execute(query, params).fetchone()
