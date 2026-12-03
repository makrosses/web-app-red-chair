"""Необязательный кэш Redis для описаний товаров с проверкой покупки в PostgreSQL."""
import hashlib
import json
import logging
import time

from redis.asyncio import Redis
from redis.backoff import NoBackoff
from redis.exceptions import RedisError
from redis.asyncio.retry import Retry
from starlette.concurrency import run_in_threadpool

from backend import database

logger = logging.getLogger(__name__)
DESCRIPTION_FIELDS = (
    'name', 'name_en', 'category', 'category_en',
    'description', 'description_en', 'model', 'brand', 'photo',
)


def live_product(product_id):
    """Чтение текущей цены, видимости и версии товара из PostgreSQL."""
    return database.row(
        'SELECT id,price,cache_version FROM products WHERE id=%s AND is_active',
        (product_id,),
    )


def description(product_id, version):
    """Чтение описания указанной версии товара."""
    return database.row(
        """SELECT id,cache_version,name,name_en,category,category_en,
                  description,description_en,model,brand,photo
           FROM products WHERE id=%s AND cache_version=%s AND is_active""",
        (product_id, version),
    )


class CatalogCache:
    """Клиент кэша с пулом соединений и обработкой сбоев Redis."""

    def __init__(self, url, ttl=60, client=None):
        if not 1 <= ttl <= 3600:
            raise ValueError('CACHE_TTL_SECONDS must be between 1 and 3600.')
        self.ttl = ttl
        self.client = client if client is not None else (
            Redis.from_url(
                url, decode_responses=True, socket_connect_timeout=0.25,
                socket_timeout=0.25, max_connections=20,
                health_check_interval=30,
                retry=Retry(NoBackoff(), 0),
            ) if url else None
        )
        self.retry_after = 0

    def key(self, product_id, version):
        """Формирование ключа по базе, схеме, товару и версии описания."""
        namespace = hashlib.sha256(database.DATABASE_URL.encode()).hexdigest()[:16]
        return f'krasny:{namespace}:product:{product_id}:v{version}:description'

    def unavailable(self):
        """Временное отключение запросов к Redis после сбоя."""
        self.retry_after = time.monotonic() + 5
        logger.warning('Redis cache unavailable; using PostgreSQL directly for product descriptions.')

    async def product(self, product_id):
        """Получение описания из кэша с добавлением текущих данных из PostgreSQL."""
        for _ in range(3):
            live = await run_in_threadpool(live_product, product_id)
            if live is None:
                return None, 'BYPASS'
            key = self.key(product_id, live['cache_version'])
            available = self.client is not None and time.monotonic() >= self.retry_after
            if available:
                try:
                    raw = await self.client.get(key)
                    if raw is not None and len(raw) <= 32768:
                        cached = json.loads(raw)
                        if (
                            isinstance(cached, dict)
                            and cached.get('id') == live['id']
                            and cached.get('cache_version') == live['cache_version']
                            and all(isinstance(cached.get(field), str) for field in DESCRIPTION_FIELDS)
                        ):
                            return {field: cached[field] for field in DESCRIPTION_FIELDS} | live, 'HIT'
                except (ValueError, TypeError):
                    pass
                except RedisError:
                    self.unavailable()
                    available = False
            data = await run_in_threadpool(description, product_id, live['cache_version'])
            if data is None:
                continue
            if available:
                try:
                    await self.client.set(key, json.dumps(data, ensure_ascii=False), ex=self.ttl)
                except RedisError:
                    self.unavailable()
                    available = False
            return data | live, 'MISS' if available else 'BYPASS'
        data = await run_in_threadpool(
            database.row, 'SELECT * FROM products WHERE id=%s AND is_active', (product_id,)
        )
        return data, 'BYPASS'

    async def close(self):
        """Закрытие соединений Redis при завершении работы."""
        if self.client is not None:
            await self.client.aclose()
