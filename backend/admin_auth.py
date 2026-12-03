"""Вход администратора по логину, паролю и демонстрационному SMS-коду."""
from backend.i18n import t
import hashlib
import hmac
import os
import re
import secrets
import time

import psycopg

from backend.database import connect

CHALLENGE_SECONDS = 300
SESSION_SECONDS = 8 * 60 * 60
ATTEMPT_SECONDS = 300
MAX_FAILURES = 5


class AuthFailure(Exception):
    """Ошибка входа с сообщением для пользователя и кодом HTTP."""

    def __init__(self, message, status=401):
        """Сохранение сообщения для формы входа."""
        super().__init__(message)
        self.status = status


class SetupRequired(AuthFailure):
    """Ошибка неполной настройки административного входа."""

    def __init__(self, message_id=None):
        """Выбор сообщения о недостающих настройках или таблицах."""
        super().__init__(t(message_id or 'errors.admin_config'), 503)


def now():
    """Получение текущего времени сервера в секундах."""
    return int(time.time())


def masked_phone(phone):
    """Маскировка телефона с сохранением кода страны и последних четырёх цифр."""
    return phone[:2] + ' ••• ••• ' + phone[-4:]


def credentials():
    """Чтение настроек входа и вычисление их контрольного значения."""
    login = os.getenv('ADMIN_LOGIN', '').strip()
    password = os.getenv("ADMIN_PASSWORD", "")
    phone = os.getenv('ADMIN_PHONE', '').strip()
    code = os.getenv('ADMIN_SMS_DEMO_CODE', '').strip()
    if not login or len(login) > 100 or len(password) < 10:
        raise SetupRequired()
    if not re.fullmatch(r'\+7[0-9]{10}', phone):
        raise SetupRequired()
    if not re.fullmatch(r'[0-9]{6}', code):
        raise SetupRequired()
    fingerprint = hmac.new(
        os.getenv("SECRET_KEY", "").encode(),
        '\0'.join((login, password, phone, code)).encode(),
        hashlib.sha256,
    ).hexdigest()
    return login, password, phone, code, fingerprint


def token_hash(token):
    """Вычисление хеша токена проверки или административного сеанса."""
    return hashlib.sha256(token.encode()).hexdigest()


def _state(conn, fingerprint, timestamp):
    """Подготовка счётчика попыток и удаление просроченных проверок и сеансов."""
    if conn.execute("SELECT to_regclass('admin_auth_state') AS name").fetchone()['name'] is None:
        raise SetupRequired('errors.admin_2fa_setup')
    conn.execute(
        """INSERT INTO admin_auth_state (id,credential_fingerprint)
           VALUES (1,%s) ON CONFLICT (id) DO NOTHING""",
        (fingerprint,),
    )
    state = conn.execute("SELECT * FROM admin_auth_state WHERE id=1 FOR UPDATE").fetchone()
    if state['credential_fingerprint'] != fingerprint:
        conn.execute(
            """UPDATE admin_auth_state SET credential_fingerprint=%s,
               failures=0,window_started=%s,blocked_until=0 WHERE id=1""",
            (fingerprint, timestamp),
        )
        state.update(credential_fingerprint=fingerprint, failures=0, window_started=timestamp, blocked_until=0)
    if state['window_started'] + ATTEMPT_SECONDS <= timestamp and state['blocked_until'] <= timestamp:
        conn.execute(
            "UPDATE admin_auth_state SET failures=0,window_started=%s,blocked_until=0 WHERE id=1",
            (timestamp,),
        )
        state.update(failures=0, window_started=timestamp, blocked_until=0)
    conn.execute("DELETE FROM admin_login_challenges WHERE expires_at<=%s", (timestamp,))
    conn.execute("DELETE FROM admin_sessions WHERE expires_at<=%s", (timestamp,))
    return state


def _failed(conn, state, timestamp):
    """Учёт неудачных попыток и определение срока блокировки входа."""
    failures = state['failures'] + 1
    blocked = timestamp + ATTEMPT_SECONDS if failures >= MAX_FAILURES else 0
    conn.execute(
        "UPDATE admin_auth_state SET failures=%s,blocked_until=%s WHERE id=1",
        (failures, blocked),
    )
    return AuthFailure(t('errors.too_many_attempts'), 429) if blocked else None


def code_hash(token, code):
    """Вычисление HMAC для SMS-кода и токена текущей проверки."""
    return hmac.new(
        os.getenv('SECRET_KEY', '').encode(),
        (token + '\0' + str(code)).encode(),
        hashlib.sha256,
    ).hexdigest()


def begin_login(session, login, password):
    """Проверка логина и пароля с созданием запроса SMS-подтверждения."""
    expected_login, expected, _, code, fingerprint = credentials()
    timestamp = now()
    error = None
    challenge = None
    login_ok = secrets.compare_digest(str(login).strip().encode(), expected_login.encode())
    password_ok = secrets.compare_digest(str(password).encode(), expected.encode())
    with connect() as conn:
        state = _state(conn, fingerprint, timestamp)
        for key, table in [('admin_challenge', 'admin_login_challenges'), ('admin_session', 'admin_sessions')]:
            if previous := session.pop(key, None):
                conn.execute(f'DELETE FROM {table} WHERE token_hash=%s', (token_hash(previous),))
        if state['blocked_until'] > timestamp:
            error = AuthFailure(t('errors.too_many_attempts'), 429)
        elif not (login_ok and password_ok):
            error = _failed(conn, state, timestamp) or AuthFailure(t('errors.admin_credentials'))
        else:
            challenge = secrets.token_urlsafe(32)
            conn.execute(
                """INSERT INTO admin_login_challenges
                   (token_hash,credential_fingerprint,code_hash,expires_at) VALUES (%s,%s,%s,%s)""",
                (token_hash(challenge), fingerprint, code_hash(challenge, code), timestamp + CHALLENGE_SECONDS),
            )
    session.pop('is_admin', None)
    if error:
        raise error
    session['admin_challenge'] = challenge


def pending(session):
    """Подготовка скрытого номера и учебного кода для второго шага."""
    token = session.get('admin_challenge', '')
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}', str(token)):
        return None
    _, _, phone, code, fingerprint = credentials()
    with connect() as conn:
        challenge = conn.execute(
            """SELECT 1 FROM admin_login_challenges
               WHERE token_hash=%s AND credential_fingerprint=%s AND expires_at>%s""",
            (token_hash(token), fingerprint, now()),
        ).fetchone()
    return {'phone': masked_phone(phone), 'demo_code': code} if challenge else None


def verify_login(session, code):
    """Проверка SMS-кода и создание административного сеанса."""
    _, _, _, _, fingerprint = credentials()
    token = session.get('admin_challenge', '')
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}', str(token)):
        raise AuthFailure(t('errors.admin_credentials_needed'))
    timestamp = now()
    error = None
    admin_token = None
    with connect() as conn:
        state = _state(conn, fingerprint, timestamp)
        challenge = conn.execute(
            """SELECT * FROM admin_login_challenges
               WHERE token_hash=%s AND credential_fingerprint=%s AND expires_at>%s FOR UPDATE""",
            (token_hash(token), fingerprint, timestamp),
        ).fetchone()
        if state['blocked_until'] > timestamp:
            error = AuthFailure(t('errors.too_many_attempts'), 429)
        elif not challenge:
            error = AuthFailure(t('errors.admin_check_expired'))
        else:
            valid = re.fullmatch(r'[0-9]{6}', str(code)) and secrets.compare_digest(
                challenge['code_hash'], code_hash(token, code)
            )
            if not valid:
                error = _failed(conn, state, timestamp) or AuthFailure(t('errors.admin_sms_code'))
            else:
                admin_token = secrets.token_urlsafe(32)
                conn.execute("DELETE FROM admin_login_challenges WHERE token_hash=%s", (token_hash(token),))
                old_session = session.get('admin_session')
                if old_session:
                    conn.execute("DELETE FROM admin_sessions WHERE token_hash=%s", (token_hash(old_session),))
                conn.execute(
                    """INSERT INTO admin_sessions
                       (token_hash,credential_fingerprint,expires_at) VALUES (%s,%s,%s)""",
                    (token_hash(admin_token), fingerprint, timestamp + SESSION_SECONDS),
                )
                conn.execute(
                    "UPDATE admin_auth_state SET failures=0,window_started=%s,blocked_until=0 WHERE id=1",
                    (timestamp,),
                )
    if error:
        raise error
    session.pop('admin_challenge', None)
    session.pop('is_admin', None)
    session['admin_session'] = admin_token
    session['csrf_token'] = secrets.token_urlsafe(32)


def authenticated(session):
    """Проверка срока и действительности административного сеанса."""
    token = session.get('admin_session', '')
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}', str(token)):
        return False
    try:
        _, _, _, _, fingerprint = credentials()
        with connect() as conn:
            return bool(
                conn.execute(
                    """SELECT 1 FROM admin_sessions WHERE token_hash=%s
                       AND credential_fingerprint=%s AND expires_at>%s""",
                    (token_hash(token), fingerprint, now()),
                ).fetchone()
            )
    except (SetupRequired, psycopg.errors.UndefinedTable):
        return False


def logout(session):
    """Отзыв токенов проверки и сеанса при выходе администратора."""
    with connect() as conn:
        if token := session.get('admin_session'):
            conn.execute("DELETE FROM admin_sessions WHERE token_hash=%s", (token_hash(token),))
        if token := session.get('admin_challenge'):
            conn.execute("DELETE FROM admin_login_challenges WHERE token_hash=%s", (token_hash(token),))
    session.pop('admin_session', None)
    session.pop('admin_challenge', None)
    session.pop('is_admin', None)
    session['csrf_token'] = secrets.token_urlsafe(32)
