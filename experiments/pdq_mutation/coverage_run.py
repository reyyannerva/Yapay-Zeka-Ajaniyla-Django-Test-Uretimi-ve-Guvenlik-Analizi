"""PDQ-COVERAGE — üretilmiş testlerin hedef fixture'da sağladığı kod ve endpoint kapsamı (yöntem başına).

Kullanım (backend/ içinden; ``coverage.sh`` sarar, SANDBOX_IMAGE=testkalkan-sandbox:pdq-cov):
  python ../experiments/pdq_mutation/coverage_run.py --tests ../experiments/pdq_mutation/frozen_tests.json \
      --out /out/coverage/<ad> [--projects destek_api,...]

* **Kod kapsamı:** her yöntemin testleri, mutasyon koşusuyla aynı çalışma alanında (ürünün ``build_workspace``) ve
  ağsız sandbox'ta ``coverage.py`` altında koşulur; hedef projenin davranış dosyalarında (views, permissions,
  serializers, models) satır kapsamı ölçülür. Ayar, URL, migration ve manage.py ölçüme girmez.
* **Endpoint kapsamı:** ürünün AST analizinin keşfettiği (metot, yol) uçlarından, yöntemin en az bir testinin temel
  koşuda PASS/FAIL ile yürüttüğü uçların oranı. Testin hangi uca gittiği referans gereksinimindeki senaryo
  tanımından (metot + endpoint) okunur.
TestKalkan'ın kendi birim test kapsamından ayrıdır; ölçülemeyen değer ``None`` bırakılır.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import run as R  # noqa: E402  (django.setup ve ortak yardımcılar)
from core.sandbox.config import SandboxSettings  # noqa: E402
from core.sandbox.runner import SandboxRunner  # noqa: E402
from core.sandbox.workspace import build_workspace  # noqa: E402

MEASURED = ("views.py", "permissions.py", "serializers.py", "models.py")
_CODE = r'''
import os, sys, coverage, pytest
root = "/sandbox/work/project"
targets = sorted(os.path.join(d, f) for d, _s, fs in os.walk(root) for f in fs
                 if f in %r and "migrations" not in d)
cov = coverage.Coverage(data_file=None, include=[root + "/*"])
cov.start()
rc = pytest.main(["-q", "-p", "no:cacheprovider", *sys.argv[1:]])
cov.stop()
print("TKCOV_VERSION", coverage.__version__, int(rc), flush=True)
for path in targets:
    _f, stmts, _x, missing, _m = cov.analysis2(path)
    print("TKCOV", path[len(root) + 1:], len(stmts), len(missing), flush=True)
''' % (MEASURED,)
_LINE = re.compile(r"^TKCOV (\S+) (\d+) (\d+)$")


def endpoint_key(spec: dict) -> tuple[str, str] | None:
    method, path = (spec.get("method") or "").upper(), spec.get("endpoint") or ""
    return (method, path) if method and path else None


def _pattern(path: str) -> re.Pattern:
    """AST yol kalıbı (``/api/x/<int:pk>/`` ya da ``{pk}``) → somut yolu eşleyen düzenli ifade."""
    rx = re.sub(r"<[^>]+>|\{[^}]+\}", "\x00", path if path.startswith("/") else "/" + path)
    return re.compile("^" + re.escape(rx).replace("\x00", "[^/]+") + "$")


def discovered_operations(ast_results: dict) -> list[tuple[str, str]]:
    ops = []
    for ep in (ast_results or {}).get("endpoints", []):
        for method in ep.get("operations") or []:
            ops.append((str(method).upper(), ep["path"] if ep["path"].startswith("/") else "/" + ep["path"]))
    return sorted(set(ops))


def covered_operations(ops: list[tuple[str, str]], calls: set[tuple[str, str]]) -> list[str]:
    return sorted(f"{m} {p}" for m, p in ops
                  if any(cm == m and _pattern(p).match(cp) for cm, cp in calls))


def main() -> int:
    from agent.test_generation.rule_based import codegen
    from agent.test_generation.rule_based.runtime_support import __file__ as support_path
    from core.test_execution import SANDBOX_HTTPS_CLIENT

    ap = argparse.ArgumentParser()
    ap.add_argument("--tests", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--projects", default="")
    args = ap.parse_args()
    manifest = json.loads(Path(args.tests).read_text(encoding="utf-8"))
    selected = [p for p in args.projects.split(",") if p] or sorted({t["project"] for t in manifest["tests"]})
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    user, _ = R.get_user_model().objects.get_or_create(username="pdq_coverage")
    client = R.APIClient()
    client.force_authenticate(user=user)
    runner = SandboxRunner(SandboxSettings.from_settings())
    support = Path(support_path).read_text(encoding="utf-8")
    result = {"manifest_sha256": manifest["manifest_sha256"], "image": runner.sandbox.image, "projects": {}}
    key = 950000
    for project in selected:
        tests = [t for t in manifest["tests"] if t["project"] == project]
        ctx = R.product_context(client, project)
        refs = {r["requirement_code"]: r.get("specification") or {}
                for r in json.loads(R.REFERENCES[project].read_text(encoding="utf-8"))}
        discovered = discovered_operations(ctx["run"].ast_results)
        modules, index = R.build_modules(tests)
        key += 1
        baseline = R.execute(ctx, project, modules, key)
        archive = R._Archive(R.zip_tree(R.inv.PROJECTS[project], project))
        fake = R.SimpleNamespace(source_type="ARCHIVE", source_archive=archive, source_directory="")
        per_method = {}
        for meth in sorted({t["method"] for t in tests}):
            mods = sorted({m.module for m in modules for pk, _n in m.tests if index[pk]["method"] == meth})
            key += 1
            ws = build_workspace(run_id=key, project=fake, project_root=ctx["project_root"],
                                 settings_module=ctx["settings_module"], modules=modules, fixtures=ctx["fixtures"],
                                 support_source=support,
                                 conftest_source=codegen.build_conftest(ctx["fixtures"]) + SANDBOX_HTTPS_CLIENT)
            try:
                code, lines, _ev = runner.run_command(run_id=key, workspace_root=str(ws.root),
                                                      settings_module=ws.settings_module,
                                                      command=["-c", _CODE, *[f"tk_tests/{m}" for m in mods]],
                                                      timeout_s=300)
            finally:
                ws.cleanup()
            files = {}
            for ln in lines:
                m = _LINE.match(ln)
                if m:
                    files[m.group(1)] = {"statements": int(m.group(2)), "missing": int(m.group(3))}
            stmts = sum(f["statements"] for f in files.values())
            miss = sum(f["missing"] for f in files.values())
            version = next((ln.split()[1] for ln in lines if ln.startswith("TKCOV_VERSION")), None)
            ran = {pk for pk, t in index.items() if t["method"] == meth
                   and baseline["tests"][pk]["status"] in ("PASS", "FAIL")}
            # Test senaryo kimliği <gereksinim>-<ROL> (ör. DST-02-USER); referans anahtarı gereksinim kodudur.
            calls = {k for pk in ran
                     if (k := endpoint_key(refs.get(index[pk]["scenario"].rsplit("-", 1)[0], {})))}
            covered = covered_operations(discovered, calls)
            per_method[meth] = {
                "exit_code": code, "coverage_version": version, "files": files,
                "line_coverage": round((stmts - miss) / stmts, 3) if stmts and version else None,
                "operations_covered": covered,
                "operation_coverage": round(len(covered) / len(discovered), 3) if discovered else None,
            }
            print(project, meth, per_method[meth]["line_coverage"], per_method[meth]["operation_coverage"], flush=True)
        result["projects"][project] = {"discovered_operations": [f"{m} {p}" for m, p in discovered],
                                       "methods": per_method}
    (out / "coverage_results.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n",
                                               encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
