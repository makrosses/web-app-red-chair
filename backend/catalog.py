"""Чтение карточек из PostgreSQL с подключением Redis по настройке."""
from contextlib import asynccontextmanager
import os

from starlette.concurrency import run_in_threadpool

from backend import database


class CatalogReader:
    """Чтение каталога из базы без подключения Redis."""

    async def product(self, product_id):
        """Чтение доступной карточки непосредственно из PostgreSQL."""
        product = await run_in_threadpool(
            database.row, 'SELECT * FROM products WHERE id=%s AND is_active', (product_id,)
        )
        return product, 'BYPASS'

    async def close(self):
        """Завершение работы клиента, которому не требуется закрывать соединения."""
        return None


@asynccontextmanager
async def lifespan(app):
    """Выбор источника карточек при запуске приложения."""
    reader = CatalogReader()
    url = os.getenv('REDIS_URL', '').strip()
    if url:
        try:
            from backend.backend_cache import CatalogCache
        except ModuleNotFoundError as error:
            if error.name == 'redis' or (error.name or '').startswith('redis.'):
                raise RuntimeError(
                    'Для Redis устанавливаем дополнительные библиотеки: '
                    'python -m pip install -r requirements-redis.txt'
                ) from error
            raise
        reader = CatalogCache(url, int(os.getenv('CACHE_TTL_SECONDS', '60')))
    try:
        yield {'catalog_cache': reader}
    finally:
        await reader.close()
