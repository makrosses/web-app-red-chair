"""Определение языка запроса и перевод текста интерфейса."""
from collections import Counter
from contextvars import ContextVar
import json
from pathlib import Path
import re
from string import Formatter

from starlette.datastructures import MutableHeaders

LANGUAGES = ('ru', 'en')
DEFAULT_LANGUAGE = 'ru'
LANGUAGE_COOKIE = 'language'
current_language = ContextVar('language', default=DEFAULT_LANGUAGE)


def _placeholders(message):
    """Подсчёт именованных подстановок в строке перевода."""
    fields = Counter()
    for _, field_name, format_spec, _ in Formatter().parse(message):
        if field_name is not None:
            fields[field_name] += 1
            fields.update(_placeholders(format_spec))
    return fields


def _load_catalogs(directory=None):
    """Загрузка и проверка согласованности двух языковых каталогов."""
    directory = Path(directory) if directory is not None else Path(__file__).resolve().parents[1] / 'frontend' / 'locales'
    catalogs = {}
    for language in LANGUAGES:
        catalog = json.loads((directory / f'{language}.json').read_text(encoding='utf-8'))
        extra = directory / 'legal' / f'{language}.json'
        if extra.is_file():
            documents = json.loads(extra.read_text(encoding='utf-8'))
            if not isinstance(documents, dict) or catalog.keys() & documents.keys():
                raise ValueError(f'Повторяющиеся или некорректные переводы документов: {language}.')
            catalog.update(documents)
        if not isinstance(catalog, dict) or any(
            not isinstance(key, str) or not isinstance(value, str)
            for key, value in catalog.items()
        ):
            raise ValueError(f'Некорректный каталог переводов: {language}.')
        catalogs[language] = catalog
    reference = catalogs[DEFAULT_LANGUAGE]
    for language, catalog in catalogs.items():
        if reference.keys() != catalog.keys():
            raise ValueError(f'Наборы идентификаторов переводов различаются: {language}.')
        for message_id, message in catalog.items():
            if _placeholders(reference[message_id]) != _placeholders(message):
                raise ValueError(f'Подстановки перевода различаются: {language}/{message_id}.')
    return catalogs


CATALOGS = _load_catalogs()


def browser_language(header):
    """Выбор поддерживаемого языка по приоритетам браузера."""
    preferences = []
    for index, item in enumerate(header[:4096].split(',')):
        parts = [part.strip() for part in item.split(';')]
        tag = parts[0].lower()
        if not re.fullmatch(r'[a-z]{1,8}(?:-[a-z0-9]{1,8})*|\*', tag):
            continue
        quality = 1.0
        try:
            for parameter in parts[1:]:
                if parameter.lower().startswith('q='):
                    quality = float(parameter[2:])
        except ValueError:
            continue
        if not 0 < quality <= 1:
            continue
        language = tag.split('-')[0]
        if language in LANGUAGES:
            preferences.append((-quality, index, language))
    return min(preferences)[2] if preferences else DEFAULT_LANGUAGE


def language_for(request):
    """Выбор языка с приоритетом сохранённой настройки пользователя."""
    explicit = request.cookies.get(LANGUAGE_COOKIE)
    return explicit if explicit in LANGUAGES else browser_language(request.headers.get('accept-language', ''))


def t(message_id, **values):
    """Поиск перевода по идентификатору с подстановкой значений."""
    result = CATALOGS[current_language.get()][message_id]
    return result.format(**values) if values else result


def brand_label(value):
    """Единое написание бренда для обоих языков интерфейса."""
    if current_language.get() == 'en' and str(value).strip().casefold() == 'красный стул':
        return 'Red Chair'
    return str(value)


def product_name(record):
    """Выбор названия товара для текущего языка."""
    return (record.get('name_en') or record['name']) if current_language.get() == 'en' else record['name']


def product_description(record):
    """Выбор переведённого описания или исходного текста."""
    return (record.get('description_en') or record['description']) if current_language.get() == 'en' else record['description']


def category_label(record):
    """Выбор категории мебели для текущего языка."""
    return (record.get('category_en') or record.get('category', '')) if current_language.get() == 'en' else record.get('category', '')


def variant_label(record):
    """Выбор варианта исполнения мебели для текущего языка."""
    return (record.get('variant_name_en') or record.get('variant_name', '')) if current_language.get() == 'en' else record.get('variant_name', '')


class LanguageMiddleware:
    """Хранение языка отдельно для каждого запроса и рабочего потока."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or scope.get('path', '').startswith('/static/'):
            await self.app(scope, receive, send)
            return
        from starlette.requests import Request
        language = language_for(Request(scope))
        scope.setdefault('state', {})['language'] = language
        token = current_language.set(language)

        async def localized_send(message):
            if message['type'] == 'http.response.start':
                headers = MutableHeaders(scope=message)
                headers['Content-Language'] = language
                headers.add_vary_header('Accept-Language')
                headers.add_vary_header('Cookie')
            await send(message)

        try:
            await self.app(scope, receive, localized_send)
        finally:
            current_language.reset(token)
