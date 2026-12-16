"""Üretilen testlerden bağımsız HTTP yoklaması (mutant eşdeğerlik taraması).

Kullanım (ayrı süreçte; proje kodu bu süreçte içe aktarılır):
    python probe.py <istek.json> <çıktı.json>

``istek.json``: ``{"project_dir", "settings_module", "requests": [{"method", "path", "body"}]}``.
Her istek fixture'daki **her kullanıcıyla** ve anonim olarak gönderilir; her istek kendi veritabanı işleminde
çalışır ve geri alınır (sıra bağımsız). Ayar katmanı ürün sandbox'ıyla aynıdır: izole SQLite, yerel önbellek,
``SECURE_SSL_REDIRECT`` açıksa HTTPS istemcisi. Proje içe aktarılamaz veya veri yüklenemezse sonuç
``STILLBORN`` olur (mutant değerlendirme dışı).
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path


def _settings_shim(settings_module: str, root: Path) -> str:
    shim = root / "tk_probe_settings.py"
    shim.write_text(
        f"from {settings_module} import *  # noqa: F401,F403\n"
        "DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}\n"
        "CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}\n"
        "PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']\n"
        "ALLOWED_HOSTS = ['testserver', 'localhost']\n", encoding="utf-8")
    return "tk_probe_settings"


def fixture_files(project_dir: Path) -> list[Path]:
    return sorted(p for p in project_dir.rglob("fixtures/*.json") if "__pycache__" not in p.parts)


def fixture_users(project_dir: Path) -> list[str]:
    users = []
    for f in fixture_files(project_dir):
        for rec in json.loads(f.read_text(encoding="utf-8")):
            if rec.get("model") == "auth.user":
                users.append((rec.get("pk"), rec["fields"]["username"]))
    return [u for _pk, u in sorted(users, key=lambda x: (x[0] is None, x[0]))]


def request_key(method: str, path: str, body, actor: str | None) -> str:
    b = json.dumps(body, sort_keys=True, ensure_ascii=False) if body else ""
    return f"{method} {path} {b} @{actor or 'anonim'}"


def run(spec: dict) -> dict:
    project_dir = Path(spec["project_dir"]).resolve()
    tmp = Path(tempfile.mkdtemp(prefix="tk-probe-"))
    sys.path[:0] = [str(tmp), str(project_dir)]
    os.environ["DJANGO_SETTINGS_MODULE"] = _settings_shim(spec["settings_module"], tmp)
    try:
        import django
        django.setup()
        from django.conf import settings
        from django.contrib.auth import get_user_model
        from django.core.management import call_command
        from django.db import transaction
        from rest_framework.test import APIClient

        call_command("migrate", run_syncdb=True, verbosity=0)
        call_command("loaddata", *[str(f) for f in fixture_files(project_dir)], verbosity=0)
        users = fixture_users(project_dir)
    except Exception as exc:  # noqa: BLE001 — mutant projeyi yüklenemez kıldıysa
        return {"status": "STILLBORN", "error": f"{type(exc).__name__}: {str(exc)[:300]}"}

    secure = bool(getattr(settings, "SECURE_SSL_REDIRECT", False))
    User = get_user_model()
    results: dict[str, int | str] = {}
    for req in spec["requests"]:
        method, path, body = req["method"].upper(), req["path"], req.get("body")
        for actor in [None, *users]:
            client = APIClient()
            client.raise_request_exception = False
            try:
                with transaction.atomic():
                    if actor:
                        client.force_authenticate(user=User.objects.get(username=actor))
                    call = getattr(client, method.lower())
                    kwargs = {"format": "json", "secure": secure}
                    resp = call(path, body, **kwargs) if body and method not in ("GET", "DELETE") else call(path, **kwargs)
                    code: int | str = resp.status_code
                    transaction.set_rollback(True)
            except Exception as exc:  # noqa: BLE001
                code = f"EXC:{type(exc).__name__}"
            results[request_key(method, path, body, actor)] = code
    # Çalışma zamanı URL çözücüsü (ürün AST'sinden bağımsız): yol hangi rota argümanlarını taşıyor? Nesne rotası
    # (ör. <pk>/<slug>) ile koleksiyon/işlev rotasını ayırmak için güvenlik etiketlemesinde kullanılır.
    from django.urls import Resolver404, resolve
    routes: dict[str, list[str] | None] = {}
    for req in spec["requests"]:
        try:
            routes[req["path"]] = sorted(resolve(req["path"]).kwargs)
        except Resolver404:
            routes[req["path"]] = None
    return {"status": "OK", "users": users, "results": results, "routes": routes}


def main(argv: list[str]) -> int:
    spec = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    out = run(spec)
    Path(argv[2]).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
