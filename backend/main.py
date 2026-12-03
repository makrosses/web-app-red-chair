"""Учебный мебельный магазин «Красный стул» с запуском командой python -m backend.main."""

from backend.i18n import (
    t,
    current_language,
    LanguageMiddleware,
    LANGUAGE_COOKIE,
    LANGUAGES,
    product_name,
    product_description,
    brand_label,
    category_label,
    variant_label,
)

import os
import secrets
import time
from decimal import Decimal

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.concurrency import run_in_threadpool

from backend import shop
from backend import guest_cart
from backend import admin_auth
from backend import legal
from backend.catalog import lifespan, CatalogReader
from backend.frontend_cache import (
    CachedStaticFiles,
    FrontendSessionMiddleware,
    CachePolicyMiddleware,
    asset_url,
)
from backend.database import FRONTEND_DIR, connect, row, rows
from backend.security import (
    check_csrf,
    csrf_token,
    current_user,
    equal,
    integer,
    phone_number,
    price_value,
    remove_unused_photo,
    require_admin,
    require_user,
    safe_next,
    save_photo,
)

SECRET_KEY = os.getenv("SECRET_KEY", "")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
if len(SECRET_KEY) < 32 or len(ADMIN_PASSWORD) < 10:
    raise RuntimeError(
        t('errors.security_config')
    )

app = FastAPI(
    title=t('brand.demo_title'), dependencies=[Depends(check_csrf)], lifespan=lifespan
)
app.add_middleware(
    FrontendSessionMiddleware,
    secret_key=SECRET_KEY,
    same_site="lax",
    https_only=os.getenv("COOKIE_SECURE", "false").lower() == "true",
    max_age=8 * 60 * 60,
)
app.add_middleware(CachePolicyMiddleware)
app.add_middleware(LanguageMiddleware)

app.mount(
    "/static",
    CachedStaticFiles(directory=FRONTEND_DIR / "static"),
    name="static",
)
templates = Jinja2Templates(directory=FRONTEND_DIR / "templates")
templates.env.globals['asset_url'] = asset_url
templates.env.filters['asset_url'] = asset_url
templates.env.filters['brand_label'] = brand_label
templates.env.filters['product_name'] = product_name
templates.env.filters['product_description'] = product_description
templates.env.filters['category_label'] = category_label
templates.env.filters['variant_label'] = variant_label
templates.env.globals['brand_label'] = brand_label
templates.env.globals['product_name'] = product_name
templates.env.globals['product_description'] = product_description
templates.env.globals['category_label'] = category_label
templates.env.globals['variant_label'] = variant_label
templates.env.globals['payments_enabled'] = False
templates.env.globals['payment_summary'] = lambda _order: None
templates.env.globals['legal_pages'] = legal.PAGES


def rub(value):
    """Форматирование суммы в рублях без изменения точности Decimal."""
    if current_language.get() == 'en':
        return f'{Decimal(str(value)):,.2f} ₽'
    return (
        f"{Decimal(str(value)):,.2f}".replace(",", " ").replace(
            ".", ","
        )
        + " ₽"
    )


templates.env.filters["rub"] = rub
templates.env.filters["money"] = rub


def status_label(value):
    """Получение подписи по внутреннему коду состояния заказа."""
    return {
        "new": t('order.status_placed'),
        "accepted": t('order.status_accepted'),
        "rejected": t('order.status_rejected'),
        "completed": t('order.status_completed'),
        "cancelled": t('order.status_cancelled'),
    }.get(value, value)


templates.env.filters["status_label"] = status_label


def view(request, template, status_code=200, **context):
    """Подготовка HTML-ответа с данными пользователя, корзины и формы."""
    user = current_user(request)
    if not user:
        guest_cart.prepare(request.session)
    count = (
        row(
            "SELECT COALESCE(SUM(quantity),0) AS n FROM cart_items WHERE user_id=%s",
            (user["id"],),
        )["n"]
        if user
        else guest_cart.count(request.session)
    )
    shared = dict(
        user=user,
        is_admin=admin_auth.authenticated(request.session),
        csrf_token=csrf_token(request),
        cart_count=count,
        site_name=t('site.name'),
        flash=request.session.pop("flash", None),
        lang=current_language.get(),
        t=t,
    )
    shared.update(context)
    return templates.TemplateResponse(
        request=request,
        name=template,
        context=shared,
        status_code=status_code,
    )


def redirect(path, request=None, message=None):
    """Переход к GET-странице после изменения данных через POST."""
    if request and message:
        request.session["flash"] = message
    return RedirectResponse(path, status_code=303)


@app.exception_handler(StarletteHTTPException)
async def http_error(request, exc):
    """Подготовка страницы ошибки HTTP или перехода к форме входа."""
    if exc.status_code == 303:
        response = redirect(exc.headers["Location"])
        if request.headers.get("HX-Request"):
            response.headers["HX-Redirect"] = exc.headers["Location"]
        return response
    message = str(exc.detail)
    if message == 'Not Found':
        message = t('errors.not_found')
    elif message == 'Method Not Allowed':
        message = t('errors.method_not_allowed')
    return await run_in_threadpool(
        view,
        request,
        "error.html",
        status_code=exc.status_code,
        status=exc.status_code,
        message=message,
    )


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    """Подготовка HTML-ответа для некорректного параметра запроса."""
    return await run_in_threadpool(
        view,
        request,
        "error.html",
        status_code=400,
        status=400,
        message=t('errors.invalid_request'),
    )


@app.exception_handler(ValueError)
async def value_error(request, exc):
    """Вывод ошибки ввода без технических сведений сервера."""
    return await run_in_threadpool(
        view,
        request,
        "error.html",
        status_code=400,
        status=400,
        message=str(exc),
    )


@app.exception_handler(psycopg.DatabaseError)
async def database_error(request, exc):
    """Вывод ошибки базы без текста SQL и параметров подключения."""
    return await run_in_threadpool(
        templates.TemplateResponse,
        request=request,
        name="error.html",
        status_code=503,
        context={
            "status": 503,
            "message": t('errors.database_unavailable'),
            "user": None,
            "is_admin": False,
            "cart_count": 0,
            "csrf_token": csrf_token(request),
            "site_name": t('site.name'),
            "lang": current_language.get(),
            "t": t,
        },
    )


@app.get("/")
def catalog(request: Request, q: str = "", brand: str = "", model: str = "", category: str = ""):
    """Отображение каталога мебели с поиском и фильтрами категории, бренда и модели."""
    from backend.catalog_search import search
    return view(request, "catalog.html", **search(q, brand, model, category))


@app.get('/health', include_in_schema=False)
def health():
    """Проверка доступности приложения и PostgreSQL для Docker."""
    row('SELECT 1 AS ready')
    return {'status': 'ok'}


@app.get("/products/{product_id}")
async def product_page(request: Request, product_id: int):
    """Отображение карточки мебели с текущими остатками по вариантам."""
    cache = getattr(request.state, 'catalog_cache', None) or CatalogReader()
    product, cache_status = await cache.product(product_id)
    if not product:
        raise HTTPException(404, t('errors.product_not_found'))
    variants = await run_in_threadpool(
        rows,
        """SELECT v.*, COALESCE(v.price,p.price) AS effective_price
           FROM product_variants v JOIN products p ON p.id=v.product_id
           WHERE v.product_id=%s ORDER BY v.id""",
        (product_id,),
    )
    available = [item['effective_price'] for item in variants if item['stock'] > 0]
    prices = available or [item['effective_price'] for item in variants] or [product['price']]
    product.update(price_low=min(prices), price_high=max(prices))
    response = await run_in_threadpool(
        view, request, "product.html", product=product, variants=variants
    )
    response.headers['X-Backend-Cache'] = cache_status
    return response


@app.post('/language')
async def change_language(request: Request):
    """Сохранение выбранного языка без изменения данных входа."""
    form = await request.form()
    language = form.get('language') or form.get('lang')
    if language not in LANGUAGES:
        raise HTTPException(400, t('errors.unsupported_language'))
    response = redirect(safe_next(form.get('next')))
    response.set_cookie(
        LANGUAGE_COOKIE, language, max_age=365 * 86400,
        httponly=True, samesite='lax', secure=os.getenv('COOKIE_SECURE', 'false').lower() == 'true',
    )
    return response


@app.get("/legal/{slug}")
def legal_page(request: Request, slug: str):
    """Отображение общедоступных документов магазина и политики cookie."""
    document = legal.page(slug)
    if not document:
        raise HTTPException(404, t('errors.not_found'))
    return view(request, "legal.html", **document)


@app.get("/login")
def login_page(request: Request, next: str = "/"):
    """Отображение формы ввода телефона покупателя."""
    return view(
        request,
        "login.html",
        step="phone",
        phone="",
        next=safe_next(next),
        error=None,
    )


@app.post("/login")
async def login_start(request: Request):
    """Создание пятиминутной проверки с учебным SMS-кодом."""
    form = await request.form()
    next_path = safe_next(form.get("next"))
    try:
        phone = phone_number(form.get("phone", ""))
    except ValueError as exc:
        return await run_in_threadpool(
            view,
            request,
            "login.html",
            step="phone",
            phone="",
            next=next_path,
            error=str(exc),
        )
    request.session["challenge"] = {
        "phone": phone,
        "expires": time.time() + 300,
        "attempts": 0,
        "next": next_path,
    }
    return await run_in_threadpool(
        view,
        request,
        "login.html",
        step="code",
        phone=phone,
        next=next_path,
        error=None,
    )


@app.post("/login/verify")
async def login_verify(request: Request):
    """Проверка кода и вход покупателя без административных прав."""
    form = await request.form()
    challenge = request.session.get("challenge")
    if (
        not challenge
        or challenge["expires"] < time.time()
        or challenge["attempts"] >= 5
    ):
        request.session.pop("challenge", None)
        return await run_in_threadpool(
            view,
            request,
            "login.html",
            step="phone",
            phone="",
            next="/",
            error=t('errors.code_expired'),
        )
    if not equal(form.get("code", ""), "123456"):
        challenge["attempts"] += 1
        request.session["challenge"] = challenge
        return await run_in_threadpool(
            view,
            request,
            "login.html",
            step="code",
            phone=challenge["phone"],
            next=challenge["next"],
            error=t('errors.invalid_code_attempts', value0=5 - challenge['attempts']),
        )
    user = await run_in_threadpool(customer_signin, challenge['phone'])
    adjusted = await run_in_threadpool(guest_cart.merge, request.session, user['id'])
    request.session.pop("challenge", None)
    request.session["user_id"] = user["id"]
    return redirect(
        safe_next(challenge["next"]),
        request,
        t('auth.signed_in_notice') + (' ' + t('cart.merged_adjusted') if adjusted else ''),
    )


def customer_signin(phone):
    """Поиск или создание покупателя в транзакции PostgreSQL."""
    with connect() as conn:
        return conn.execute(
            """INSERT INTO users (phone) VALUES (%s)
               ON CONFLICT (phone) DO UPDATE SET phone=EXCLUDED.phone RETURNING id""",
            (phone,),
        ).fetchone()


@app.post("/logout")
def logout(request: Request):
    """Завершение сеанса покупателя."""
    request.session.pop("user_id", None)
    request.session.pop("checkout_token", None)
    return redirect("/")


def cart_response(request, error=None):
    """Подготовка всей страницы корзины или её фрагмента для HTMX."""
    user = current_user(request)
    content = shop.cart(user['id']) if user else guest_cart.cart(request.session)
    request.session.setdefault(
        "checkout_token", secrets.token_urlsafe(24)
    )
    template = (
        "partials/cart.html"
        if request.headers.get("HX-Request")
        else "cart.html"
    )
    return view(
        request,
        template,
        **content,
        checkout_token=request.session["checkout_token"],
        error=error,
    )


@app.get("/cart")
def cart_page(request: Request):
    """Отображение корзины и формы оформления заказа."""
    return cart_response(request)


@app.post("/cart/add")
async def cart_add(request: Request):
    """Добавление выбранного варианта мебели в корзину покупателя."""
    user = await run_in_threadpool(current_user, request)
    form = await request.form()
    quantity = integer(form.get("quantity", "1"), t('product.quantity'))
    if quantity < 1:
        raise ValueError(t('errors.stock_required'))
    await run_in_threadpool(
        shop.change_cart if user else guest_cart.change,
        user['id'] if user else request.session,
        integer(form.get("variant_id"), t('product.size')),
        quantity,
        add=True,
    )
    request.session.pop("checkout_token", None)
    return (
        await run_in_threadpool(cart_response, request)
        if request.headers.get("HX-Request")
        else redirect("/cart", request, t('cart.added_notice'))
    )


@app.post("/cart/change")
async def cart_change(request: Request):
    """Изменение количества или удаление позиции с нулевым количеством."""
    user = await run_in_threadpool(current_user, request)
    form = await request.form()
    try:
        await run_in_threadpool(
            shop.change_cart if user else guest_cart.change,
            user['id'] if user else request.session,
            integer(form.get("variant_id"), t('product.size')),
            integer(form.get("quantity"), t('product.quantity')),
        )
    except ValueError as exc:
        return await run_in_threadpool(cart_response, request, str(exc))
    request.session.pop("checkout_token", None)
    return await run_in_threadpool(cart_response, request)


@app.post("/checkout")
async def checkout_page(request: Request):
    """Проверка формы и создание заказа для рассмотрения менеджером."""
    user = await run_in_threadpool(require_user, request)
    form = await request.form()
    token = str(form.get("checkout_token", ""))
    if (
        not equal(token, request.session.get("checkout_token", ""))
        or not token
    ):
        return await run_in_threadpool(
            cart_response,
            request,
            t('errors.cart_changed'),
        )
    try:
        order_id = await run_in_threadpool(
            shop.checkout,
            user["id"],
            token,
            str(form.get("recipient_name", "")).strip(),
            str(form.get("address", "")).strip(),
            integer(form.get("points", form.get("points_to_spend", "0")) or "0", t('points.label')),
        )
    except ValueError as exc:
        return await run_in_threadpool(cart_response, request, str(exc))
    return redirect(
        f"/orders/{order_id}",
        request,
        t('order.demo_payment_notice'),
    )


@app.get("/orders")
def orders_page(request: Request):
    """Отображение заказов текущего покупателя."""
    user = require_user(request)
    orders = rows(
        "SELECT * FROM orders WHERE user_id=%s ORDER BY id DESC",
        (user["id"],),
    )
    return view(request, "orders.html", orders=orders)


@app.get("/orders/{order_id}")
def order_page(request: Request, order_id: int):
    """Отображение сохранённых названий и цен позиций заказа."""
    user = require_user(request)
    order = row(
        "SELECT * FROM orders WHERE id=%s AND user_id=%s",
        (order_id, user["id"]),
    )
    if not order:
        raise HTTPException(404, t('errors.order_not_found'))
    items = rows(
        "SELECT *,unit_price*quantity AS line_total FROM order_items WHERE order_id=%s ORDER BY id",
        (order_id,),
    )
    return view(request, "order.html", order=order, items=items)


@app.post("/orders/{order_id}/cancel")
def order_cancel(request: Request, order_id: int):
    """Отмена заказа покупателем до его принятия менеджером."""
    user = require_user(request)
    shop.transition_order(order_id, "cancelled", owner_id=user["id"])
    return redirect(
        f"/orders/{order_id}",
        request,
        t('order.stock_refunded_notice'),
    )


@app.get("/admin/login")
def admin_login_page(request: Request):
    """Отображение первого шага административного входа."""
    if admin_auth.authenticated(request.session):
        return redirect('/admin')
    return view(request, "admin/login.html", error=None)


@app.post("/admin/login")
async def admin_login(request: Request):
    """Проверка логина и пароля с переходом к SMS-подтверждению."""
    form = await request.form()
    try:
        await run_in_threadpool(
            admin_auth.begin_login, request.session, form.get('login', ''), form.get('password', '')
        )
    except admin_auth.AuthFailure as exc:
        return await run_in_threadpool(
            view, request, 'admin/login.html', status_code=exc.status, error=str(exc)
        )
    return redirect('/admin/login/verify')


@app.get('/admin/login/verify')
def admin_verify_page(request: Request):
    """Отображение телефона и учебного кода после проверки пароля."""
    try:
        details = admin_auth.pending(request.session)
        if not details:
            return redirect('/admin/login')
    except admin_auth.AuthFailure as exc:
        return view(request, 'admin/login.html', status_code=exc.status, error=str(exc))
    return view(request, 'admin/verify.html', error=None, **details)


@app.post('/admin/login/verify')
async def admin_verify(request: Request):
    """Проверка SMS-кода и создание административного сеанса."""
    form = await request.form()
    try:
        await run_in_threadpool(
            admin_auth.verify_login, request.session, str(form.get('code', '')).strip()
        )
    except admin_auth.AuthFailure as exc:
        try:
            details = await run_in_threadpool(admin_auth.pending, request.session)
        except admin_auth.AuthFailure:
            details = None
        template = 'admin/verify.html' if details else 'admin/login.html'
        return await run_in_threadpool(
            view, request, template, status_code=exc.status, error=str(exc), **(details or {})
        )
    return redirect('/admin')


@app.post("/admin/logout")
def admin_logout(request: Request):
    """Завершение административного сеанса с сохранением входа покупателя."""
    admin_auth.logout(request.session)
    return redirect("/")


@app.get("/admin")
def admin_products(request: Request):
    """Отображение всех карточек мебели и остатков для администратора."""
    require_admin(request)
    products = rows(
        """SELECT p.*, COALESCE(SUM(v.stock),0) AS stock FROM products p
           LEFT JOIN product_variants v ON v.product_id=p.id GROUP BY p.id ORDER BY p.id DESC"""
    )
    return view(
        request,
        "admin/products.html",
        products=products,
        variants=rows("SELECT * FROM product_variants ORDER BY product_id, id"),
    )


@app.get("/admin/products/new")
def admin_new(request: Request):
    """Подготовка пустой формы новой карточки мебели."""
    require_admin(request)
    return view(request, "admin/product_form.html", product=None, error=None)


@app.get("/admin/products/{product_id}/edit")
def admin_edit(request: Request, product_id: int):
    """Подготовка формы редактирования существующей карточки мебели."""
    require_admin(request)
    product = row("SELECT * FROM products WHERE id=%s", (product_id,))
    if not product:
        raise HTTPException(404, t('errors.product_not_found'))
    return view(request, "admin/product_form.html", product=product, error=None)


@app.post("/admin/products/save")
async def admin_save(request: Request):
    """Проверка и сохранение полей карточки и загруженной фотографии."""
    await run_in_threadpool(require_admin, request)
    form = await request.form()
    product_id = (
        integer(form.get("product_id"), t('product.label'))
        if form.get("product_id")
        else None
    )
    fields = [
        str(form.get(key, "")).strip()
        for key in ("name", "model", "brand", "description")
    ]
    if not all(fields) or any(
        len(value) > limit
        for value, limit in zip(fields, (120, 50, 100, 2000))
    ):
        raise ValueError(t('errors.product_fields'))
    price = price_value(form.get("price", ""))
    existing = await run_in_threadpool(row, 'SELECT * FROM products WHERE id=%s', (product_id,)) if product_id else None
    name_en = str(form.get('name_en', existing['name_en'] if existing else '')).strip()
    description_en = str(form.get('description_en', existing['description_en'] if existing else '')).strip()
    category = str(form.get('category', existing['category'] if existing else 'Мебель')).strip() or 'Мебель'
    category_en = str(form.get('category_en', existing['category_en'] if existing else 'Furniture')).strip() or 'Furniture'
    initial_variants = str(form.get('initial_variants', '')).strip()
    if len(name_en) > 120 or len(description_en) > 2000:
        raise ValueError(t('errors.translation_length'))
    active = form.get("is_active") == "on"
    if product_id and not existing:
        raise HTTPException(404, t('errors.product_not_found'))
    photo = await save_photo(form.get("photo"))
    try:
        await run_in_threadpool(
            save_product, product_id, fields, name_en, description_en,
            category, category_en, price, active, photo, initial_variants,
        )
    except psycopg.errors.UniqueViolation:
        await run_in_threadpool(remove_unused_photo, photo)
        raise ValueError(t('errors.model_exists'))
    except Exception:
        await run_in_threadpool(remove_unused_photo, photo)
        raise
    return redirect(
        "/admin",
        request,
        t('product.saved_notice'),
    )


def save_product(
    product_id, fields, name_en, description_en, category, category_en,
    price, active, photo, initial_variants="",
):
    """Сохранение переводов и создание вариантов для новой карточки мебели."""
    with connect() as conn:
        if product_id:
            conn.execute(
                """UPDATE products SET name=%s,model=%s,brand=%s,description=%s,
                   name_en=%s,description_en=%s,category=%s,category_en=%s,
                   price=%s,is_active=%s,photo=COALESCE(%s,photo) WHERE id=%s""",
                (*fields, name_en, description_en, category, category_en, price, active, photo, product_id),
            )
        else:
            product_id = conn.execute(
                """INSERT INTO products
                   (name,model,brand,description,name_en,description_en,category,category_en,price,is_active,photo)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                (*fields, name_en, description_en, category, category_en, price, active, photo or '/static/products/hero-furniture.png'),
            ).fetchone()['id']
            variants_list = [
                v.strip()
                for v in initial_variants.replace(';', '\n').splitlines()
                if v.strip()
            ] or ['Стандартный']
            for v_name in variants_list:
                conn.execute(
                    """INSERT INTO product_variants (product_id, variant_name, variant_name_en, stock)
                       VALUES (%s, %s, %s, 0) ON CONFLICT (product_id, variant_name) DO NOTHING""",
                    (product_id, v_name, 'Standard' if v_name == 'Стандартный' else v_name),
                )


@app.post("/admin/stock")
async def admin_stock(request: Request):
    """Обновление или пополнение остатка выбранного варианта мебели."""
    await run_in_threadpool(require_admin, request)
    form = await request.form()
    variant_id = integer(form.get('variant_id'), t('product.size'))
    if 'stock' in form:
        stock_val = integer(form.get("stock"), t('product.stock_increase'))
        if not 0 <= stock_val <= 99999:
            raise ValueError(t('errors.stock_range'))
        await run_in_threadpool(set_stock, stock_val, variant_id)
    else:
        quantity = integer(form.get("quantity"), t('product.stock_increase'))
        if not 1 <= quantity <= 10000:
            raise ValueError(t('errors.stock_range'))
        await run_in_threadpool(add_stock, quantity, variant_id)
    return redirect("/admin", request, t('product.stock_added_notice'))


def add_stock(quantity, variant_id):
    """Увеличение остатка непосредственно в PostgreSQL."""
    with connect() as conn:
        variant = conn.execute(
            'UPDATE product_variants SET stock=stock+%s WHERE id=%s RETURNING id',
            (quantity, variant_id),
        ).fetchone()
        if not variant:
            raise ValueError(t('errors.size_not_found'))


def set_stock(stock_val, variant_id):
    """Установка точного остатка варианта мебели в PostgreSQL."""
    with connect() as conn:
        variant = conn.execute(
            'UPDATE product_variants SET stock=%s WHERE id=%s RETURNING id',
            (stock_val, variant_id),
        ).fetchone()
        if not variant:
            raise ValueError(t('errors.size_not_found'))


@app.post("/admin/variant-price")
async def variant_price(request: Request):
    """Сохранение отдельной цены варианта или возврат к базовой цене модели."""
    await run_in_threadpool(require_admin, request)
    form = await request.form()
    variant_id = integer(form.get("variant_id"), t("product.size"))
    entered = str(form.get("price", "")).strip()
    price = price_value(entered) if entered else None
    await run_in_threadpool(save_variant_price, variant_id, price)
    return redirect("/admin", request, t("product.size_saved"))


def save_variant_price(variant_id, price):
    """Обновление цены варианта без изменения сумм ранее оформленных заказов."""
    with connect() as conn:
        variant = conn.execute(
            "UPDATE product_variants SET price=%s WHERE id=%s RETURNING id",
            (price, variant_id),
        ).fetchone()
        if not variant:
            raise ValueError(t("errors.size_not_found"))


@app.post("/admin/variant-photo")
async def admin_variant_photo(request: Request):
    """Обновление фотографии выбранного варианта мебели."""
    await run_in_threadpool(require_admin, request)
    form = await request.form()
    variant_id = integer(form.get("variant_id"), t("product.size"))
    photo = await save_photo(form.get("photo"))
    if not photo:
        raise ValueError(t("admin.variant_photo_required"))

    def _update():
        with connect() as conn:
            return conn.execute(
                "UPDATE product_variants SET photo=%s WHERE id=%s RETURNING id",
                (photo, variant_id),
            ).fetchone()

    try:
        updated = await run_in_threadpool(_update)
    except Exception:
        await run_in_threadpool(remove_unused_photo, photo)
        raise
    if not updated:
        await run_in_threadpool(remove_unused_photo, photo)
        raise ValueError(t("errors.size_not_found"))
    return redirect("/admin", request, t("admin.variant_photo_saved"))


@app.post("/admin/products/{product_id}/variants/add")
async def admin_add_variant(request: Request, product_id: int):
    """Добавление нового варианта исполнения мебели в админ-панели."""
    await run_in_threadpool(require_admin, request)
    form = await request.form()
    variant_name = str(form.get("variant_name", "")).strip()
    variant_name_en = str(form.get("variant_name_en", "")).strip()
    if not variant_name:
        raise ValueError(t("errors.size_not_found"))
    stock_val = integer(
        str(form.get("stock", "")).strip() or "0", t("product.stock_increase")
    )
    if not 0 <= stock_val <= 99999:
        raise ValueError(t("errors.stock_range"))
    entered_price = str(form.get("price", "")).strip()
    v_price = price_value(entered_price) if entered_price else None
    photo = await save_photo(form.get("photo"))
    if not photo:
        raise ValueError(t("admin.variant_photo_required"))

    def _insert():
        with connect() as conn:
            conn.execute(
                """INSERT INTO product_variants (product_id, variant_name, variant_name_en, stock, price, photo)
                   VALUES (%s, %s, %s, %s, %s, %s)
                   ON CONFLICT (product_id, variant_name) DO UPDATE
                   SET variant_name_en=EXCLUDED.variant_name_en, stock=EXCLUDED.stock,
                       price=EXCLUDED.price, photo=EXCLUDED.photo""",
                (product_id, variant_name, variant_name_en, stock_val, v_price, photo),
            )

    try:
        await run_in_threadpool(_insert)
    except Exception:
        await run_in_threadpool(remove_unused_photo, photo)
        raise
    return redirect(
        safe_next(form.get("next", "/admin")), request, t("product.saved_notice")
    )


@app.post("/admin/variants/{variant_id}/delete")
async def admin_delete_variant(request: Request, variant_id: int):
    """Удаление неиспользуемого варианта мебели."""
    await run_in_threadpool(require_admin, request)
    form = await request.form()

    def _delete():
        with connect() as conn:
            conn.execute("DELETE FROM product_variants WHERE id=%s", (variant_id,))

    try:
        await run_in_threadpool(_delete)
    except psycopg.errors.ForeignKeyViolation:
        raise ValueError(t('admin.variant_in_orders'))
    return redirect(safe_next(form.get("next", "/admin")), request)


@app.get("/admin/orders")
def admin_orders(request: Request):
    """Отображение заказов и доступных действий менеджера."""
    require_admin(request)
    orders = rows(
        "SELECT o.*,u.phone FROM orders o JOIN users u ON u.id=o.user_id ORDER BY o.id DESC"
    )
    for order in orders:
        order["items"] = rows(
            "SELECT name,name_en,model,variant_name,variant_name_en,quantity,photo,unit_price,unit_price*quantity AS line_total FROM order_items WHERE order_id=%s ORDER BY id",
            (order["id"],),
        )
    return view(request, "admin/orders.html", orders=orders)


@app.post("/admin/orders/{order_id}/accept")
def admin_accept(request: Request, order_id: int):
    """Принятие нового заказа с ранее зарезервированными товарами."""
    require_admin(request)
    shop.transition_order(order_id, "accepted")
    return redirect("/admin/orders", request, t('order.accepted_notice'))


@app.post("/admin/orders/{order_id}/reject")
def admin_reject(request: Request, order_id: int):
    """Отклонение заказа с возвратом резерва и списанных баллов."""
    require_admin(request)
    shop.transition_order(order_id, "rejected")
    return redirect("/admin/orders", request, t('order.rejected_notice'))


@app.post("/admin/orders/{order_id}/complete")
def admin_complete(request: Request, order_id: int):
    """Завершение заказа с однократным начислением пяти процентов баллами."""
    require_admin(request)
    shop.transition_order(order_id, "completed")
    return redirect(
        "/admin/orders",
        request,
        t('order.completed_notice'),
    )


@app.post("/admin/orders/{order_id}/cancel")
def admin_cancel(request: Request, order_id: int):
    """Отмена незавершённого заказа с возвратом резерва и баллов."""
    require_admin(request)
    shop.transition_order(order_id, "cancelled")
    return redirect("/admin/orders", request, t('order.cancelled_notice'))


if os.getenv('PAYMENTS_ENABLED', 'false').lower() == 'true':
    from backend.payment_routes import install
    install(app, templates)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
    )
