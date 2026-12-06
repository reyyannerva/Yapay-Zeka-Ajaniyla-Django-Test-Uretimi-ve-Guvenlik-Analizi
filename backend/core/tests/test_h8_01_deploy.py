"""H8-01 / #58: Docker dağıtımı için backend tarafı — sağlık uçları, kilitli migration, sandbox daemon adresi,
statik dosya sunumu ve HTTPS yönlendirme muafiyeti.

Docker Compose'un kendisi (imaj, servisler, kalıcılık, gerçek sandbox) bu testlerle değil gerçek Compose
ortamında doğrulanır (docs/deployment/h8-01/)."""
import importlib
import threading
import time

import pytest
from django.core.management import CommandError, call_command
from django.db import connections

from core.api import health
from core.management.commands.migrate_locked import MIGRATION_LOCK_KEY
from core.sandbox import config
from core.sandbox.runner import DockerExecutor, SandboxRunner

LIVE, READY = "/api/health/live/", "/api/health/ready/"


@pytest.fixture
def broker_ok(monkeypatch):
    monkeypatch.setattr(health, "_check_broker", lambda: True)


# ------------------------------------------------------------------ sağlık uçları

@pytest.mark.django_db
def test_live_requires_no_auth_and_reports_ok(client):
    r = client.get(LIVE)
    assert r.status_code == 200 and r.json() == {"status": "ok"}
    assert "no-cache" in r["Cache-Control"] and "no-store" in r["Cache-Control"]
    assert client.head(LIVE).status_code == 200


@pytest.mark.django_db
@pytest.mark.parametrize("path", [LIVE, READY])
def test_health_endpoints_reject_unsafe_methods(client, path):
    assert client.post(path).status_code == 405
    assert client.delete(path).status_code == 405


@pytest.mark.django_db
def test_ready_checks_real_database_and_broker(client, broker_ok):
    r = client.get(READY)
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "checks": {"database": "ok", "broker": "ok", "cache": "ok"}}


@pytest.mark.django_db
def test_ready_returns_503_without_leaking_broker_error(client, monkeypatch, caplog):
    secret = "redis://:canary-redis-pass@redis:6379/0"

    class Boom:
        def __enter__(self):
            raise ConnectionError(f"Error connecting to {secret}")

        def __exit__(self, *a):
            return False

    from config.celery import app
    monkeypatch.setattr(app, "connection_for_write", lambda: Boom())
    r = client.get(READY)
    assert r.status_code == 503
    body = r.json()
    assert body["status"] == "unavailable" and body["code"] == "service_unavailable"
    assert body["checks"] == {"database": "ok", "broker": "unavailable", "cache": "ok"}
    assert body.get("request_id")  # H6-02 standart biçimi: 5xx yanıtta istek kimliği
    raw = r.content.decode()
    assert "canary" not in raw and "redis://" not in raw and "ConnectionError" not in raw
    assert "canary" not in caplog.text  # log yalnızca hata sınıfını içerir


@pytest.mark.django_db
def test_ready_reports_database_unavailable(client, monkeypatch, broker_ok):
    class BrokenCursor:
        def __enter__(self):
            raise RuntimeError("could not connect: password=canary-db-pass")

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(connections["default"], "cursor", lambda: BrokenCursor())
    assert health._check_database() is False
    r = client.get(READY)
    assert r.status_code == 503 and r.json()["checks"]["database"] == "unavailable"
    assert "canary" not in r.content.decode()


def test_real_broker_check_fails_fast_when_broker_unreachable(settings):
    """Broker gerçekten erişilemezken denetim asılı kalmadan False döner (healthcheck aralığından kısa)."""
    from config.celery import app
    app.conf.broker_url = "redis://127.0.0.1:1/0"
    try:
        start = time.monotonic()
        assert health._check_broker() is False
        assert time.monotonic() - start < 10
    finally:
        app.conf.broker_url = settings.CELERY_BROKER_URL


@pytest.mark.django_db
def test_health_endpoints_are_exempt_from_https_redirect(client, settings, broker_ok):
    settings.SECURE_SSL_REDIRECT = True
    assert client.get(LIVE).status_code == 200
    assert client.get(READY).status_code == 200
    assert client.get("/api/projects/").status_code == 301  # diğer uçlar yönlendirilmeye devam eder


# ------------------------------------------------------------------ kilitli migration

def _other_connection():
    conn = connections.create_connection("default")
    conn.ensure_connection()
    return conn


def _lock_free() -> bool:
    other = _other_connection()
    try:
        with other.cursor() as cur:
            cur.execute("SELECT pg_try_advisory_lock(%s)", [MIGRATION_LOCK_KEY])
            got = cur.fetchone()[0]
            if got:
                cur.execute("SELECT pg_advisory_unlock(%s)", [MIGRATION_LOCK_KEY])
            return bool(got)
    finally:
        other.close()


@pytest.mark.django_db(transaction=True)
def test_migrate_locked_applies_migrations_and_releases_lock(capsys):
    call_command("migrate_locked", "--wait-timeout", "5")
    out = capsys.readouterr().out
    assert "Migration kilidi alındı." in out and "Migration kilidi bırakıldı." in out
    assert "No migrations to apply" in out  # tekrarlanan çalıştırma güvenli: yeniden uygulama yok
    assert _lock_free()


@pytest.mark.django_db(transaction=True)
def test_migrate_locked_times_out_while_another_migration_holds_the_lock():
    holder = _other_connection()
    try:
        with holder.cursor() as cur:
            cur.execute("SELECT pg_advisory_lock(%s)", [MIGRATION_LOCK_KEY])
        start = time.monotonic()
        with pytest.raises(CommandError, match="kilidi"):
            call_command("migrate_locked", "--wait-timeout", "1", "--poll-interval", "0.1", verbosity=0)
        assert time.monotonic() - start >= 1
    finally:
        holder.close()  # oturum kapanınca PostgreSQL kilidi bırakır
    assert _lock_free()


@pytest.mark.django_db(transaction=True)
def test_migrate_locked_waits_for_the_other_migration_then_runs(capsys):
    locked, errors = threading.Event(), []

    def other_migration():  # bağlantı kendi iş parçacığında açılıp kapanır (Django iş parçacığı kuralı)
        holder = _other_connection()
        try:
            with holder.cursor() as cur:
                cur.execute("SELECT pg_advisory_lock(%s)", [MIGRATION_LOCK_KEY])
            locked.set()
            time.sleep(0.6)
            with holder.cursor() as cur:
                cur.execute("SELECT pg_advisory_unlock(%s)", [MIGRATION_LOCK_KEY])
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)
            locked.set()
        finally:
            holder.close()

    t = threading.Thread(target=other_migration)
    t.start()
    try:
        assert locked.wait(10) and not errors
        call_command("migrate_locked", "--wait-timeout", "10", "--poll-interval", "0.1")
    finally:
        t.join()
    out = capsys.readouterr().out
    assert "kilit bekleniyor" in out and "Migration kilidi alındı." in out
    assert _lock_free()


# ------------------------------------------------------------------ sandbox daemon adresi (socket proxy)

@pytest.mark.parametrize("value", ["", "tcp://socket-proxy:2375", "tcp://127.0.0.1:2375",
                                   "unix:///var/run/docker.sock"])
def test_docker_host_accepts_safe_addresses(value):
    assert config.validate_docker_host(value) == value


@pytest.mark.parametrize("value", ["ssh://user@host", "tcp://user:pw@proxy:2375", "tcp://proxy:99999",
                                   "tcp://proxy:2375/?x=1", "tcp://proxy", "http://proxy:2375",
                                   "unix:///../etc/passwd", "tcp://-proxy:2375", "tcp://proxy:2375\n"])
def test_docker_host_rejects_unsafe_addresses(value):
    with pytest.raises(ValueError) as exc:
        config.validate_docker_host(value)
    assert "pw" not in str(exc.value)


def test_sandbox_settings_read_docker_host(settings):
    settings.SANDBOX = {**settings.SANDBOX, "DOCKER_HOST": "tcp://socket-proxy:2375"}
    s = config.SandboxSettings.from_settings()
    assert s.docker_host == "tcp://socket-proxy:2375"
    runner = SandboxRunner(s)
    assert runner.executor._env == {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": "/tmp",
                                    "DOCKER_HOST": "tcp://socket-proxy:2375"}


def test_sandbox_settings_reject_invalid_docker_host(settings):
    settings.SANDBOX = {**settings.SANDBOX, "DOCKER_HOST": "ssh://root@host"}
    with pytest.raises(ValueError):
        config.SandboxSettings.from_settings()


def test_executor_passes_only_docker_host_never_backend_secrets(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk_canary")
    monkeypatch.setenv("POSTGRES_PASSWORD", "canary-db")
    monkeypatch.setenv("DOCKER_HOST", "tcp://evil:2375")  # süreç ortamındaki değer CLI'ya sızmaz
    assert DockerExecutor()._env == {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": "/tmp"}
    env = DockerExecutor("docker", "tcp://socket-proxy:2375")._env
    assert env["DOCKER_HOST"] == "tcp://socket-proxy:2375" and "canary" not in " ".join(env.values())
    with pytest.raises(ValueError):
        DockerExecutor("docker", "tcp://u:p@h:1")


# ------------------------------------------------------------------ statik dosyalar (WhiteNoise)

def test_static_serving_is_opt_in(monkeypatch):
    import config.settings as s
    assert "whitenoise.middleware.WhiteNoiseMiddleware" not in s.MIDDLEWARE  # geliştirme/test varsayılanı
    monkeypatch.setenv("DJANGO_SERVE_STATIC", "true")
    reloaded = importlib.reload(s)
    try:
        mw = reloaded.MIDDLEWARE
        assert mw[mw.index("django.middleware.security.SecurityMiddleware") + 1] == \
            "whitenoise.middleware.WhiteNoiseMiddleware"
        assert reloaded.STORAGES["staticfiles"]["BACKEND"] == "whitenoise.storage.CompressedManifestStaticFilesStorage"
    finally:
        monkeypatch.delenv("DJANGO_SERVE_STATIC")
        importlib.reload(s)
