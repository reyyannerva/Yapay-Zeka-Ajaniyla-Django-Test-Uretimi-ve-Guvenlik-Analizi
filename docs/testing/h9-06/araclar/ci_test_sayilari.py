"""H9-06 / #69 — bir ``mvp-integration`` CI koşusunun günlüklerinden test sayılarını çıkarır.

Kullanım (repo kökünden, ``gh`` oturumu gerekir):
``python docs/testing/h9-06/araclar/ci_test_sayilari.py <run_id> > docs/testing/h9-06/ham/test-sayilari.json``

Her test yalnızca bir kategoride sayılır:

* backend pytest özeti (``N passed, M skipped …``; ``Backend`` işi),
* frontend Vitest özeti (``Tests  N passed``; ``Frontend`` işi),
* gerçek Docker pytest özeti (``Gerçek Docker`` işi),
* uçtan uca adımlar: betiklerin yazdığı ``[PASS] <KİMLİK>`` / ``PASS <KİMLİK>`` satırları (kimlik tire içerir, ör.
  ``R-UI-04``, ``H702D-03``), işe göre ayrı. Kimliksiz duman kontrolleri (ör. frontend ``[PASS] healthz``) sayılmaz.

Sayılar günlükte yazanın aynısıdır; hesaplanmış veya tahmini değer eklenmez. Bulunamayan özet ``null`` kalır.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import defaultdict

ANSI = re.compile(r"\x1b\[[0-9;]*m")
PYTEST = re.compile(r"(?:=+ )?(?P<body>(?:\d+ (?:passed|failed|skipped|errors?|xfailed|xpassed|deselected|warnings?)"
                    r"(?:, )?)+) in [\d.]+s")
VITEST = re.compile(r"Tests\s+(?:(?P<failed>\d+) failed \| )?(?P<passed>\d+) passed(?: \| (?P<skipped>\d+) skipped)?"
                    r"\s+\((?P<total>\d+)\)")
STEP = re.compile(r"(?:^|\s)\[?(PASS|FAIL)\]?\s+([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+)\b")


def parse_pytest(body: str) -> dict:
    out = {"passed": 0, "failed": 0, "skipped": 0, "errors": 0}
    for n, kind in re.findall(r"(\d+) (passed|failed|skipped|errors?)", body):
        out["errors" if kind.startswith("error") else kind] += int(n)
    out["toplam"] = out["passed"] + out["failed"] + out["skipped"] + out["errors"]
    return out


def main() -> int:
    run_id = sys.argv[1]
    meta = json.loads(subprocess.run(["gh", "run", "view", run_id, "--json", "headSha,headBranch,conclusion,jobs"],
                                     capture_output=True, text=True, check=True).stdout)
    log = subprocess.run(["gh", "run", "view", run_id, "--log"], capture_output=True, text=True, check=True,
                         encoding="utf-8", errors="replace").stdout
    jobs: dict[str, list[str]] = defaultdict(list)
    for line in log.splitlines():
        job, _, rest = line.partition("\t")
        jobs[job].append(ANSI.sub("", rest))

    cats = []
    for job, lines in jobs.items():
        text = "\n".join(lines)
        if job.startswith("Backend"):
            m = list(PYTEST.finditer(text))
            if m:
                cats.append({"kategori": "Backend birim/entegrasyon (pytest)", "kaynak": job, **parse_pytest(m[-1]["body"])})
        if job.startswith("Frontend"):
            m = list(VITEST.finditer(text))
            if m:
                g = m[-1]
                cats.append({"kategori": "Frontend birim/bileşen (Vitest)", "kaynak": job, "toplam": int(g["total"]),
                             "passed": int(g["passed"]), "failed": int(g["failed"] or 0), "skipped": int(g["skipped"] or 0),
                             "errors": 0})
        if job.startswith("Gerçek Docker"):
            m = list(PYTEST.finditer(text))
            if m:
                cats.append({"kategori": "Gerçek Docker sandbox (pytest)", "kaynak": job, **parse_pytest(m[-1]["body"])})
        steps = {}
        for res, sid in STEP.findall(text):
            steps[sid] = res  # aynı adım birden çok kez yazılırsa son sonuç
        if steps:
            name = "Uçtan uca adımlar: gerçek Docker + tarayıcı işi" if job.startswith("Gerçek Docker") else (
                "Uçtan uca adımlar: Docker Compose temiz kurulum işi" if job.startswith("Docker Compose") else
                f"Uçtan uca adımlar: {job}")
            p = sum(1 for v in steps.values() if v == "PASS")
            cats.append({"kategori": name, "kaynak": job, "toplam": len(steps), "passed": p, "failed": len(steps) - p,
                         "skipped": 0, "errors": 0, "adimlar_fail": sorted(k for k, v in steps.items() if v == "FAIL")})
    for c in cats:
        c["kosu"] = run_id
    out = {"kosu": run_id, "commit": meta["headSha"][:7], "dal": meta["headBranch"], "sonuc": meta["conclusion"],
           "isler": {j["name"]: j["conclusion"] for j in meta["jobs"]}, "kategoriler": cats}
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
