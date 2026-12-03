"""Проверки форм и безопасное сохранение учебных фотографий."""

from backend.i18n import t

import io
import re
import secrets
import warnings
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, Request
from PIL import Image, ImageOps, UnidentifiedImageError, features
from starlette.concurrency import run_in_threadpool

from backend.database import FRONTEND_DIR, row
from backend import admin_auth


def equal(actual, expected):
    """Сравнение строк через compare_digest с поддержкой Unicode."""
    return secrets.compare_digest(
        str(actual).encode("utf-8"), str(expected).encode("utf-8")
    )


def csrf_token(request):
    """Получение случайного токена для форм текущего сеанса."""
    if "csrf_token" not in request.session:
        request.session["csrf_token"] = secrets.token_urlsafe(32)
    return request.session["csrf_token"]


async def check_csrf(request: Request):
    """Проверка токена формы перед изменением данных."""

    if getattr(request.scope.get('route'), 'name', '') == 'yookassa_webhook':
        return
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        form = await request.form()
        actual = request.headers.get("X-CSRF-Token") or str(
            form.get("csrf_token", "")
        )
        expected = request.session.get("csrf_token", "")
        if not actual or not expected or not equal(actual, expected):
            raise HTTPException(
                403,
                t('errors.form_expired'),
            )


def current_user(request):
    """Чтение текущего покупателя и баланса из PostgreSQL."""
    user_id = request.session.get("user_id")
    return (
        row("SELECT * FROM users WHERE id=%s", (user_id,))
        if user_id
        else None
    )


def require_user(request):
    """Проверка входа покупателя с сохранением локального пути возврата."""
    user = current_user(request)
    if not user:
        from urllib.parse import quote

        next_path = (
            request.url.path if request.method == "GET" else "/cart"
        )
        raise HTTPException(
            303,
            headers={
                "Location": "/login?next=" + quote(next_path, safe="")
            },
        )
    return user


def require_admin(request):
    """Проверка административного сеанса после двух шагов входа."""
    if not admin_auth.authenticated(request.session):
        raise HTTPException(303, headers={"Location": "/admin/login"})


def safe_next(value):
    """Проверка локального адреса возврата внутри сайта."""
    value = str(value or "/")
    return (
        value
        if value.startswith("/")
        and not value.startswith("//")
        and "\\" not in value
        and not re.search(r"[\x00-\x1f]", value)
        else "/"
    )


def phone_number(value):
    """Приведение российского номера к виду +7XXXXXXXXXX."""
    digits = re.sub(r"[^0-9]", "", str(value))
    if len(digits) == 10:
        digits = "7" + digits
    if len(digits) == 11 and digits[0] == "8":
        digits = "7" + digits[1:]
    if len(digits) != 11 or not digits.startswith("7"):
        raise ValueError(t('auth.phone_hint'))
    return "+" + digits


def integer(value, label=None):
    """Проверка целочисленного поля с ограничением длины ввода."""
    label = t('common.value') if label is None else label
    text = str(value)
    if not re.fullmatch(r"-?[0-9]{1,9}", text):
        raise ValueError(t('errors.whole_number', value0=label))
    return int(text)


def price_value(value):
    """Проверка цены с точностью до двух знаков после запятой."""
    text = str(value).replace(",", ".")
    if not re.fullmatch(r"[0-9]{1,8}(\.[0-9]{1,2})?", text):
        raise ValueError(
            t('errors.price_precision')
        )
    try:
        price = Decimal(text)
    except InvalidOperation:
        raise ValueError(t('errors.invalid_price'))
    if price <= 0:
        raise ValueError(t('errors.positive_price'))
    return price.quantize(Decimal("0.01"))


async def save_photo(upload):
    """Приём JPEG, PNG или WebP для сохранения с новым именем UUID."""
    if upload is None or not getattr(upload, "filename", ""):
        return None
    data = await upload.read(5 * 1024 * 1024 + 1)
    if len(data) > 5 * 1024 * 1024:
        raise ValueError(t('errors.image_size'))
    return await run_in_threadpool(store_photo, data)


def store_photo(data):
    """Проверка изображения и сохранение уменьшенной фотографии в WebP."""
    if not features.check("webp"):
        raise ValueError(t('errors.webp_unavailable'))
    destination, created = None, False
    try:
        with warnings.catch_warnings():
            warnings.simplefilter(
                "error", Image.DecompressionBombWarning
            )
            with Image.open(io.BytesIO(data)) as probe:
                if probe.format not in ("JPEG", "PNG", "WEBP") or not all(
                    32 <= n <= 4096 for n in probe.size
                ):
                    raise ValueError(
                        t('errors.image_dimensions')
                    )
                if getattr(probe, "n_frames", 1) != 1:
                    raise ValueError(t('errors.image_animation'))
                probe.verify()
            with Image.open(io.BytesIO(data)) as original:
                corrected = ImageOps.exif_transpose(original)
                alpha = "A" in corrected.getbands() or "transparency" in corrected.info
                image = corrected.convert("RGBA" if alpha else "RGB")
                image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
                image.info.clear()
                encoded = io.BytesIO()
                image.save(encoded, "WEBP", quality=85, method=4, alpha_quality=100)
                directory = FRONTEND_DIR / "static" / "uploads"
                directory.mkdir(parents=True, exist_ok=True)
                filename = uuid4().hex + ".webp"
                destination = directory / filename
                with destination.open("xb") as output:
                    created = True
                    output.write(encoded.getvalue())
    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ):
        if created:
            destination.unlink(missing_ok=True)
        raise ValueError(
            t('errors.invalid_image')
        )
    return "/static/uploads/" + filename


def remove_unused_photo(path):
    """Удаление нового файла после неудачного сохранения карточки."""
    if path and re.fullmatch(
        r"/static/uploads/[0-9a-f]{32}\.(?:jpg|webp)", path
    ):
        (FRONTEND_DIR / path.lstrip("/")).unlink(missing_ok=True)
