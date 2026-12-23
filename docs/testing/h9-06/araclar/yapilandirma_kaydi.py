"""H9-06 / #69 — değerlendirme öncesi yapılandırma kaydı (sabitleme).

Kullanım (repo kökünden): ``python docs/testing/h9-06/araclar/yapilandirma_kaydi.py``
Çıktı: ``docs/testing/h9-06/ham/yapilandirma-kaydi.json``

Kaydedilenler:

* değerlendirilen commit (``git rev-parse HEAD``) ve çalışma ağacının temiz olup olmadığı,
* üretim yöntemlerini, istemleri, doğrulayıcıyı, kuralları, güvenlik analizini ve sistem yapılandırmasını belirleyen
  dosyaların SHA-256 özeti (satır sonu LF'ye normalize edilir; Windows/Linux aynı sonucu verir),
* ``settings.py`` ve ``docker-compose.yml`` içindeki model/sağlayıcı varsayılanları (metinden okunur; değer değiştirilmez),
* mühürlü H3-03 kümesinin bütünlüğü: dosyalar AÇILMADAN ve AYRIŞTIRILMADAN yalnızca ham baytların özeti alınır ve
  H7-04'te kaydedilen özetle karşılaştırılır.

Gizli değer okunmaz; ``.env`` dosyaları kapsam dışıdır.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
OUT = REPO / "docs/testing/h9-06/ham/yapilandirma-kaydi.json"

GRUPLAR = {
    "istem_ve_llm_uretimi": ["agent/test_generation/llm/*.py"],
    "kural_tabanli_uretim": ["agent/test_generation/rule_based/*.py"],
    "urun_uretim_hatti": ["backend/core/generation/*.py", "backend/core/tasks.py"],
    "dogrulama_ve_yurutme": ["backend/core/test_execution.py"],
    "guvenlik_analizi": ["backend/core/security_analysis.py"],
    "sistem_yapilandirmasi": ["backend/config/settings.py", "docker-compose.yml", "backend/requirements.txt"],
}
SEALED = {
    "benchmarks/reference_cases/test_set.json": "6e69549e388ed26762e09851d4e61c3c6b8db15a910966ef223ab103eed151b1",
    "benchmarks/reference_cases/ground_truth.json": "b5114e74c63d9a60f335bd4984d9896da98d423c41ea87d618f2cca268fd737c",
}
VARSAYILANLAR = {
    "LLM_DEFAULT_PROVIDER": ("backend/config/settings.py", r'"LLM_DEFAULT_PROVIDER",\s*"([^"]*)"'),
    "LLM_PROMPT_VERSION": ("backend/config/settings.py", r'"LLM_PROMPT_VERSION",\s*"([^"]*)"'),
    "LLM_REQUEST_TIMEOUT": ("backend/config/settings.py", r'"LLM_REQUEST_TIMEOUT",\s*(\d+)'),
    "GROQ_MODEL": ("backend/config/settings.py", r'"GROQ_MODEL",\s*"([^"]*)"'),
    "GEMINI_MODEL": ("backend/config/settings.py", r'"GEMINI_MODEL",\s*"([^"]*)"'),
    "OLLAMA_MODEL (compose)": ("docker-compose.yml", r"OLLAMA_MODEL:\s*\$\{OLLAMA_MODEL:-([^}]*)\}"),
}


def sha_lf(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()


def main() -> int:
    dosyalar: dict[str, dict[str, str]] = {}
    for grup, desenler in GRUPLAR.items():
        dosyalar[grup] = {}
        for desen in desenler:
            for p in sorted(REPO.glob(desen)):
                dosyalar[grup][p.relative_to(REPO).as_posix()] = sha_lf(p)
    varsayilan = {}
    for ad, (yol, rx) in VARSAYILANLAR.items():
        m = re.search(rx, (REPO / yol).read_text(encoding="utf-8"))
        varsayilan[ad] = m.group(1) if m else None
    muhur = {yol: {"kayitli": beklenen, "guncel": sha_lf(REPO / yol), "ok": sha_lf(REPO / yol) == beklenen}
             for yol, beklenen in SEALED.items()}
    kayit = {
        "commit": git("rev-parse", "HEAD"),
        "izlenen_dosyalarda_degisiklik_yok": git("status", "--porcelain", "--untracked-files=no") == "",
        "yontem": "SHA-256, satır sonu LF'ye normalize; mühürlü dosyalar açılmadan/ayrıştırılmadan",
        "varsayilanlar": varsayilan,
        "dosya_ozetleri": dosyalar,
        "muhurlu_h3_03_butunlugu": {"dosyalar": muhur, "ok": all(v["ok"] for v in muhur.values())},
    }
    OUT.write_text(json.dumps(kayit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("muhur ok" if kayit["muhurlu_h3_03_butunlugu"]["ok"] else "MUHUR UYUSMAZLIGI")
    return 0 if kayit["muhurlu_h3_03_butunlugu"]["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
