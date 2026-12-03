"""Команды Python для запуска магазина «Красный стул» в Docker с необязательным Redis."""

import argparse
import asyncio
import os
from pathlib import Path
import shutil
import subprocess

BASE = Path(__file__).resolve().parent


def compose(*arguments, with_redis=False):
    """Запуск Compose из корня проекта с отдельной передачей аргументов."""
    docker = shutil.which("docker")
    if not docker:
        raise SystemExit(
            "Install Docker Desktop, enable its WSL 2 engine, then reopen the terminal."
        )
    command = [
        docker,
        "compose",
        "--project-directory",
        str(BASE),
        "-f",
        str(BASE / "compose.yaml"),
    ]
    optional_file = BASE / "compose.redis.yaml"
    if with_redis and optional_file.is_file():
        command.extend(["-f", str(optional_file)])
    return subprocess.run([*command, *arguments], cwd=BASE).returncode


def docker_check():
    """Проверка работающего Linux-движка Docker."""
    docker = shutil.which("docker")
    if not docker:
        raise SystemExit(
            "Docker Desktop is not available. Install it and reopen the terminal."
        )
    result = subprocess.run(
        [docker, "info", "--format", "{{.OSType}}"],
        capture_output=True,
        text=True,
    )
    if result.returncode or result.stdout.strip() != "linux":
        raise SystemExit(
            "Start Docker Desktop. Enable WSL 2 based engine and Linux containers, then try again."
        )
    print(
        "Docker Linux engine: OK. In Docker Desktop check Settings > General > Use WSL 2 based engine."
    )


async def cache_check():
    """Проверка Redis и кэша товара без вывода служебных секретов."""
    from backend.database import row

    url = os.getenv("REDIS_URL", "").strip()
    if not url:
        raise SystemExit(
            "Redis отключён. Для дополнительной проверки используйте python manage.py docker-up-redis, "
            "затем python manage.py docker-cache-check."
        )
    try:
        from backend.backend_cache import CatalogCache
    except ModuleNotFoundError as error:
        if error.name == "redis" or (error.name or "").startswith("redis."):
            raise SystemExit(
                "Устанавливаем необязательные библиотеки: python -m pip install -r requirements-redis.txt"
            ) from error
        raise

    cache = CatalogCache(url, int(os.getenv("CACHE_TTL_SECONDS", "60")))
    try:
        await cache.client.ping()
        print("Redis PING: OK")
        product = await asyncio.to_thread(
            row, "SELECT id, cache_version FROM products WHERE is_active ORDER BY id LIMIT 1"
        )
        if product:
            _, status1 = await cache.product(product["id"])
            second, status2 = await cache.product(product["id"])
            ttl = await cache.client.ttl(cache.key(product["id"], second["cache_version"]))
            print(f"Product cache: {status1} -> {status2}; remaining TTL: {ttl} s")
            assert status2 == "HIT" and 0 < ttl <= cache.ttl
    finally:
        await cache.close()


def main():
    """Обработка команд запуска, проверки и остановки сервисов."""
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action",
        choices=[
            "docker-check",
            "docker-up",
            "docker-up-redis",
            "docker-status",
            "docker-logs",
            "docker-stop",
            "docker-down",
            "docker-test",
            "docker-test-redis",
            "docker-cache-check",
            "cache-check",
        ],
    )
    action = parser.parse_args().action
    if action == "docker-check":
        docker_check()
        return
    if action == "cache-check":
        asyncio.run(cache_check())
        return
    if action in ("docker-up-redis", "docker-test-redis", "docker-cache-check"):
        if not (BASE / "compose.redis.yaml").is_file():
            raise SystemExit("Для Redis сначала записываем compose.redis.yaml.")

    startup = ["up", "--build", "--detach", "--wait", "--wait-timeout", "180", "--remove-orphans"]
    commands = {
        "docker-up": startup,
        "docker-up-redis": startup,
        "docker-status": ["ps"],
        "docker-logs": ["logs", "--tail", "80"],
        "docker-stop": ["stop"],
        "docker-down": ["down"],
        "docker-test": ["exec", "-T", "web", "python", "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"],
        "docker-test-redis": [
            "exec",
            "-T",
            "-e",
            "REDIS_TEST_URL=redis://redis:6379/15",
            "web",
            "python",
            "-c",
            "import redis, pytest; raise SystemExit(pytest.main(['tests', '-q', '-p', 'no:cacheprovider']))",
        ],
        "docker-cache-check": ["exec", "-T", "web", "python", "manage.py", "cache-check"],
    }
    if action in ("docker-up", "docker-up-redis"):
        docker_check()
    with_redis = action in (
        "docker-up-redis",
        "docker-status",
        "docker-logs",
        "docker-stop",
        "docker-down",
        "docker-test-redis",
        "docker-cache-check",
    )
    raise SystemExit(compose(*commands[action], with_redis=with_redis))


if __name__ == "__main__":
    main()
