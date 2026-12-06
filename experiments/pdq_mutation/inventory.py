"""PDQ-MUTATION — mutant envanterini üretir ve dondurur (koşudan ÖNCE).

Kullanım (depo kökünden): python experiments/pdq_mutation/inventory.py [--out experiments/pdq_mutation/mutants.json]

Her mutant için mutasyonlu dosyanın SHA-256'sı ve envanterin tamamının SHA-256'sı yazılır; ``run.py`` mutantı yeniden
üretip özetin aynı olduğunu doğrulamadan koşmaz. Aynı mutasyonlu kaynağı üreten adaylar tekilleştirilir (ilk kalır).
Yalnızca davranış dosyaları mutasyona uğrar (views, permissions, serializers, settings); test, migration ve
fixture verisi değişmez.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

try:
    from .operators import mutants_for_source
except ImportError:  # betik olarak çalıştırıldığında
    from operators import mutants_for_source

ROOT = Path(__file__).resolve().parents[2]
PROJECTS = {
    "destek_api": ROOT / "experiments/h7_03_surprise_inputs/fixtures/destek_api",
    "ekipman_api": ROOT / "experiments/h7_03_surprise_inputs/fixtures/ekipman_api",
    "rota_api": ROOT / "experiments/audit_llm_diag/fixtures/rota_api",
    "kurs_api": ROOT / "experiments/phase2_dev_corpus/fixtures/kurs_api",
    "siparis_api": ROOT / "experiments/phase2_dev_corpus/fixtures/siparis_api",
}
TARGET_FILES = {"views.py", "permissions.py", "serializers.py", "settings.py"}
INVENTORY_VERSION = "pdq_mutation_inventory_v1"


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def target_files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.py")
                  if p.name in TARGET_FILES and "migrations" not in p.parts and "__pycache__" not in p.parts)


def build() -> dict:
    mutants, seen = [], set()
    for project, root in PROJECTS.items():
        for path in target_files(root):
            rel = path.relative_to(root).as_posix()
            text = path.read_text(encoding="utf-8")
            for m, mutated in mutants_for_source(project, rel, text):
                key = (project, rel, sha(mutated))
                if key in seen:
                    continue
                seen.add(key)
                mutants.append({**m.as_dict(), "original_file_sha256": sha(text), "mutated_file_sha256": sha(mutated)})
    body = {"version": INVENTORY_VERSION, "projects": sorted(PROJECTS), "count": len(mutants),
            "by_operator": dict(sorted(Counter(m["operator"] for m in mutants).items())),
            "by_project": dict(sorted(Counter(m["project"] for m in mutants).items())), "mutants": mutants}
    body["inventory_sha256"] = sha(json.dumps(body["mutants"], ensure_ascii=False, sort_keys=True))
    return body


def regenerate(entry: dict) -> str:
    """Envanter kaydından mutasyonlu kaynağı yeniden üretir; özet tutmazsa hata verir (envanter dondurulmuş)."""
    root = PROJECTS[entry["project"]]
    text = (root / entry["file"]).read_text(encoding="utf-8")
    if sha(text) != entry["original_file_sha256"]:
        raise RuntimeError(f"{entry['id']}: özgün dosya envanterden sonra değişmiş")
    for m, mutated in mutants_for_source(entry["project"], entry["file"], text):
        if m.mutant_id == entry["id"] and sha(mutated) == entry["mutated_file_sha256"]:
            return mutated
    raise RuntimeError(f"{entry['id']}: mutant yeniden üretilemedi")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path(__file__).with_name("mutants.json")))
    args = ap.parse_args()
    body = build()
    Path(args.out).write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: body[k] for k in ("count", "by_operator", "by_project", "inventory_sha256")},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
