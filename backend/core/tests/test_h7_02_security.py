"""H7-02 / #53: güvenlik analizi — Bandit (gerçek), checklist, AST kanıtı, OWASP, sınıflandırma, dedup."""
import re
import subprocess

import pytest

from core.ast_analysis.report import analyze_source
from core.ast_analysis.source import read_directory, read_memory
from core.models import SecurityFinding
from core.models.security import OWASP_API_2023_REGEX
from core.security_analysis import (OWASP_MAP, RECOMMENDATIONS, Candidate, ast_candidates, checklist_candidates,
                                    fingerprint, mask_literals, owasp_for, parse_check_deploy, persist_findings,
                                    run_bandit, static_scan)

from .conftest import SOURCE_ROOT, make_run

VULNERABLE = {
    "manage.py": b"import os\n",
    "app/views.py": (b"import subprocess\n\ndef run(cmd):\n    return subprocess.call(cmd, shell=True)\n\n"
                     b"password = 'hunter2-canary'\n\ndef calc(expr):\n    return eval(expr)\n"),
    # Projenin kendi Bandit ayarı (kuralları kapatmaya çalışır) DİKKATE ALINMAZ.
    ".bandit": b"[bandit]\nskips = B602,B105,B307\n",
    "setup.cfg": b"[bandit]\nskips = B602\n",
}


@pytest.fixture(scope="module")
def sample_report():
    return analyze_source(read_directory(SOURCE_ROOT, "sample_app"))


def test_bandit_runs_with_trusted_config_and_ignores_project_config():
    status, cands = run_bandit(read_memory(VULNERABLE), "")
    assert status["status"] == "OK" and status["files_scanned"] == 2
    ids = {c.rule_id for c in cands}
    assert {"B602", "B105", "B307"} <= ids
    b602 = next(c for c in cands if c.rule_id == "B602")
    assert b602.owasp is None  # 2023 listesinde "Injection" yok: zorla kategori atanmaz
    assert b602.file_path == "app/views.py" and b602.line_number == 4 and b602.recommendation_key == "BANDIT_SUBPROCESS"
    b105 = next(c for c in cands if c.rule_id == "B105")
    assert b105.owasp == "API8:2023" and "hunter2-canary" not in b105.evidence + b105.description


def test_bandit_tool_failure_is_not_reported_as_no_findings(monkeypatch):
    real = subprocess.run

    def broken(argv, **kw):
        if "bandit" in argv:
            return subprocess.CompletedProcess(argv, 2, b"", b"Traceback: crash")
        return real(argv, **kw)
    monkeypatch.setattr(subprocess, "run", broken)
    status, cands = run_bandit(read_memory(VULNERABLE), "")
    assert status["status"] == "TOOL_ERROR" and cands == []


def test_bandit_timeout_is_reported(monkeypatch):
    def slow(argv, **kw):
        raise subprocess.TimeoutExpired(argv, 1)
    monkeypatch.setattr(subprocess, "run", slow)
    assert run_bandit(read_memory(VULNERABLE), "")[0]["status"] == "TIMEOUT"


def test_bandit_scopes_to_project_root_and_handles_empty_project():
    files = {"other/x.py": b"eval('1')\n", "proj/manage.py": b"x = 1\n"}
    status, cands = run_bandit(read_memory(files), "proj")
    assert status == {"status": "OK", "files_scanned": 1, "findings": 0, "parse_errors": 0,
                      "version": status.get("version")}
    assert run_bandit(read_memory({"a.txt": b"x"}), "")[0]["status"] == "OK"


def test_checklist_from_sample_app_settings(sample_report):
    cands = {c.rule_id: c for c in checklist_candidates(sample_report)}
    assert cands["ALLOWED_HOSTS_WILDCARD"].classification == "POSSIBLE"
    assert cands["ALLOWED_HOSTS_WILDCARD"].file_path == "config/settings.py"
    assert cands["DEBUG_RUNTIME_DEPENDENT"].classification == "UNCERTAIN"
    assert cands["DRF_DEFAULT_ALLOW_ANY"].owasp == "API8:2023"
    assert all(c.recommendation_key in RECOMMENDATIONS for c in cands.values())
    assert all(c.classification != "VERIFIED" for c in cands.values())  # statik gözlem doğrulanmış açık değildir


def test_ast_access_candidates_only_from_observed_permissions():
    report = {"endpoints": [
        {"path": "/a/", "view": {"name": "A", "file": "a.py", "line": 3},
         "operations": {"POST": {"authorization": {"permission_classes": ["AllowAny"], "source": "view_attribute"}},
                        "GET": {"authorization": {"permission_classes": ["AllowAny"], "source": "view_attribute"}}}},
        {"path": "/b/", "view": {"name": "B"}, "operations": {"GET": {"authorization": {"permission_classes": None}}}},
    ]}
    cands = ast_candidates(report, {("/a/", "POST"): 99})
    assert [(c.rule_id, c.endpoint_id, c.owasp) for c in cands] == [("ENDPOINT_ALLOW_ANY_UNSAFE", 99, "API5:2023")]


def test_owasp_mapping_is_2023_only_and_null_without_match():
    for rule, cat in OWASP_MAP.items():
        assert cat is None or re.match(OWASP_API_2023_REGEX, cat), rule
    assert owasp_for("B602") is None and owasp_for("UNKNOWN_RULE") is None
    assert owasp_for("security.W999") == "API8:2023"


def test_persist_deduplicates_and_merges_evidence_across_sources(run):
    a = Candidate(source="DJANGO_CHECKLIST", rule_id="DEBUG_ENABLED", severity="HIGH", classification="POSSIBLE",
                  title="DEBUG", owasp="API8:2023", key=("CONFIG", "DEBUG", "DEBUG_ENABLED", ""))
    b = Candidate(source="CHECK_DEPLOY", rule_id="security.W018", severity="HIGH", classification="VERIFIED",
                  title="check --deploy security.W018", evidence="DEBUG True",
                  key=("CONFIG", "DEBUG", "DEBUG_ENABLED", ""))
    assert persist_findings(run.pk, [a]) == {"created": 1, "merged": 0}
    assert persist_findings(run.pk, [a, b]) == {"created": 0, "merged": 2}
    f = SecurityFinding.objects.get(analysis_run=run)
    assert f.classification == "VERIFIED" and f.source == "CHECK_DEPLOY"
    assert f.details["sources"] == ["CHECK_DEPLOY", "DJANGO_CHECKLIST"] and len(f.details["evidence"]) == 2
    assert f.recommendation_key is None or f.recommendation_key in RECOMMENDATIONS


def test_persist_never_stores_absolute_or_traversal_paths(run):
    persist_findings(run.pk, [Candidate(source="BANDIT", rule_id="B1", severity="LOW", classification="UNCERTAIN",
                                        title="x", file_path="/etc/../passwd", key=("x",))])
    assert SecurityFinding.objects.get(analysis_run=run).file_path == ""


def test_secret_like_text_in_evidence_is_redacted(run):
    persist_findings(run.pk, [Candidate(source="BANDIT", rule_id="B2", severity="LOW", classification="UNCERTAIN",
                                        title="x", evidence="token = 'gsk_" + "A" * 40 + "'", key=("y",))])
    f = SecurityFinding.objects.get(analysis_run=run)
    assert "gsk_" + "A" * 40 not in f.evidence_excerpt + str(f.details)


def test_mask_literals():
    assert mask_literals("p = 'x' + \"y\"") == "p = '<maskelendi>' + '<maskelendi>'"


def test_parse_check_deploy_extracts_security_ids_only():
    lines = ["System check identified some issues:", "", "WARNINGS:",
             "?: (security.W004) You have not set a value for the SECURE_HSTS_SECONDS setting.",
             "   If your entire site is served only over SSL.",
             "?: (security.W004) duplicate", "?: (models.W042) Auto-created primary key",
             "", "System check identified 3 issues (0 silenced)."]
    pairs = parse_check_deploy(lines)
    assert [p[0] for p in pairs] == ["security.W004"] and "served only over SSL" in pairs[0][1]


def test_fingerprint_is_stable_sha256():
    assert fingerprint("a", 1) == fingerprint("a", 1) != fingerprint("a", 2)
    assert re.fullmatch(r"[a-f0-9]{64}", fingerprint("x"))


def test_static_scan_on_real_sample_app_run(project, sample_report):
    from core.generation.ast_input import persist_ast_results
    run = make_run(project)
    persist_ast_results(run, sample_report, None, [])
    tools = static_scan(run.pk)
    assert tools["bandit"]["status"] == "OK" and tools["django_checklist"]["status"] == "OK"
    run.refresh_from_db()
    assert run.processing_metadata["security"]["tools"]["bandit"]["status"] == "OK"
    rules = set(SecurityFinding.objects.filter(analysis_run=run).values_list("rule_id", flat=True))
    assert {"ALLOWED_HOSTS_WILDCARD", "DRF_DEFAULT_ALLOW_ANY"} <= rules
    before = SecurityFinding.objects.filter(analysis_run=run).count()
    static_scan(run.pk)  # yeniden çalıştırma çoğaltmaz
    assert SecurityFinding.objects.filter(analysis_run=run).count() == before


def test_static_scan_with_failed_ast_still_runs_bandit_and_reports_unavailable_checklist(project):
    run = make_run(project, ast_results={"status": "failed"})
    tools = static_scan(run.pk)
    assert tools["django_checklist"]["status"] == "NOT_AVAILABLE" and tools["bandit"]["status"] == "OK"


def test_recommendation_catalogue_covers_every_mapped_rule():
    behavioural = {"AUTHZ_OBJECT_ACCESS", "AUTHN_MISSING", "AUTHZ_FUNCTION_ACCESS"}
    assert behavioural <= set(RECOMMENDATIONS)
    assert all(len(text) > 30 for text in RECOMMENDATIONS.values())


def test_bandit_hardcoded_secret_on_same_line_merges_with_checklist_finding(run):
    """B105 ve checklist SECRET_KEY_HARDCODED aynı dosya+satırda: tek bulgu, iki kaynağın kanıtı korunur."""
    from core.security_analysis import correlate_secret_findings
    cl = Candidate(source="DJANGO_CHECKLIST", rule_id="SECRET_KEY_HARDCODED", severity="HIGH",
                   classification="POSSIBLE", title="SECRET_KEY", file_path="config/settings.py", line_number=7,
                   owasp="API8:2023", key=("CONFIG", "SECRET_KEY", "SECRET_KEY_HARDCODED", ""))
    same = Candidate(source="BANDIT", rule_id="B105", severity="LOW", classification="POSSIBLE", title="B105",
                     file_path="config/settings.py", line_number=7, key=("BANDIT", "B105", "config/settings.py", 7))
    other = Candidate(source="BANDIT", rule_id="B105", severity="LOW", classification="POSSIBLE", title="B105",
                      file_path="app/views.py", line_number=3, key=("BANDIT", "B105", "app/views.py", 3))
    unrelated = Candidate(source="BANDIT", rule_id="B602", severity="HIGH", classification="POSSIBLE", title="B602",
                          file_path="config/settings.py", line_number=7, key=("BANDIT", "B602", "config/settings.py", 7))
    assert correlate_secret_findings([cl], [same, other, unrelated]) == 1
    persist_findings(run.pk, [cl, same, other, unrelated])
    findings = SecurityFinding.objects.filter(analysis_run=run)
    assert findings.count() == 3   # yalnızca aynı satırdaki sabit gizli değer birleşti
    merged = findings.get(rule_id="SECRET_KEY_HARDCODED")
    assert merged.details["sources"] == ["BANDIT", "DJANGO_CHECKLIST"] and merged.classification == "POSSIBLE"


def test_check_deploy_weak_key_does_not_verify_hardcoded_key_finding(run):
    """security.W009 (zayıf anahtar) sabit kodlanmış anahtarı DOĞRULAMAZ: ayrı bulgu, checklist POSSIBLE kalır."""
    from core.security_analysis import check_deploy_candidates
    cl = Candidate(source="DJANGO_CHECKLIST", rule_id="SECRET_KEY_HARDCODED", severity="HIGH",
                   classification="POSSIBLE", title="SECRET_KEY", owasp="API8:2023",
                   key=("CONFIG", "SECRET_KEY", "SECRET_KEY_HARDCODED", ""))
    w009 = check_deploy_candidates([("security.W009", "Your SECRET_KEY has less than 50 characters")])
    persist_findings(run.pk, [cl, *w009])
    by = {f.rule_id: f for f in SecurityFinding.objects.filter(analysis_run=run)}
    assert by["SECRET_KEY_HARDCODED"].classification == "POSSIBLE"
    assert by["security.W009"].classification == "VERIFIED" and by["security.W009"].recommendation_key == "SECRET_KEY_WEAK"


def test_bandit_never_imports_or_executes_target_code(tmp_path):
    """Bandit yalnızca AST okur: modül düzeyinde dosya yazan/komut çalıştıran hedef kod çalışmaz."""
    marker = tmp_path / "executed-marker.txt"
    evil = (f"import os\nopen({str(marker)!r}, 'w').write('x')\nos.system('touch {marker}')\n").encode()
    status, cands = run_bandit(read_memory({"manage.py": b"", "app/evil.py": evil}), "")
    assert status["status"] == "OK" and status["files_scanned"] == 2
    assert not marker.exists()
    assert any(c.rule_id == "B605" for c in cands)  # os.system statik olarak raporlandı


def test_check_deploy_middleware_warning_merges_with_checklist_and_replaces_static_wording(run):
    """W003 (CSRF middleware yok) ile checklist MIDDLEWARE_MISSING aynı sorundur: tek bulgu. VERIFIED'a yükselen
    kayıtta statik "doğrulanmış açık değildir" açıklaması kalmaz; statik kanıt details.evidence'te korunur."""
    from core.security_analysis import check_deploy_candidates
    cl = Candidate(source="DJANGO_CHECKLIST", rule_id="MIDDLEWARE_MISSING", severity="MEDIUM",
                   classification="POSSIBLE", title="Güvenlik middleware'i eksik: CsrfViewMiddleware",
                   description="MIDDLEWARE gözlemi: CsrfViewMiddleware. Bu bir yapılandırma gözlemidir, doğrulanmış açık değildir.",
                   confidence="HIGH", owasp="API8:2023", key=("CONFIG", "MIDDLEWARE", "MIDDLEWARE_MISSING", "CsrfViewMiddleware"))
    w003 = check_deploy_candidates([("security.W003", "You don't appear to be using Django's built-in CSRF protection")])
    persist_findings(run.pk, [cl])
    persist_findings(run.pk, w003)
    f = SecurityFinding.objects.get(analysis_run=run)
    assert f.classification == "VERIFIED" and f.severity == "MEDIUM"
    assert "doğrulanmış açık değildir" not in f.description and "CSRF" in f.description
    assert f.details["sources"] == ["CHECK_DEPLOY", "DJANGO_CHECKLIST"] and len(f.details["evidence"]) == 2
    assert f.recommendation_key == "MIDDLEWARE_MISSING"


def test_actor_relation_is_read_from_the_generated_test_docstring_only():
    from types import SimpleNamespace

    from core.security_analysis import actor_relation
    code = ('def test_a(x):\n    """SC-FLW-002 · DELETE /api/x/3/ · user (carol; fixture ilişkisi: sahip_olmayan) · beklenen 403"""\n'
            '    pass\n\ndef test_b(x):\n    """SC-DEL-001 · owner (alice; fixture ilişkisi: kaynak_sahibi)"""\n')
    assert actor_relation(SimpleNamespace(source_code=code, test_name="test_a")) == "sahip_olmayan"
    assert actor_relation(SimpleNamespace(source_code=code, test_name="test_b")) == "kaynak_sahibi"
    assert actor_relation(SimpleNamespace(source_code="def test_c():\n    pass\n", test_name="test_c")) is None
