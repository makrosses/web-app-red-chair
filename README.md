# Мебельный магазин «Красный стул»

Веб-приложение интернет-магазина мебели, разработанное по архитектуре и стеку методического руководства:
- **Backend:** Python 3.12, FastAPI, Uvicorn, Jinja2, параметризованный SQL через `psycopg`, транзакции с `SELECT ... FOR UPDATE`.
- **Frontend:** Серверный рендеринг Jinja2, HTMX 2.0.11, Alpine.js 3.17.5, Tailwind CSS 4.3.3, светлая/тёмная/системная тема (`theme.js`), двуязычный интерфейс `RU` / `EN`.
- **База данных:** PostgreSQL (`furniture_store`).
- **Дополнительные модули:**
  - Онлайн-оплата и возвраты через тестовый API ЮKassa (`PAYMENTS_ENABLED=true`, `database/payments_schema.sql`, `backend/payments.py`, `backend/payment_routes.py`).
  - Серверное кэширование описаний товаров в Redis (`REDIS_URL`, `database/cache.sql`, `backend/backend_cache.py`).
  - Контейнеризация Docker (`Dockerfile`, `compose.yaml`, `compose.redis.yaml`, `manage.py`).
  - Шаблоны для публикации на VPS с Nginx, systemd и Certbot (`deploy/vps/`).
  - Общедоступные документы магазина и политика cookie (`/legal/*`).

---

## Запуск с нуля на учебном компьютере (VS Code + pgAdmin 4)

Ниже подробная инструкция для чистого ПК в классе, где база данных ещё не создана и ничего предварительно не настроено.

### 0. Что перенести с домашнего ПК (если переносите папку / флешку)
- Скопируйте папку `krasny_stul` целиком (папку `.venv` можно **не копировать** — на новом ПК её лучше пересоздать заново, так как пути в ней привязаны к домашнему компьютеру).
- Если переносили проект через Git (`.env`, `uploads/*`, `vendor/`, `tools/`, `app.css` перечислены в `.gitignore`), дополнительно перенесите содержимое `frontend/static/uploads` (чтобы сохранились загруженные через админку фото), а при отсутствии интернета в классе — также `tools/` и `frontend/static/vendor/`.
- *(По желанию, чтобы перенести в класс уже готовый каталог из 8 товаров и заказы)* дома в **pgAdmin 4** сделайте резервную копию базы: ПКМ по `furniture_store` → **Backup...** → сохраните файл (например `furniture_store.backup`).

---

### 1. Создание базы данных `furniture_store` в pgAdmin 4
1. Откройте **pgAdmin 4** (при первом запуске введите мастер-пароль, если программа его запросит).
2. В левом дереве раскройте **Servers** → нужный сервер **PostgreSQL** (введите пароль пользователя `postgres` и запомните его — он понадобится для `.env`).
3. Нажмите правой кнопкой мыши на **Databases** → **Create** → **Database...**.
4. В поле **Database** введите строго `furniture_store`, владелец — `postgres` (или текущий суперпользователь), и нажмите **Save**.

> **Если переносите готовую базу с домашнего ПК:** сразу нажмите ПКМ по созданной базе `furniture_store` → **Restore...**, выберите сохранённый файл `furniture_store.backup` и нажмите **Restore**. В этом случае шаг 4 (`init_db`) можно пропустить — таблицы и товары уже будут внутри.

---

### 2. Открытие проекта в VS Code и настройка `.env`
1. Откройте папку `krasny_stul` в **VS Code** (`File` → `Open Folder...`).
2. Откройте встроенный терминал VS Code (`Ctrl+~` или `Terminal` → `New Terminal`).
3. Если файла `.env` в корне `krasny_stul` нет, создайте его из шаблона:
   ```powershell
   Copy-Item .env.example .env
   ```
4. Откройте файл `.env` в VS Code и проверьте строку подключения к базе — укажите пароль от PostgreSQL на учебном компьютере (и при необходимости порт, если PostgreSQL стоит не на `5432`):
   ```env
   DATABASE_URL=postgresql://postgres:ПАРОЛЬ_ОТ_POSTGRES@127.0.0.1:5432/furniture_store
   ```

---

### 3. Создание виртуального окружения `.venv` и установка библиотек
Выполните в терминале VS Code (внутри папки `krasny_stul`):

```powershell
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

> **Примечание:** строчка `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` снимает запрет PowerShell на запуск `Activate.ps1` только для текущего открытого окна терминала. Если в классе совсем нет интернета и библиотеки не скачиваются, можно заранее закинуть в папку проекта уже скачанные wheel-пакеты или перенести `.venv` на ПК с тем же путём/версией Python.

---

### 4. Создание таблиц в пустой базе данных (если не делали Restore из бэкапа)
```powershell
python -m scripts.init_db
python -m scripts.setup_admin_2fa
```
- `scripts.init_db` создаст все таблицы магазина (`schema.sql` и `admin_schema.sql`).
- `scripts.setup_admin_2fa` проверит настройки администратора в `.env` и таблицу 2FA.
- *(Необязательно, если будете показывать доп. главы 4 и 5):*
  ```powershell
  python -m scripts.init_payments
  python -m scripts.init_cache
  ```
- Если база была создана с нуля без бэкапа, каталог поначалу будет пустым — добавьте товары через панель администратора `/admin` (см. шаг 6).

---

### 5. Сборка стилей и локальных скриптов
```powershell
python -m scripts.build_assets
```
Скрипт проверит наличие локальных `htmx.min.js`, `alpine.min.js` и `tailwindcss.exe` (при необходимости докачает с проверкой SHA-256; если папки `tools/` и `vendor/` уже лежат в проекте — работает и без интернета) и соберёт `frontend/static/css/app.css`.

---

### 6. Запуск сайта и вход в систему
```powershell
python -m backend.main
```
После запуска откройте в браузере:
- **Каталог магазина:** `http://127.0.0.1:8000`
- **Панель администратора** (скрыта из верхнего меню по методичке, вход только по прямому адресу): `http://127.0.0.1:8000/admin/login`
  - логин и пароль заданы в `.env` (по умолчанию `admin` / `Admin12345!`);
  - учебный SMS-код администратора: `654321`.
- **Вход покупателя:** `/login` — любой российский номер (`+7 900 123-45-67`), учебный SMS-код: `123456`.

### Частые проблемы в классе
- **Порт `8000` занят:** укажите в `.env` `PORT=8001` и `APP_BASE_URL=http://127.0.0.1:8001`, затем перезапустите `python -m backend.main`.
- **Ошибка подключения к БД (`503`):** проверьте, что служба PostgreSQL запущена, база называется именно `furniture_store`, а пароль в `DATABASE_URL` в `.env` совпадает с паролем в pgAdmin 4.
- **`python` не найден:** попробуйте команду `py -3.12 -m venv .venv` вместо `python`.

---

## Дополнительные модули

- **Оплата ЮKassa:** задайте `PAYMENTS_ENABLED=true`, `YOOKASSA_SHOP_ID`, `YOOKASSA_SECRET_KEY=test_...`, `APP_BASE_URL` в `.env`, затем выполните `python -m scripts.init_payments`.
- **Кэш Redis:** установите `python -m pip install -r requirements-redis.txt`, выполните `python -m scripts.init_cache` и задайте `REDIS_URL=redis://127.0.0.1:6379/0`.
- **Docker:** `python manage.py docker-check`, затем `python manage.py docker-up` (или `python manage.py docker-up-redis`).

## Автоматические тесты

```powershell
python -m pytest tests -v
```
