"""H8-05 / #62: dağıtım yapılandırması — gizli değer hijyeni (.gitignore, derleme bağlamı filtreleri, örnek ortam
dosyaları) ve frontend nginx güvenlik ayarları.

Gerçek ``.env`` dosyaları depoya, Docker derleme bağlamına (dolayısıyla imaj katmanlarına ve derleme önbelleğine)
girmemeli; depodaki örnek dosyalarda yalnızca boş/yer tutucu değerler bulunmalıdır. Canlı imaj ve Git geçmişi
taraması ``e2e/h8-05`` betikleriyle yapılır; bu testler aynı güvenceyi her CI koşusunda yapılandırma düzeyinde korur.
"""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
EXAMPLES = (".env.docker.example", "backend/.env.example", "frontend/.env.example",
            "experiments/h3_05_llm_baseline/.env.example")
SECRET_NAME = re.compile(r"(KEY|SECRET|PASSWORD|TOKEN)$")
# Gerçek değer biçimleri: Groq, Google (Gemini), OpenAI/Anthropic benzeri anahtarlar, JWT, PEM.
SECRET_VALUE = re.compile(r"gsk_[A-Za-z0-9]{20}|AIza[0-9A-Za-z_-]{30}|sk-[A-Za-z0-9_-]{20}|eyJ[A-Za-z0-9_-]{10,}\."
                          r"|-----BEGIN [A-Z ]*PRIVATE KEY-----")
PLACEHOLDER = re.compile(r"(degistirin|change-me|replace-me|<[^>]*>|x+|\.\.\.)[-\w]*", re.I)


def _lines(rel: str) -> list[str]:
    return [ln.strip() for ln in (ROOT / rel).read_text("utf-8").splitlines()
            if ln.strip() and not ln.lstrip().startswith("#")]


def test_gitignore_ignores_every_real_env_file_but_keeps_examples():
    lines = _lines(".gitignore")
    assert ".env" in lines and ".env.*" in lines
    for keep in ("!.env.example", "!.env.docker.example", "!**/.env.example"):
        assert keep in lines


def test_backend_build_context_is_an_allowlist_that_excludes_env_files():
    lines = _lines("backend/Dockerfile.dockerignore")
    assert lines[0] == "*", "derleme bağlamı izin listesi olmalı (önce her şey dışlanır)"
    assert "**/.env" in lines and "**/.env.*" in lines
    allowed = [ln for ln in lines if ln.startswith("!")]
    assert not any(a.rstrip("/") in ("!.", "!**", "!*") for a in allowed)


def test_frontend_build_context_excludes_env_files_and_local_artifacts():
    lines = _lines("frontend/.dockerignore")
    for entry in (".env", ".env.*", "node_modules", "dist"):
        assert entry in lines


@pytest.mark.parametrize("rel", EXAMPLES)
def test_example_env_files_hold_no_real_secret(rel):
    text = (ROOT / rel).read_text("utf-8")
    assert not SECRET_VALUE.search(text)
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = (part.strip() for part in line.split("=", 1))
        if SECRET_NAME.search(name):
            assert value == "" or PLACEHOLDER.fullmatch(value), f"{rel}: {name} boş veya yer tutucu olmalı"


def test_repository_tracks_no_real_env_file():
    git = shutil.which("git")
    if not git:
        pytest.skip("git yok")
    proc = subprocess.run([git, "ls-files", "-z"], cwd=ROOT, capture_output=True)
    if proc.returncode != 0:
        pytest.skip("depo git çalışma ağacı olarak okunamıyor (ör. bağlanmış worktree)")
    tracked = [p for p in proc.stdout.decode("utf-8").split("\0") if p]
    env_files = sorted(p for p in tracked if re.search(r"(^|/)\.env(\.|$)", p))
    assert env_files == sorted(EXAMPLES)


def test_frontend_nginx_does_not_enable_features_with_open_cves():
    """H8-05 tarama değerlendirmesi: nginx 1.30.6'daki açık CVE'ler (mail proxy, HTTP/2, HTTP/3, TLS, SSI/mirror ile
    resolver) bu yapılandırmada koşulsuz kalır. Bu özelliklerden biri açılırsa nginx 1.30.7+ zorunludur."""
    nginx = Path(__file__).resolve().parents[3] / "frontend" / "nginx"
    conf = "\n".join(p.read_text("utf-8") for p in sorted(nginx.glob("*.conf")))
    code = "\n".join(line.split("#", 1)[0] for line in conf.splitlines())
    for pattern in (r"\bmail\s*\{", r"\bhttp2\b", r"\bhttp3\b", r"\bquic\b", r"\blisten\s+[^;]*\bssl\b",
                    r"\bssi\s+on\b", r"\bmirror\s"):
        assert not re.search(pattern, code), pattern
    assert re.search(r"\blisten\s+8080\s*;", code)


def test_frontend_nginx_keeps_only_https_from_outer_proxy_and_trusts_no_proxy_by_default():
    """H8-05: dış vekilin "X-Forwarded-Proto: https" değeri korunur (üretimde yönlendirme döngüsü olmaz); başka değer
    $scheme'e düşer. Güvenilen vekil (realip) varsayılan imajda yoktur: yalnızca bağlanan dosya ile etkinleşir."""
    root = Path(__file__).resolve().parents[3] / "frontend"
    conf = (root / "nginx" / "testkalkan.conf").read_text("utf-8")
    code = "\n".join(line.split("#", 1)[0] for line in conf.splitlines())
    block = re.search(r"map \$http_x_forwarded_proto \$testkalkan_forwarded_proto \{([^}]*)\}", code)
    assert block, "X-Forwarded-Proto map'i yok"
    entries = {tuple(e.split()) for e in block.group(1).split(";") if e.strip()}
    assert entries == {("default", "$scheme"), ("https", "https")}
    assert re.findall(r"proxy_set_header\s+X-Forwarded-Proto\s+(\S+);", code) == ["$testkalkan_forwarded_proto"]
    assert re.findall(r"proxy_set_header\s+X-Forwarded-For\s+(\S+);", code) == ["$remote_addr"]
    assert "set_real_ip_from" not in code and "include /etc/nginx/testkalkan.d/*.conf;" in code
    dockerfile = (root / "Dockerfile").read_text("utf-8")
    assert "install -d -o root -g root -m 0755 /etc/nginx/testkalkan.d" in dockerfile
    assert "examples" not in dockerfile, "örnek vekil dosyası imaja kopyalanmamalı"
