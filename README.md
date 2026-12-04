# Мебельный магазин «Красный стул»

Веб-приложение интернет-магазина мебели, разработанное по архитектуре и стеку методического руководства:
- **Backend:** Python 3.12, FastAPI, Uvicorn, Jinja2, параметризованный SQL через `psycopg`, транзакции с `SELECT ... FOR UPDATE`.
- **Frontend:** Серверный рендеринг Jinja2, HTMX 2.0.11, Alpine.js 3.17.5, Tailwind CSS 4.3.3, светлая/тёмная/системная тема (`theme.js`), двуязычный интерфейс `RU` / `EN`.
- **База данных:** PostgreSQL (`furniture_store`), готовый SQL-дамп со всеми 8 товарами и вариантами лежит в `database/furniture_store_backup.sql`.
- **Дополнительные модули:**
  - Онлайн-оплата и возвраты через тестовый API ЮKassa (`PAYMENTS_ENABLED=true`, `database/payments_schema.sql`, `backend/payments.py`, `backend/payment_routes.py`).
  - Серверное кэширование описаний товаров в Redis (`REDIS_URL`, `database/cache.sql`, `backend/backend_cache.py`).
  - Контейнеризация Docker (`Dockerfile`, `compose.yaml`, `compose.redis.yaml`, `manage.py`).
  - Шаблоны для публикации на VPS с Nginx, systemd и Certbot (`deploy/vps/`).
  - Общедоступные документы магазина и политика cookie (`/legal/*`).

---

## Быстрый запуск с GitHub на чистом компьютере в классе (VS Code + pgAdmin 4)

Ниже пошаговая инструкция для учебного компьютера с интернетом, на котором установлены только **VS Code**, **pgAdmin 4** (PostgreSQL), **Python** и **Git**, а базы данных и проекта ещё нет.

### 1. Скачайте проект с GitHub и откройте в VS Code
В терминале (или PowerShell) выберите папку для работы (например, Рабочий стол) и выполните:
```powershell
git clone https://github.com/makrosses/web-app-red-chair.git krasny_stul
cd krasny_stul
code .
```
*(Если команда `code .` не сработает, просто откройте папку `krasny_stul` вручную через `File` → `Open Folder...` в VS Code и откройте терминал `Ctrl+~`.)*

---

### 2. Создайте пустую базу `furniture_store` в pgAdmin 4
1. Откройте **pgAdmin 4** (при первом запуске введите мастер-пароль, если программа его запросит).
2. В левом дереве раскройте **Servers** → ваш сервер **PostgreSQL** (введите и запомните пароль пользователя `postgres`).
3. Нажмите правой кнопкой мыши на **Databases** → **Create** → **Database...**.
4. В поле **Database** введите строго `furniture_store` (владелец `postgres`) и нажмите **Save**.

---

### 3. Создайте `.env` и виртуальное окружение `.venv`
В терминале VS Code внутри папки `krasny_stul` выполните:

```powershell
Copy-Item .env.example .env
```
Откройте файл `.env` в VS Code и впишите пароль PostgreSQL от компьютера в классе в строку `DATABASE_URL`:
```env
DATABASE_URL=postgresql://postgres:ПАРОЛЬ_ОТ_POSTGRES@127.0.0.1:5432/furniture_store
```

Затем создайте окружение и установите библиотеки:
```powershell
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```
*(Если на компьютере несколько версий Python, используйте `py -3.12 -m venv .venv`.)*

---

### 4. Восстановите готовую базу данных из бэкапа
В репозитории уже лежит готовый дамп `database/furniture_store_backup.sql` (8 товаров `KS-01`–`KS-08`, 17 вариантов, демо-заказы и триггер кэша; все картинки товаров и лампы уже включены в проект).

Выберите любой из двух удобных способов:

**Способ А — одной командой прямо в терминале VS Code (быстрее всего):**
```powershell
python -c "from pathlib import Path; from backend.database import connect; conn = connect(); conn.execute(Path('database/furniture_store_backup.sql').read_text(encoding='utf-8')); conn.commit(); conn.close()"
python -m scripts.setup_admin_2fa
```

**Способ Б — через pgAdmin 4:**
1. В pgAdmin 4 нажмите правой кнопкой мыши по базе `furniture_store` → **Query Tool**.
2. Нажмите значок папки (**Open File**), выберите файл `krasny_stul/database/furniture_store_backup.sql`.
3. Нажмите кнопку запуска (**Execute Script / F5**) и дождитесь сообщения об успешном выполнении.
4. После этого в терминале VS Code выполните `python -m scripts.setup_admin_2fa`.

> *(Если вдруг понадобится создать полностью пустые таблицы без товаров, вместо восстановления дампа выполните `python -m scripts.init_db` и `python -m scripts.setup_admin_2fa`.)*

---

### 5. Скачайте локальные скрипты интерфейса и соберите CSS
```powershell
python -m scripts.build_assets
```
Команда автоматически скачает `htmx.min.js`, `alpine.min.js` и `tailwindcss.exe` (с проверкой контрольных сумм SHA-256) и соберёт `frontend/static/css/app.css`.

---

### 6. Запустите сайт
```powershell
python -m backend.main
```
Откройте в браузере:
- **Каталог магазина:** `http://127.0.0.1:8000`
- **Панель администратора** (скрыта из верхнего меню, вход по прямому адресу): `http://127.0.0.1:8000/admin/login`
  - логин и пароль из `.env` (по умолчанию `admin` / `Admin12345!`), учебный SMS-код: `654321`.
- **Вход покупателя:** `/login` — демо-номер `+79001234567` (уже с баллами и историей заказов из бэкапа) или любой другой российский номер, учебный SMS-код: `123456`.

### Возможные мелочи в классе
- **Порт `8000` занят:** укажите в `.env` `PORT=8001` и `APP_BASE_URL=http://127.0.0.1:8001` и перезапустите `python -m backend.main`.
- **Ошибка подключения к БД (`503`):** проверьте, что в PostgreSQL создана база именно с именем `furniture_store`, а пароль и порт в `.env` совпадают с pgAdmin 4.

---

## Дополнительные модули

- **Оплата ЮKassa:** задайте `PAYMENTS_ENABLED=true`, `YOOKASSA_SHOP_ID`, `YOOKASSA_SECRET_KEY=test_...`, `APP_BASE_URL` в `.env`, затем выполните `python -m scripts.init_payments`.
- **Кэш Redis:** установите `python -m pip install -r requirements-redis.txt`, выполните `python -m scripts.init_cache` и задайте `REDIS_URL=redis://127.0.0.1:6379/0`.
- **Docker:** `python manage.py docker-check`, затем `python manage.py docker-up` (или `python manage.py docker-up-redis`).

## Автоматические тесты

```powershell
python -m pytest tests -v
```
