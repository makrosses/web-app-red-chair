"""Подготовка локальных библиотек браузера и сборка CSS."""

from hashlib import sha256
from pathlib import Path
from urllib.request import Request, urlopen
import subprocess
import sys

BASE = Path(__file__).resolve().parents[1]
ASSETS = [
    (
        "frontend/static/vendor/htmx.min.js",
        "https://cdn.jsdelivr.net/npm/htmx.org@2.0.11/dist/htmx.min.js",
        "d6fdc75f204e6bdefa99b69bf1e6d4ac69b8a364f77929f45c13476b4000f717",
    ),
    (
        "frontend/static/vendor/alpine.min.js",
        "https://cdn.jsdelivr.net/npm/alpinejs@3.17.5/dist/cdn.min.js",
        "b4036e9e9ac22fa6f6ae1ba292e015e1f3e9c85d0d79e73e4c8eb9bb139b522e",
    ),
    (
        "tools/tailwindcss.exe",
        "https://github.com/tailwindlabs/tailwindcss/releases/download/v4.3.3/tailwindcss-windows-x64.exe",
        "e0e260ce048014e9268f6237ff18f8ccf02cef521cbd0ae04e82c2cdf7aa3955",
    ),
]


def get_asset(name: str, url: str, checksum: str) -> Path:
    """Загрузка указанной версии файла и проверка SHA-256."""
    path = BASE / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        print("Загружаем:", name, flush=True)
        request = Request(url, headers={"User-Agent": "KrasnyStul/1.0"})
        with urlopen(request, timeout=120) as response:
            data = response.read()
        if sha256(data).hexdigest() != checksum:
            raise ValueError("Не совпала контрольная сумма: " + name)
        path.write_bytes(data)
    if sha256(path.read_bytes()).hexdigest() != checksum:
        raise ValueError("Файл изменён: " + name)
    return path


def main():
    """Подготовка библиотек и сборка стилей всех шаблонов."""
    if sys.platform != "win32":
        raise SystemExit("Этот вариант сборки рассчитан на Windows x64.")
    for args in ASSETS:
        get_asset(*args)
    subprocess.run(
        [
            str(BASE / "tools/tailwindcss.exe"),
            "-i",
            "frontend/static/css/input.css",
            "-o",
            "frontend/static/css/app.css",
            "--minify",
        ],
        cwd=BASE,
        check=True,
    )
    print("Готово: frontend/static/css/app.css; HTMX и Alpine.js локальны.")


if __name__ == "__main__":
    main()
