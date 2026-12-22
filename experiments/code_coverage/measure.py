"""Hedef uygulama satır/dal kapsamı — üretilen testlerin hedef projede yürüttüğü kod (ürün birim test kapsamı DEĞİL).

Ürünün `execute_run` çalışma alanı adımları birebir tekrarlanır (aynı proje kopyası, conftest, fixture ve testler);
yalnızca komut farklıdır: pytest, coverage altında çalışır. Container, ürünün `docker_run_argv` kısıtlarıyla
başlatılır. Karşılaştırılabilirlik için aynı çalışma alanında yalnızca kurulum/import yapan bir taban koşusu da
ölçülür; "net" kapsam, testlerin tabana EK olarak yürüttüğü satırlardır.

Sınırlar: kapsam kökü proje dizinidir; migrations, tests, settings ve manage.py hariç tutulur. Dal kapsamı
coverage.py'nin `--branch` ölçümüdür.
"""
from __future__ import annotations

import dataclasses
import json

COV_CODE = r'''
import json, sys, coverage, pytest
cov = coverage.Coverage(data_file="/tmp/tk.cov", branch=True, source=["/sandbox/work/project"],
    omit=["*/migrations/*", "*/tests/*", "*/tests.py", "*/test_*.py", "*/manage.py", "*/settings*.py"])
cov.start()
rc = pytest.main(["-q", "-p", "no:cacheprovider", "-o", "console_output_style=classic", "--tb=no", "-k", sys.argv[1],
                  "tk_tests"])
cov.stop(); cov.save()
data = cov.get_data()
tot = dict(statements=0, covered=0, branches=0, covered_branches=0)
for f in sorted(data.measured_files()):
    try:
        a = cov._analyze(f)
    except Exception:
        continue
    n = a.numbers
    row = dict(f=f.replace("/sandbox/work/project/", ""), s=n.n_statements, c=n.n_executed,
               b=n.n_branches, cb=n.n_branches - n.n_missing_branches)
    for k, v in (("statements", n.n_statements), ("covered", n.n_executed), ("branches", n.n_branches),
                 ("covered_branches", n.n_branches - n.n_missing_branches)):
        tot[k] += v
    print("@@COVF " + json.dumps(row, separators=(",", ":")), flush=True)
print("@@COV " + json.dumps(dict(tot, pytest_rc=int(rc))), flush=True)
'''


def _parse(lines: list[str]) -> dict:
    files, total = [], None
    for line in lines:
        if line.startswith("@@COVF "):
            try:
                files.append(json.loads(line[7:]))
            except ValueError:
                pass
        elif line.startswith("@@COV "):
            total = json.loads(line[6:])
    return {"total": total, "files": files}


def measure(run, image: str) -> dict:
    """``run``: yürütmesi bitmiş AnalysisRun. Dönüş: ham, taban ve net kapsam."""
    from core.ast_analysis.source import read_project
    from core.generation import _agentpath  # noqa: F401
    from core.sandbox.config import SandboxSettings
    from core.sandbox.runner import SandboxRunner
    from core.sandbox.workspace import TestModule, build_workspace, group_modules, remove_workspace
    from core.test_execution import SANDBOX_HTTPS_CLIENT, _fixture_names, eligible_tests

    from agent.test_generation.rule_based import codegen
    from agent.test_generation.rule_based.runtime_support import __file__ as support_path

    tests = list(eligible_tests(run))
    if not tests:
        return {"status": "NO_EXECUTABLE_TESTS"}
    modules, rejected = group_modules(tests)
    report = run.ast_results or {}
    settings_module = (report.get("settings") or {}).get("settings_module") or ""
    fixtures = _fixture_names(run, read_project(run.project))
    support = open(support_path, encoding="utf-8").read()
    baseline_mod = TestModule(module="test_tk_cov_baseline.py",
                              code="def test_tk_cov_baseline(seeded_db, api_client):\n    pass\n", tests=[])
    ws = build_workspace(run_id=run.pk, project=run.project, project_root=report.get("project_root") or "",
                         settings_module=settings_module, modules=[*modules, baseline_mod], fixtures=fixtures,
                         support_source=support,
                         conftest_source=codegen.build_conftest(fixtures) + SANDBOX_HTTPS_CLIENT)
    sandbox = dataclasses.replace(SandboxSettings.from_settings(), image=image)
    runner = SandboxRunner(sandbox)
    out = {"status": "OK", "image": image, "tests": len(tests), "rejected_modules": len(rejected)}
    try:
        for label, selector in (("raw", "not test_tk_cov_baseline"), ("baseline", "test_tk_cov_baseline")):
            code, lines, _ = runner.run_command(run_id=run.pk, workspace_root=str(ws.root),
                                                settings_module=ws.settings_module,
                                                command=["-c", COV_CODE, selector], timeout_s=900)
            parsed = _parse(lines)
            out[label] = parsed["total"]
            out[f"{label}_files"] = parsed["files"]
            out[f"{label}_exit"] = code
            if parsed["total"] is None:
                out[f"{label}_tail"] = lines[-15:]
    finally:
        remove_workspace(ws.root)
    raw, base = out.get("raw"), out.get("baseline")
    if raw and base:
        # Taban ve ham koşu aynı kurulum/import adımlarını içerir; net = testlerin tabana ek yürüttüğü satır/dal.
        out["net_lines_over_baseline"] = raw["covered"] - base["covered"]
        out["net_branches_over_baseline"] = raw["covered_branches"] - base["covered_branches"]
        for k, (num, den) in {"line_pct": ("covered", "statements"), "branch_pct": ("covered_branches", "branches")
                              }.items():
            out[k] = round(raw[num] / raw[den], 4) if raw[den] else None
            out[f"baseline_{k}"] = round(base[num] / base[den], 4) if base[den] else None
    return out
