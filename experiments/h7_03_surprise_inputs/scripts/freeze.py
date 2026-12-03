"""H7-03 / Issue #54 — dondurma ve bütünlük doğrulaması.

``freeze``: fixture'ların, bağımsız referansların, gizli etiketlerin, kehanet çıktısının ve senaryo manifestinin
SHA-256 özetlerini ``integrity_manifest.sha256``'ya yazar (CRLF → LF normalize; INTEGRITY.txt ile aynı kural).
``verify``: dosyaların dondurulmuş hâlinden değişmediğini doğrular. ``sealed``: mühürlü H3-03 test kümesinin
özetini İÇERİĞİ AÇMADAN (opak bayt özeti) ``benchmarks/reference_cases/INTEGRITY.txt`` ile karşılaştırır.

    python experiments/h7_03_surprise_inputs/scripts/freeze.py {freeze|verify|sealed}
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
MANIFEST = ROOT / "integrity_manifest.sha256"
FROZEN = ["fixtures", "references", "evaluation/hidden_labels.json", "evaluation/oracle_verification.json",
          "scenario_manifest.json", "scripts/build_dataset.py", "scripts/oracle_check.py"]
SEALED = REPO / "benchmarks" / "reference_cases"


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _files() -> list[Path]:
    out: list[Path] = []
    for rel in FROZEN:
        p = ROOT / rel
        out += sorted(f for f in p.rglob("*") if f.is_file() and "__pycache__" not in f.parts) if p.is_dir() else [p]
    return out


def freeze() -> int:
    lines = [f"{_digest(f)}  {f.relative_to(ROOT).as_posix()}" for f in _files()]
    MANIFEST.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(lines)} dosya donduruldu → {MANIFEST.name}")
    return 0


def verify() -> int:
    expected = dict(reversed(ln.split("  ", 1)) for ln in MANIFEST.read_text(encoding="utf-8").splitlines() if ln)
    current = {f.relative_to(ROOT).as_posix(): _digest(f) for f in _files()}
    changed = sorted(k for k in expected if current.get(k) != expected[k])
    added = sorted(set(current) - set(expected))
    print(json.dumps({"frozen_files": len(expected), "changed": changed, "added": added}, ensure_ascii=False))
    return 1 if changed or added else 0


def sealed() -> dict:
    """Mühürlü küme: yalnızca bayt özeti (içerik okunmaz/ayrıştırılmaz)."""
    recorded = {}
    for ln in (SEALED / "INTEGRITY.txt").read_text(encoding="utf-8").splitlines():
        parts = ln.split()
        if len(parts) == 2 and not ln.startswith("#"):
            recorded[parts[0]] = parts[1]
    result = {name: {"recorded": h, "current": _digest(SEALED / name), "ok": _digest(SEALED / name) == h}
              for name, h in recorded.items()}
    return {"files": result, "ok": all(v["ok"] for v in result.values()),
            "method": "LF-normalize SHA-256 of raw bytes; contents not opened or parsed"}


V11 = ROOT / "v1_1"
V11_MANIFEST = V11 / "integrity_manifest_v1_1.sha256"


def _v11_files() -> list[Path]:
    return sorted(f for f in V11.rglob("*") if f.is_file() and "__pycache__" not in f.parts and f != V11_MANIFEST)


def freeze_v11() -> int:
    lines = [f"{_digest(f)}  {f.relative_to(ROOT).as_posix()}" for f in _v11_files()]
    V11_MANIFEST.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"v1.1: {len(lines)} dosya donduruldu")
    return 0


def verify_v11() -> int:
    expected = dict(reversed(ln.split("  ", 1)) for ln in V11_MANIFEST.read_text(encoding="utf-8").splitlines() if ln)
    current = {f.relative_to(ROOT).as_posix(): _digest(f) for f in _v11_files()}
    changed = sorted(k for k in expected if current.get(k) != expected[k])
    added = sorted(set(current) - set(expected))
    print(json.dumps({"v1_1_frozen_files": len(expected), "changed": changed, "added": added}, ensure_ascii=False))
    return 1 if changed or added else 0


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "verify"
    if cmd == "freeze-v11":
        return freeze_v11()
    if cmd == "verify-v11":
        return verify_v11()
    if cmd == "freeze":
        return freeze()
    if cmd == "sealed":
        out = sealed()
        print(json.dumps(out, ensure_ascii=False))
        return 0 if out["ok"] else 1
    return verify()


if __name__ == "__main__":
    raise SystemExit(main())
