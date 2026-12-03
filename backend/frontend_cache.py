"""Правила кэша браузера для общих файлов и личных страниц."""
import hashlib
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

from starlette.datastructures import Headers, MutableHeaders
from starlette.middleware.sessions import SessionMiddleware
from starlette.responses import FileResponse
from starlette.staticfiles import StaticFiles, NotModifiedResponse

from backend.database import FRONTEND_DIR

STATIC_ROOT = FRONTEND_DIR / 'static'
LONG_CACHE = 'public, max-age=31536000, immutable'
REVALIDATE = 'public, no-cache'
PRIVATE = 'private, no-store, max-age=0'


def file_version(path):
    """Вычисление версии по содержимому файла."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


def asset_url(value):
    """Формирование адреса ресурса с версией его содержимого."""
    value = str(value)
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc:
        return value
    relative = parsed.path.removeprefix('/static/').lstrip('/')
    path = (STATIC_ROOT / relative).resolve()
    if not path.is_relative_to(STATIC_ROOT.resolve()) or not path.is_file():
        return value
    return '/static/' + quote(relative, safe='/') + '?v=' + file_version(path)


class CachedStaticFiles(StaticFiles):
    """Ответы со статическими файлами, сроком хранения и ETag."""

    def file_response(self, full_path, stat_result, scope, status_code=200):
        version = file_version(full_path)
        query = parse_qs(scope.get('query_string', b'').decode('ascii', errors='replace'))
        policy = LONG_CACHE if query.get('v') == [version] else REVALIDATE
        headers = {'cache-control': policy, 'etag': '"' + version + '"'}
        media_type = 'image/webp' if Path(full_path).suffix.lower() == '.webp' else None
        response = FileResponse(
            full_path,
            status_code=status_code,
            stat_result=stat_result,
            headers=headers,
            media_type=media_type,
        )
        if self.is_not_modified(response.headers, Headers(scope=scope)):
            return NotModifiedResponse(response.headers)
        return response


class FrontendSessionMiddleware(SessionMiddleware):
    """Передача общих файлов без cookie покупателя и администратора."""

    async def __call__(self, scope, receive, send):
        if scope.get('path', '').startswith('/static/'):
            scope['session'] = {}
            await self.app(scope, receive, send)
        else:
            await super().__call__(scope, receive, send)


class CachePolicyMiddleware:
    """Запрет хранения страниц и фрагментов с личными или изменяемыми данными."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            await self.app(scope, receive, send)
            return

        async def send_with_policy(message):
            if message['type'] == 'http.response.start':
                headers = MutableHeaders(scope=message)
                static = scope.get('path', '').startswith('/static/')
                if not static or message['status'] >= 400:
                    headers['Cache-Control'] = PRIVATE
                    headers['Pragma'] = 'no-cache'
                    headers['Expires'] = '0'
                if not static:
                    headers.add_vary_header('HX-Request')
            await send(message)

        await self.app(scope, receive, send_with_policy)
