"""Nihai (bağımsız) küme: uygulamaları bulma, mühür (SHA-256) doğrulama ve etiket okuma.

Küme biçimi: docs/evaluation/h10-02/kume-hazirlama-kilavuzu.md §4–§7. Her uygulama klasöründe ``proje/`` (yüklenen
Django projesi), ``reference.json`` (ürünün girdisi) ve ``ground_truth.json`` (ürüne hiçbir zaman verilmez) bulunur.

Mühür dosyasının (``nihai-kume-hash.json``) alan adları kılavuzda sabitlenmediği için doğrulayıcı biçime toleranslı,
içeriğe katıdır: dosya yolu → SHA-256 çiftleri JSON'un neresinde olursa olsun toplanır; ardından çözülen her dosyanın
mühürde bulunması, mühürdeki her dosyanın çözülmüş olması ve özetlerin birebir aynı olması istenir. Tek bir uyuşmazlık
koşuyu durdurur.

Arşivin kendi kimliği (``arsiv`` / ``archive`` nesnesi ya da ``archive_sha256`` alanı) dosya kaydı sayılmaz: arşiv
kendi içinden çıkmaz. Şifreli arşiv yolu verilirse SHA-256'sı bu kimlikle karşılaştırılır; uyuşmazlık koşuyu durdurur.

Kullanım:
  python experiments/final_eval/kume.py dogrula <küme_kökü> <nihai-kume-hash.json> <rapor.json> [<arşiv.7z>]
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")
PATH_KEYS = ("yol", "dosya", "path", "file", "dosya_yolu", "ad", "name")
HASH_KEYS = ("sha256", "sha_256", "hash", "ozet", "sha")
ARCHIVE_KEYS = ("arsiv", "archive")
IGNORED_PARTS = {"__pycache__", ".git"}
CANONICAL_ROLE = {"anonim": "ANONYMOUS", "kullanici": "USER", "sahip": "OWNER", "yonetici": "ADMIN"}
OWASP_TO_TYPE = {"API1:2023": "BOLA", "API2:2023": "AUTHN_MISSING", "API5:2023": "BFLA"}
DENY = (401, 403, 404)


def normalize(path: str) -> str:
    """Yol karşılaştırması: ters bölü, baştaki ``./`` ve kümenin kök klasör adı (``nihai-kume/``) yok sayılır."""
    p = path.replace("\\", "/")
    while p.startswith(("./", "/")):
        p = p[2:] if p.startswith("./") else p[1:]
    return p[len("nihai-kume/"):] if p.startswith("nihai-kume/") else p


def seal_entries(doc) -> dict[str, str]:
    """Mühür belgesindeki bütün (yol, sha256) çiftleri. Hem nesne listesi hem yol→özet sözlüğü desteklenir."""
    found: dict[str, str] = {}

    def add(path, digest):
        if isinstance(path, str) and isinstance(digest, str) and HEX64.match(digest):
            key = normalize(path)
            if key in found and found[key] != digest.lower():
                raise ValueError(f"mühürde aynı dosya için iki farklı özet: {key}")
            found[key] = digest.lower()

    def walk(node):
        if isinstance(node, dict):
            node = {k: v for k, v in node.items() if k not in ARCHIVE_KEYS and k != "archive_sha256"}
            path = next((node[k] for k in PATH_KEYS if isinstance(node.get(k), str)), None)
            digest = next((node[k] for k in HASH_KEYS if isinstance(node.get(k), str)), None)
            if path is not None and digest is not None:
                add(path, digest)
            for k, v in node.items():
                if isinstance(v, str) and HEX64.match(v) and ("/" in k or "." in k):
                    add(k, v)
                else:
                    walk(v)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(doc)
    return found


def archive_digest(doc) -> str | None:
    """Mühürdeki şifreli arşivin SHA-256'sı (``arsiv``/``archive`` nesnesi ya da ``archive_sha256``); yoksa None."""
    if not isinstance(doc, dict):
        return None
    for key in ARCHIVE_KEYS:
        node = doc.get(key)
        if isinstance(node, dict):
            digest = next((node[k] for k in HASH_KEYS if isinstance(node.get(k), str)), None)
            if digest and HEX64.match(digest):
                return digest.lower()
    digest = doc.get("archive_sha256")
    return digest.lower() if isinstance(digest, str) and HEX64.match(digest) else None


def set_root(extracted: Path) -> Path:
    """Uygulama klasörlerini (``reference.json`` içeren) taşıyan en üst klasör."""
    refs = sorted(extracted.rglob("reference.json"))
    if not refs:
        raise SystemExit("kümede reference.json bulunamadı")
    parents = {r.parent.parent for r in refs}
    if len(parents) != 1:
        raise SystemExit(f"uygulamalar tek bir kök altında değil: {sorted(map(str, parents))}")
    return parents.pop()


def files_of(root: Path) -> dict[str, str]:
    return {normalize(p.relative_to(root).as_posix()): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file() and not IGNORED_PARTS & set(p.parts)}


def verify(root: Path, seal_doc) -> dict:
    """Mühür doğrulaması. Dönen raporda yalnızca sayılar ve dosya adları vardır; içerik yoktur."""
    sealed = seal_entries(seal_doc)
    actual = files_of(root)
    # Mühürdeki yollar kümenin kök klasör adıyla (hangi ad olursa olsun) başlayabilir: tek bileşen kırpılmış hâli
    # daha çok dosyayla eşleşiyorsa o kullanılır. Özetler yine birebir karşılaştırılır.
    stripped = {k.split("/", 1)[1]: v for k, v in sealed.items() if "/" in k}
    if len(set(stripped) & set(actual)) > len(set(sealed) & set(actual)):
        sealed = stripped
    missing = sorted(set(sealed) - set(actual))
    unsealed = sorted(set(actual) - set(sealed))
    mismatched = sorted(k for k in set(sealed) & set(actual) if sealed[k] != actual[k])
    return {"ok": bool(sealed) and not (missing or unsealed or mismatched), "sealed_files": len(sealed),
            "extracted_files": len(actual), "missing": missing, "unsealed": unsealed, "mismatched": mismatched}


def apps(root: Path) -> dict[str, Path]:
    """Uygulama adı → klasör. Her uygulamada ``proje/manage.py``, ``reference.json`` ve ``ground_truth.json`` şart."""
    out = {}
    for ref in sorted(root.glob("*/reference.json")):
        d = ref.parent
        for need in ("proje/manage.py", "ground_truth.json"):
            if not (d / need).is_file():
                raise SystemExit(f"{d.name}: {need} yok")
        out[d.name] = d
    if not out:
        raise SystemExit("kümede uygulama yok")
    return out


def load_ground_truth(app_dir: Path) -> list[dict]:
    """``ground_truth.json`` senaryoları; kılavuz §5 alan kuralları denetlenir."""
    doc = json.loads((app_dir / "ground_truth.json").read_text(encoding="utf-8"))
    rows = doc["senaryolar"]
    seen = set()
    for s in rows:
        sid = s["scenario_id"]
        if sid in seen:
            raise SystemExit(f"{app_dir.name}: tekrar eden senaryo {sid}")
        seen.add(sid)
        if s["role"] not in CANONICAL_ROLE or not sid.endswith("-" + CANONICAL_ROLE[s["role"]]):
            raise SystemExit(f"{app_dir.name}: {sid} rol/kimlik uyumsuz")
        if s["kind"] not in ("erisim", "girdi_dogrulama") or not isinstance(s["expected_secure_status"], int):
            raise SystemExit(f"{app_dir.name}: {sid} kind/expected_secure_status geçersiz")
        if s["vulnerable"] and s["kind"] == "erisim" and s.get("vulnerability_type") not in OWASP_TO_TYPE:
            raise SystemExit(f"{app_dir.name}: {sid} açıklık türü geçersiz")
    return rows


def reference_pairs(app_dir: Path) -> dict[str, int]:
    """Referanstaki her (kural × rol) çifti → beklenen durum. Etiketlerle birebir eşleşmesi koşu öncesi denetlenir."""
    out = {}
    for r in json.loads((app_dir / "reference.json").read_text(encoding="utf-8")):
        if r.get("category") != "ACCESS_RULE":
            continue
        for role, status in r["specification"]["expected_status_by_role"].items():
            out[f"{r['requirement_code']}-{CANONICAL_ROLE.get(role, role.upper())}"] = status
    return out


def check_consistency(root: Path) -> dict:
    """Kılavuz §6.2: (kural × rol) çiftleri ile senaryolar birebir; beklenen durumlar aynı."""
    report = {}
    for name, d in apps(root).items():
        gt = {s["scenario_id"]: s for s in load_ground_truth(d)}
        ref = reference_pairs(d)
        if set(gt) != set(ref):
            raise SystemExit(f"{name}: referans çiftleri ile etiketler eşleşmiyor "
                             f"(yalnız referansta {len(set(ref) - set(gt))}, yalnız etikette {len(set(gt) - set(ref))})")
        bad = sorted(k for k in gt if gt[k]["expected_secure_status"] != ref[k])
        if bad:
            raise SystemExit(f"{name}: beklenen durum farklı: {len(bad)} senaryo")
        report[name] = {"scenarios": len(gt), "applicable": sum(bool(s["applicable"]) for s in gt.values())}
    return report


def main(argv: list[str]) -> int:
    if len(argv) not in (4, 5) or argv[0] != "dogrula":
        raise SystemExit(__doc__)
    root = set_root(Path(argv[1]))
    seal = json.loads(Path(argv[2]).read_text(encoding="utf-8"))
    report = verify(root, seal)
    expected = archive_digest(seal)
    if len(argv) == 5:
        actual = hashlib.sha256(Path(argv[4]).read_bytes()).hexdigest()
        report["archive_ok"] = expected is not None and actual == expected
        report["ok"] = report["ok"] and report["archive_ok"]
    if report["ok"]:
        report["apps"] = check_consistency(root)
    Path(argv[3]).write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: (v if not isinstance(v, list) else len(v)) for k, v in report.items()}, ensure_ascii=False))
    if not report["ok"]:
        raise SystemExit("mühür doğrulaması başarısız: koşu durduruldu")
    print(f"KUME_KOKU={root}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
