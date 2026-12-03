"""Тестовая оплата заказов магазина «Красный стул» с сохранением попыток в PostgreSQL."""
from datetime import datetime, timezone
from decimal import Decimal
import os
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import httpx2

from backend.database import connect, row
from backend.i18n import t

API_CLIENT = httpx2.Client
TERMINAL = {'succeeded', 'canceled'}


class PaymentError(Exception):
    """Ошибка оплаты с сообщением для страницы без реквизитов провайдера."""

    def __init__(self, message_id, status=409):
        """Сохранение переведённого сообщения и кода HTTP."""
        super().__init__(t(message_id))
        self.status = status


def enabled():
    """Проверка настройки включения онлайн-оплаты."""
    return os.getenv('PAYMENTS_ENABLED', 'false').lower() == 'true'


def settings():
    """Чтение и проверка тестовых реквизитов оплаты."""
    shop_id = os.getenv('YOOKASSA_SHOP_ID', '').strip()
    secret = os.getenv('YOOKASSA_SECRET_KEY', '').strip()
    base = os.getenv('APP_BASE_URL', 'http://127.0.0.1:8000').rstrip('/')
    parsed = urlsplit(base)
    local = parsed.hostname in ('127.0.0.1', 'localhost')
    valid_url = (parsed.scheme == 'https' or (parsed.scheme == 'http' and local))
    if (
        not enabled() or not shop_id.isdigit() or not secret.startswith('test_')
        or not valid_url or not parsed.netloc or parsed.username or parsed.password
        or parsed.query or parsed.fragment or parsed.path not in ('', '/')
    ):
        raise PaymentError('payment.config_error', 503)
    return shop_id, secret, base


def configured():
    """Проверка готовности настроек без передачи реквизитов странице."""
    try:
        settings()
        return True
    except PaymentError:
        return False


def api(method, path, payload=None, key=None):
    """Запрос к API по HTTPS с ограниченным временем ожидания."""
    shop_id, secret, _ = settings()
    headers = {'Idempotence-Key': str(key)} if key else {}
    try:
        with API_CLIENT(timeout=10, follow_redirects=False) as client:
            response = client.request(
                method, 'https://api.yookassa.ru/v3/' + path,
                auth=(shop_id, secret), headers=headers, json=payload,
            )
            response.raise_for_status()
            return response.json()
    except (httpx2.HTTPError, ValueError):
        raise PaymentError('payment.api_error', 502) from None


def lock_order(conn, order_id, owner_id=None):
    """Блокировка покупателя и его заказа в общем порядке."""
    owner = conn.execute('SELECT user_id FROM orders WHERE id=%s', (order_id,)).fetchone()
    if not owner or (owner_id is not None and owner['user_id'] != owner_id):
        raise PaymentError('errors.order_not_found', 404)
    conn.execute('SELECT id FROM users WHERE id=%s FOR UPDATE', (owner['user_id'],))
    return conn.execute('SELECT * FROM orders WHERE id=%s FOR UPDATE', (order_id,)).fetchone()


def latest(conn, order_id):
    """Чтение последней попытки оплаты заказа."""
    return conn.execute(
        'SELECT * FROM payments WHERE order_id=%s ORDER BY created_at DESC, id DESC LIMIT 1',
        (order_id,),
    ).fetchone()


def summary(order):
    """Подготовка сведений об оплате доступного для просмотра заказа."""
    if not order.get('payment_required'):
        return None
    payment = row(
        'SELECT * FROM payments WHERE order_id=%s ORDER BY created_at DESC, id DESC LIMIT 1',
        (order['id'],),
    )
    status = payment['status'] if payment else ''
    refund_status = payment['refund_status'] if payment else 'none'
    return {
        'attempt': payment,
        'configured': configured(),
        'required': True,
        'status_label': {
            'creating': t('payment.status.creating'),
            'pending': t('payment.status.pending'),
            'succeeded': t('payment.status.succeeded'),
            'canceled': t('payment.status.canceled'),
        }.get(status, t('payment.unpaid')),
        'refund_label': {
            'none': t('payment.refund.none'),
            'creating': t('payment.refund.creating'),
            'pending': t('payment.refund.pending'),
            'succeeded': t('payment.refund.succeeded'),
            'canceled': t('payment.refund.canceled'),
        }[refund_status],
    }


def recent(started):
    """Проверка возможности повтора в пределах 23 часов."""
    if started is None or (datetime.now(timezone.utc) - started).total_seconds() >= 23 * 3600:
        raise PaymentError('payment.retry_expired')


def prepare(order_id, owner_id):
    """Сохранение суммы и ключа попытки до сетевого запроса."""
    shop_id, _, base = settings()
    with connect() as conn:
        order = lock_order(conn, order_id, owner_id)
        if order['status'] != 'accepted' or not order['payment_required']:
            raise PaymentError('payment.order_not_ready')
        payment = latest(conn, order_id)
        if payment and payment['status'] != 'canceled':
            if payment['shop_id'] != shop_id:
                raise PaymentError('payment.config_error', 503)
            return payment
        identity = uuid4()
        return conn.execute(
            """INSERT INTO payments (id,order_id,shop_id,amount,idempotence_key,return_url)
               VALUES (%s,%s,%s,%s,%s,%s) RETURNING *""",
            (identity, order_id, shop_id, order['total'], uuid4(), f'{base}/payments/return/{identity}'),
        ).fetchone()


def confirmation_url(value):
    """Проверка HTTPS-адреса платёжной страницы провайдера."""
    parsed = urlsplit(value)
    host = parsed.hostname or ''
    valid_host = any(host == name or host.endswith('.' + name) for name in ('yookassa.ru', 'yoomoney.ru'))
    if parsed.scheme != 'https' or not valid_host or parsed.username or parsed.password:
        raise PaymentError('payment.invalid_response', 502)
    return value


def verify_payment(data, payment, expected_id=None):
    """Сверка реквизитов тестового платежа с сохранённой попыткой."""
    try:
        identity = UUID(data['id'])
        valid = (
            data['test'] is True
            and data['recipient']['account_id'] == payment['shop_id']
            and data['metadata']['order_id'] == str(payment['order_id'])
            and data['metadata']['attempt_id'] == str(payment['id'])
            and Decimal(data['amount']['value']) == payment['amount']
            and data['amount']['currency'] == payment['currency']
            and data['status'] in ('pending', 'succeeded', 'canceled')
            and (data['status'] != 'succeeded' or data['paid'] is True)
            and (expected_id is None or identity == UUID(str(expected_id)))
        )
        url = data.get('confirmation', {}).get('confirmation_url', '')
        if url:
            confirmation_url(url)
    except (KeyError, TypeError, ValueError, ArithmeticError):
        valid = False
    if not valid:
        raise PaymentError('payment.invalid_response', 502)
    return identity, data['status'], url


def save_payment(payment, data, expected_id=None):
    """Сохранение ответа без замены окончательного состояния на pending."""
    identity, status, url = verify_payment(data, payment, expected_id)
    with connect() as conn:
        lock_order(conn, payment['order_id'])
        current = conn.execute('SELECT * FROM payments WHERE id=%s FOR UPDATE', (payment['id'],)).fetchone()
        if current['provider_id'] and current['provider_id'] != identity:
            raise PaymentError('payment.invalid_response', 502)
        if current['status'] in TERMINAL:
            if status in TERMINAL and status != current['status']:
                raise PaymentError('payment.invalid_response', 502)
            return current
        return conn.execute(
            """UPDATE payments SET provider_id=%s,status=%s,
               confirmation_url=%s,updated_at=CURRENT_TIMESTAMP WHERE id=%s RETURNING *""",
            (identity, status, url or current['confirmation_url'], payment['id']),
        ).fetchone()


def create(order_id, owner_id):
    """Создание или повторное использование попытки оплаты заказа."""
    payment = prepare(order_id, owner_id)
    if payment['status'] != 'creating':
        return payment
    recent(payment['created_at'])
    payload = {
        'amount': {'value': f"{payment['amount']:.2f}", 'currency': 'RUB'},
        'capture': True,
        'confirmation': {'type': 'redirect', 'return_url': payment['return_url']},
        'description': f"Krasny Stul order #{order_id}",
        'metadata': {'order_id': str(order_id), 'attempt_id': str(payment['id'])},
    }
    return save_payment(payment, api('POST', 'payments', payload, payment['idempotence_key']))


def refresh(attempt_id, owner_id=None):
    """Проверка владельца заказа и получение состояния платежа через API."""
    settings()
    payment = row('SELECT * FROM payments WHERE id=%s', (attempt_id,))
    if not payment:
        raise PaymentError('errors.order_not_found', 404)
    with connect() as conn:
        lock_order(conn, payment['order_id'], owner_id)
    if payment['provider_id'] is None:
        return create(payment['order_id'], owner_id) if owner_id is not None else payment
    data = api('GET', f"payments/{payment['provider_id']}")
    result = save_payment(payment, data, payment['provider_id'])
    if result['refund_id'] or result['refund_status'] == 'creating':
        return refund(result['order_id'])
    return result


def prepare_refund(order_id):
    """Сохранение ключа полного возврата перед запросом к API."""
    settings()
    with connect() as conn:
        order = lock_order(conn, order_id)
        payment = latest(conn, order_id)
        if payment and payment['refund_status'] == 'succeeded':
            return payment
        if order['status'] != 'accepted' or not order['payment_required'] or not payment or payment['status'] != 'succeeded':
            raise PaymentError('payment.refund_not_ready')
        if payment['refund_key']:
            return payment
        return conn.execute(
            """UPDATE payments SET refund_key=%s,refund_status='creating',
               refund_started_at=CURRENT_TIMESTAMP WHERE id=%s RETURNING *""",
            (uuid4(), payment['id']),
        ).fetchone()


def refund(order_id):
    """Полный возврат оплаты с последующей отменой заказа."""
    payment = prepare_refund(order_id)
    if payment['refund_status'] == 'succeeded':
        from backend.shop import transition_order
        transition_order(order_id, 'cancelled')
        return payment
    if payment['refund_id']:
        data = api('GET', f"refunds/{payment['refund_id']}")
    else:
        recent(payment['refund_started_at'])
        data = api(
            'POST', 'refunds',
            {
                'payment_id': str(payment['provider_id']),
                'amount': {'value': f"{payment['amount']:.2f}", 'currency': 'RUB'},
            },
            payment['refund_key'],
        )
    try:
        identity = UUID(data['id'])
        valid = (
            UUID(data['payment_id']) == payment['provider_id']
            and Decimal(data['amount']['value']) == payment['amount']
            and data['amount']['currency'] == 'RUB'
            and data['status'] in ('pending', 'succeeded', 'canceled')
            and (payment['refund_id'] is None or identity == payment['refund_id'])
        )
    except (KeyError, TypeError, ValueError, ArithmeticError):
        valid = False
    if not valid:
        raise PaymentError('payment.invalid_response', 502)
    with connect() as conn:
        lock_order(conn, order_id)
        current = conn.execute('SELECT * FROM payments WHERE id=%s FOR UPDATE', (payment['id'],)).fetchone()
        status = data['status']
        if current['refund_status'] in TERMINAL:
            if status in TERMINAL and status != current['refund_status']:
                raise PaymentError('payment.invalid_response', 502)
            status = current['refund_status']
        result = conn.execute(
            """UPDATE payments SET refund_id=%s,refund_status=%s,
               updated_at=CURRENT_TIMESTAMP WHERE id=%s RETURNING *""",
            (identity, status, payment['id']),
        ).fetchone()
    if result['refund_status'] == 'succeeded':
        from backend.shop import transition_order
        transition_order(order_id, 'cancelled')
    return result


def guard_transition(conn, order, target):
    """Проверка допустимости смены состояния заказа с учётом оплаты."""
    payment = latest(conn, order['id'])
    if target == 'completed':
        if not payment or payment['status'] != 'succeeded' or payment['refund_status'] != 'none':
            raise ValueError(t('payment.must_pay'))
    if target in ('cancelled', 'rejected') and payment:
        settled = payment['status'] == 'canceled' or payment['refund_status'] == 'succeeded'
        if not settled:
            raise ValueError(t('payment.resolve_before_cancel'))


def webhook(body):
    """Повторная проверка платежа через API после уведомления."""
    event = body.get('event')
    if body.get('type') != 'notification' or event not in ('payment.succeeded', 'payment.canceled', 'refund.succeeded'):
        return
    try:
        identity = UUID(body['object']['id'])
    except (KeyError, TypeError, ValueError, AttributeError):
        raise PaymentError('payment.invalid_response', 400) from None
    if event == 'refund.succeeded':
        payment = row('SELECT * FROM payments WHERE refund_id=%s', (identity,))
        if payment:
            refund(payment['order_id'])
        return
    payment = row('SELECT * FROM payments WHERE provider_id=%s', (identity,))
    if payment is None:
        try:
            attempt_id = UUID(body['object']['metadata']['attempt_id'])
        except (KeyError, TypeError, ValueError):
            return
        payment = row('SELECT * FROM payments WHERE id=%s', (attempt_id,))
    if payment:
        save_payment(payment, api('GET', f'payments/{identity}'), identity)
