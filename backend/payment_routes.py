"""Маршруты тестовой оплаты в основном приложении «Красный стул»."""
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from starlette.concurrency import run_in_threadpool

from backend import payments
from backend.security import require_admin, require_user

router = APIRouter()


@router.post('/orders/{order_id}/payment')
def pay(request: Request, order_id: int):
    """Создание оплаты собственного принятого заказа покупателя."""
    user = require_user(request)
    payment = payments.create(order_id, user['id'])
    if payment['status'] == 'pending' and payment['confirmation_url']:
        return RedirectResponse(payment['confirmation_url'], status_code=303)
    return RedirectResponse(f'/orders/{order_id}', status_code=303)


@router.post('/orders/{order_id}/payment/check')
def check(request: Request, order_id: int):
    """Проверка платежа с проверкой принадлежности заказа."""
    user = require_user(request)
    with payments.connect() as conn:
        payments.lock_order(conn, order_id, user['id'])
        payment = payments.latest(conn, order_id)
    if payment:
        payments.refresh(payment['id'], user['id'])
    return RedirectResponse(f'/orders/{order_id}', status_code=303)


@router.get('/payments/return/{attempt_id}')
def returned(request: Request, attempt_id: UUID):
    """Возврат покупателя в заказ после проверки платежа сервером."""
    user = require_user(request)
    payment = payments.refresh(attempt_id, user['id'])
    return RedirectResponse(f"/orders/{payment['order_id']}", status_code=303)


@router.post('/admin/orders/{order_id}/payment/check')
def admin_check(request: Request, order_id: int):
    """Проверка состояния оплаты из административной панели."""
    require_admin(request)
    with payments.connect() as conn:
        payments.lock_order(conn, order_id)
        payment = payments.latest(conn, order_id)
    if payment:
        if payment['provider_id'] is None:
            with payments.connect() as conn:
                owner = payments.lock_order(conn, order_id)['user_id']
            payments.create(order_id, owner)
        else:
            payments.refresh(payment['id'])
    return RedirectResponse('/admin/orders', status_code=303)


@router.post('/admin/orders/{order_id}/refund')
def admin_refund(request: Request, order_id: int):
    """Возврат тестовой оплаты и отмена принятого заказа."""
    require_admin(request)
    payments.refund(order_id)
    return RedirectResponse('/admin/orders', status_code=303)


@router.post('/payments/yookassa/webhook', name='yookassa_webhook')
async def notification(request: Request):
    """Приём уведомления с повторной проверкой объекта через API."""
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > 32768:
            raise payments.PaymentError('payment.invalid_response', 413)
    try:
        import json
        body = json.loads(raw)
        if not isinstance(body, dict):
            raise ValueError
    except (ValueError, UnicodeDecodeError):
        raise payments.PaymentError('payment.invalid_response', 400) from None
    await run_in_threadpool(payments.webhook, body)
    return {'status': 'ok'}


def install(app, templates):
    """Подключение маршрутов оплаты к основному приложению и шаблонам."""
    app.include_router(router)
    templates.env.globals['payment_summary'] = payments.summary
    templates.env.globals['payments_enabled'] = True

    async def payment_error(request, exc):
        """Подготовка страницы ошибки оплаты без служебных секретов."""
        from backend.main import view
        return await run_in_threadpool(
            view, request, 'error.html', status_code=exc.status, status=exc.status, message=str(exc)
        )

    app.add_exception_handler(payments.PaymentError, payment_error)
