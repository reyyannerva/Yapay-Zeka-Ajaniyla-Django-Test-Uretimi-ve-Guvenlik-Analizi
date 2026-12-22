"""PyGoat planlama kuru koşusu: yalnızca AST (ast.parse) + referans→vaka planlaması. Hedef kod import EDİLMEZ/çalıştırılmaz.

Kullanım (depo kökünden, backend bağımlılıklarıyla): python experiments/pygoat_eval/plan_dryrun.py <pygoat_kökü>
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()

from agent.test_generation.rule_based import loaders as rb_loaders  # noqa: E402
from core.ast_analysis import analyze_files  # noqa: E402
from core.ast_analysis.summary import to_endpoint_summary  # noqa: E402
from core.generation.project_reference import build_cases  # noqa: E402

FIXTURE_AS = "introduction/fixtures/tk_kullanicilar.json"


def main(src: Path) -> dict:
    files = {p.relative_to(src).as_posix(): p.read_bytes() for p in src.rglob("*.py")
             if ".git" not in p.parts and "__pycache__" not in p.parts}
    fixtures = {FIXTURE_AS: (HERE / "fixtures/tk_kullanicilar.json").read_bytes()}
    report = analyze_files({**files, **fixtures})
    summary, excluded = to_endpoint_summary(report, fixtures, "pygoat")
    parsed = rb_loaders.parse_endpoint_summary(summary)
    users = json.loads(fixtures[FIXTURE_AS])
    refs = json.loads((HERE / "references/pygoat_dev.json").read_text(encoding="utf-8"))
    _, llm_cases, _, rep = build_cases(refs, summary, parsed, users, [])
    out = {"ast_status": report["status"], "endpoints": report["stats"], "planned": rep["cases"],
           "skipped": rep["skipped"], "skip_codes": dict(Counter(e.get("code") for e in rep["entries"]
                                                               if e["status"] == "SKIPPED")),
           "entries": rep["entries"]}
    return out


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1])), ensure_ascii=False, indent=1))
