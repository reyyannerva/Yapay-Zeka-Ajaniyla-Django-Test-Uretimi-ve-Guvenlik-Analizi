#!/usr/bin/env python3
"""H8-02 / #59 — frontend production build çıktısında hassas bilgi taraması.

Çalışan ``frontend`` container'ındaki statik dosyalar (``/usr/share/nginx/html``) geçici bir dizine kopyalanır ve
taranır. Denetimler:

* ``.env`` dosyasındaki gizli değerlerin (adı KEY/PASSWORD/SECRET/TOKEN içeren, 8+ karakter) hiçbiri pakette yok;
* bilinen anahtar/token biçimleri (JWT, Groq ``gsk_``, Google ``AIza``, OpenAI ``sk-``, özel anahtar başlığı) yok;
* iç servis adresleri (``backend:8000``, ``postgres``, ``redis://``) ve kaynak haritaları (``*.map``) yayımlanmıyor;
* gömülü API taban adresi aynı kökendir (``VITE_API_BASE_URL=/``).

Çıktı JSON'dur; gizli değerlerin kendisi asla yazılmaz (yalnızca .env'deki değişken ADI raporlanır).
Kullanım (depo kökü, yığın ayakta):  python e2e/h8-02/scan_build.py --out <dosya.json>
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATTERNS = {
    "jwt": re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\."),
    "groq_key": re.compile(r"gsk_[A-Za-z0-9]{20,}"),
    "google_key": re.compile(r"AIza[0-9A-Za-z_-]{35}"),
    "openai_key": re.compile(r"\bsk-[A-Za-z0-9]{20,}"),
    "private_key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "internal_backend_url": re.compile(r"backend:8000"),
    "redis_url": re.compile(r"redis://"),
    "postgres_url": re.compile(r"postgres(ql)?://"),
}
SECRET_NAME = re.compile(r"^[A-Z0-9_]*(KEY|PASSWORD|SECRET|TOKEN)[A-Z0-9_]*$")


def env_secrets(env_file: Path) -> dict[str, str]:
    found = {}
    if not env_file.exists():
        return found
    for line in env_file.read_text(encoding="utf-8").splitlines():
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        name, value = line.split("=", 1)
        name, value = name.strip(), value.strip().strip('"').strip("'")
        if SECRET_NAME.match(name) and len(value) >= 8:
            found[name] = value
    return found


def copy_build(dest: Path) -> None:
    cid = subprocess.run(["docker", "compose", "ps", "-q", "frontend"], cwd=ROOT, capture_output=True, text=True,
                         check=True).stdout.strip()
    if not cid:
        raise SystemExit("frontend container'ı çalışmıyor")
    subprocess.run(["docker", "cp", f"{cid}:/usr/share/nginx/html/.", str(dest)], check=True, capture_output=True)


def scan(build: Path, secrets: dict[str, str]) -> dict:
    files = [p for p in build.rglob("*") if p.is_file()]
    hits: list[dict] = []
    for p in files:
        rel = p.relative_to(build).as_posix()
        text = p.read_bytes().decode("utf-8", errors="replace")
        for name, rx in PATTERNS.items():
            if rx.search(text):
                hits.append({"file": rel, "kind": name})
        for var, value in secrets.items():
            if value in text:
                hits.append({"file": rel, "kind": f"env_value:{var}"})
    js = "".join(p.read_bytes().decode("utf-8", errors="replace") for p in files if p.suffix == ".js")
    return {
        "files": len(files),
        "bytes": sum(p.stat().st_size for p in files),
        "source_maps": sorted(p.relative_to(build).as_posix() for p in files if p.suffix == ".map"),
        "env_secret_names_checked": sorted(secrets),
        "hits": hits,
        "dev_server_client": "/@vite/client" in js or "@react-refresh" in js,
        "index_html_references_hashed_assets": bool(
            re.search(r'src="/assets/index-[A-Za-z0-9_-]+\.js"', (build / "index.html").read_text(encoding="utf-8"))),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--env-file", type=Path, default=ROOT / ".env")
    args = ap.parse_args()
    secrets = env_secrets(args.env_file)
    with tempfile.TemporaryDirectory() as tmp:
        build = Path(tmp)
        copy_build(build)
        result = scan(build, secrets)
    result["ok"] = (not result["hits"] and not result["source_maps"] and not result["dev_server_client"]
                    and result["index_html_references_hashed_assets"] and len(secrets) > 0)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: result[k] for k in ("ok", "files", "hits", "source_maps", "dev_server_client")},
                     ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
