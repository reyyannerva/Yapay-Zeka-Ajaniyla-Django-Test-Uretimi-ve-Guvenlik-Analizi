"""H7-02 / #53 gerçek sandbox E2E'si için PostgreSQL sondası (salt okunur).

Django ORM ile bir analizin yürütme ve bulgu kayıtlarını özetler; parola, token, kaynak kodu veya kişisel veri
yazdırmaz. Çıktı tek satır JSON'dur.

    cd backend && python ../e2e/h7-02/sandbox_probe.py run 12
"""
import json
import os
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402
from django.db.models import Count  # noqa: E402

from core.models import AnalysisRun, GeneratedTest, SecurityFinding, TestExecution  # noqa: E402


def run_state(run_id: int) -> dict:
    run = AnalysisRun.objects.get(pk=run_id)
    execs = TestExecution.objects.filter(generated_test__analysis_run=run).select_related("generated_test")
    by_attempt: dict[int, Counter] = {}
    methods: dict[str, Counter] = {}
    latest = max([e.attempt_number for e in execs], default=0)
    for e in execs:
        by_attempt.setdefault(e.attempt_number, Counter())[e.status] += 1
        if e.attempt_number == latest:
            m = ((e.generated_test.generation_metadata or {}).get("http_method") or "?").upper()
            methods.setdefault(m, Counter())[e.status] += 1
    executed = [e for e in execs if e.attempt_number == latest and e.status in ("PASS", "FAIL", "ERROR", "TIMEOUT",
                                                                                "SKIPPED")]
    findings = SecurityFinding.objects.filter(analysis_run=run)
    dup_fp = findings.values("fingerprint").annotate(n=Count("id")).filter(n__gt=1).count()
    cross = findings.exclude(test_execution__isnull=True).exclude(test_execution__generated_test__analysis_run=run)
    return {
        "vendor": connection.vendor,
        "status": run.status,
        "error_code": run.error_code or None,
        "generated_tests": GeneratedTest.objects.filter(analysis_run=run).count(),
        "attempts": {str(k): dict(v) for k, v in sorted(by_attempt.items())},
        "latest_attempt": latest,
        "methods_latest": {k: dict(v) for k, v in sorted(methods.items())},
        "executed_latest": len(executed),
        "executed_missing_duration": sum(1 for e in executed if e.duration_ms is None or e.started_at is None
                                         or e.finished_at is None),
        "findings": findings.count(),
        "findings_by_source": dict(Counter(findings.values_list("source", flat=True))),
        "findings_by_classification": dict(Counter(findings.values_list("classification", flat=True))),
        "duplicate_fingerprints": dup_fp,
        "findings_linked_to_other_run": cross.count(),
        "original_code_preserved": all(bool(t.source_code) and len(t.code_sha256 or "") == 64
                                       for t in GeneratedTest.objects.filter(analysis_run=run)),
    }


def main(argv: list[str]) -> dict:
    command, *args = argv
    if command == "run":
        return run_state(int(args[0]))
    if command == "redeliver":
        # Aynı yürütme görevini (aynı deneme) gerçek broker'a yeniden yayınlar: acks_late yeniden teslimini
        # taklit eder. Gerçek worker görevi alır; idempotentlik kuralı çalışmayı/bulguları değiştirmemelidir.
        from core.tasks import run_test_execution
        run = AnalysisRun.objects.get(pk=int(args[0]))
        attempt = ((run.processing_metadata or {}).get("execution") or {}).get("attempt")
        result = run_test_execution.delay(run.pk, attempt)
        return {"queued": True, "attempt": attempt, "task_id_present": bool(result.id)}
    raise SystemExit(f"bilinmeyen komut: {command}")


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1:]), ensure_ascii=False, default=str))
