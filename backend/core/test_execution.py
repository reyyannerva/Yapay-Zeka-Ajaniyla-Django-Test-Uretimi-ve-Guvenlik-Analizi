"""İzole test yürütme orkestrasyonu — H7-02 / Issue #53.

Durum akışı: ``GENERATED → EXECUTING → SCANNING → COMPLETED``. Bir testin FAIL olması çalıştırmayı FAILED
yapmaz; FAILED yalnızca **teknik** hatalarda (sandbox yok, çalışma alanı kurulamadı, toplama tamamen başarısız,
runner protokolü bozuldu, yürütme kesildi) kullanılır ve sahte test sonucu üretilmez.

Güvenlik: bu modül hedef projeyi veya üretilen testleri **import etmez/çalıştırmaz**. Yürütme yalnızca
``core.sandbox.runner`` üzerinden Docker container'ında yapılır; host yalnızca protokol olaylarını okur.

İdempotentlik: her yürütme denemesi ``processing_metadata["execution"]["attempt"]`` ile numaralanır ve
``TestExecution.attempt_number`` ile eşleşir. Görev yalnızca ``EXECUTING`` + aynı deneme + ``QUEUED`` durumunda
işi üstlenir; yeniden teslim edilen (redelivery) mesaj çalışan/biten denemeyi tekrar çalıştırmaz. Önceki
teslimat işçi çökmesiyle yarıda kaldıysa açık satırlar INFRASTRUCTURE hatasıyla kapatılır ve kayıt FAILED olur.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from .models import AnalysisRun, GeneratedTest, TestExecution
from .sandbox.protocol import check_exit_consistency, check_exit_result_consistency
from .observability import log_event
from .security.redaction import redact, redact_data

logger = logging.getLogger(__name__)

EXECUTION_FAILURE_MESSAGES = {
    "SANDBOX_UNAVAILABLE": "Test yürütme sandbox'ı (Docker) bu ortamda kullanılamıyor; testler çalıştırılmadı.",
    "WORKSPACE_ERROR": "Proje, izole çalışma alanına güvenli biçimde hazırlanamadı; testler çalıştırılmadı.",
    "EXECUTION_COLLECTION_FAILED": "Üretilen testler toplanamadı (import/sözdizimi/yapılandırma hatası).",
    "EXECUTION_PROTOCOL": "Sandbox sonuç protokolü doğrulanamadı; sonuçlara güvenilemediği için kayıt sonlandırıldı.",
    "EXECUTION_TIMEOUT": "Test yürütmesi toplam süre sınırını aştı; container durduruldu.",
    "EXECUTION_INTERRUPTED": "Test yürütmesi yarıda kesildi (işçi yeniden başlatıldı veya mesaj yeniden teslim edildi).",
    "EXECUTION_ERROR": "Test yürütmesi beklenmeyen bir hata nedeniyle tamamlanamadı.",
    "NO_EXECUTABLE_TESTS": "Yürütmeye uygun (doğrulanmış) üretilmiş test yok.",
}


#: H7-05 (H703-D03): yalnızca sandbox conftest'ine eklenir (H3-04 üreteci ve hedef ayarlar değişmez). Hedef
#: ``SECURE_SSL_REDIRECT=True`` ise uygulama HTTPS arkasında çalışır kabul edilir; ``api_client`` istekleri TLS
#: üzerinden gelmiş sayar ve uç davranışı ölçülür. Test açıkça ``secure=False`` verirse (ör. http→https yönlendirme
#: testi) korunur. ``check --deploy`` ve checklist hedefin özgün ayarını görür.
SANDBOX_HTTPS_CLIENT = '''

from django.conf import settings as _tk_settings


class _TkHttpsAwareClient(APIClient):
    def generic(self, method, path, data="", content_type="application/octet-stream", secure=None, **extra):
        if secure is None:
            secure = bool(getattr(_tk_settings, "SECURE_SSL_REDIRECT", False))
        return super().generic(method, path, data, content_type, secure=secure, **extra)


@pytest.fixture
def api_client():
    return _TkHttpsAwareClient()
'''


class ExecutionNotAllowed(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def eligible_tests(run: AnalysisRun):
    """Yürütmeye uygun testler: geçerli doğrulama + ``execution_ready``. Diğerleri asla çalıştırılmaz."""
    return (GeneratedTest.objects.filter(analysis_run=run, validation_status=GeneratedTest.ValidationStatus.VALID,
                                         generation_metadata__validation__execution_ready=True)
            .order_by("test_module", "test_name"))


def _exec_meta(run: AnalysisRun) -> dict:
    return dict((run.processing_metadata or {}).get("execution") or {})


def _save_meta(run: AnalysisRun, **changes) -> None:
    meta = dict(run.processing_metadata or {})
    execution = dict(meta.get("execution") or {})
    execution.update(redact_data(changes))
    meta["execution"] = execution
    run.processing_metadata = meta


# ---------------------------------------------------------------------------------------------- başlatma

def prepare_execution(run_id: int, *, sandbox_enabled: bool) -> tuple[AnalysisRun, int]:
    """``GENERATED`` kaydı ``EXECUTING``'e alır ve yeni denemenin PENDING satırlarını oluşturur (tek işlem).

    Hata: ``ExecutionNotAllowed`` (``invalid_state``/``active_run_exists``/``no_executable_tests``/
    ``sandbox_unavailable``). Durum değişikliği yalnızca tüm denetimler geçerse yapılır."""
    from .models import Project
    with transaction.atomic():
        run = AnalysisRun.objects.select_related("project").get(pk=run_id)
        Project.objects.select_for_update().get(pk=run.project_id)
        run = AnalysisRun.objects.select_for_update().get(pk=run_id)
        if run.status != AnalysisRun.Status.GENERATED:
            raise ExecutionNotAllowed("execution_not_allowed",
                                      "Yalnızca üretimi tamamlanmış (GENERATED) analiz yürütülebilir.")
        if AnalysisRun.objects.filter(project_id=run.project_id, status__in=AnalysisRun.ACTIVE_STATUSES) \
                .exclude(pk=run.pk).exists():
            raise ExecutionNotAllowed("active_run_exists", "Bu proje için zaten aktif bir analiz var.")
        tests = list(eligible_tests(run).only("id"))
        if not tests:
            raise ExecutionNotAllowed("no_executable_tests", EXECUTION_FAILURE_MESSAGES["NO_EXECUTABLE_TESTS"])
        if not sandbox_enabled:
            raise ExecutionNotAllowed("sandbox_unavailable", EXECUTION_FAILURE_MESSAGES["SANDBOX_UNAVAILABLE"])
        previous = TestExecution.objects.filter(generated_test__analysis_run=run).aggregate(m=Max("attempt_number"))
        attempt = (previous["m"] or 0) + 1
        TestExecution.objects.bulk_create(
            [TestExecution(generated_test_id=t.pk, attempt_number=attempt) for t in tests])
        run.status = AnalysisRun.Status.EXECUTING
        run.finished_at = None
        run.error_code = ""
        run.error_message = ""
        _save_meta(run, attempt=attempt, state="QUEUED", eligible=len(tests), collected=None, phase="QUEUED",
                   queued_at=timezone.now().isoformat(), started_at=None, finished_at=None, outcome=None,
                   violations=[], evidence=None)
        run.save(update_fields=["status", "finished_at", "error_code", "error_message", "processing_metadata",
                                "updated_at"])
    return run, attempt


def revert_unqueued(run_id: int, attempt: int) -> None:
    """Görev kuyruğa alınamadıysa: denemenin satırları NOT_RUN olur, kayıt GENERATED'e döner (üretim korunur)."""
    with transaction.atomic():
        run = AnalysisRun.objects.select_for_update().get(pk=run_id)
        if run.status != AnalysisRun.Status.EXECUTING or _exec_meta(run).get("attempt") != attempt:
            return
        _close_open(run, attempt, running_status=TestExecution.Status.NOT_RUN, reason="QUEUE_ERROR")
        run.status = AnalysisRun.Status.GENERATED
        run.finished_at = timezone.now()
        _save_meta(run, state="QUEUE_ERROR", phase="DONE", outcome="QUEUE_ERROR", finished_at=timezone.now().isoformat())
        run.save(update_fields=["status", "finished_at", "processing_metadata", "updated_at"])


# ---------------------------------------------------------------------------------------------- satır güncelleme

def _close_open(run: AnalysisRun, attempt: int, *, running_status: str, reason: str,
                error_type: str | None = None) -> int:
    """Denemenin açık (PENDING/RUNNING) satırlarını kapatır. PENDING → NOT_RUN; RUNNING → ``running_status``."""
    now = timezone.now()
    base = TestExecution.objects.filter(generated_test__analysis_run=run, attempt_number=attempt)
    n = base.filter(status=TestExecution.Status.PENDING).update(
        status=TestExecution.Status.NOT_RUN, error_type=error_type if error_type and error_type != "TIMEOUT" else None,
        error_origin=TestExecution.ErrorOrigin.INFRASTRUCTURE, result_details={"reason": reason})
    for ex in base.filter(status=TestExecution.Status.RUNNING):
        ex.status = running_status
        ex.error_origin = TestExecution.ErrorOrigin.INFRASTRUCTURE
        ex.result_details = {**(ex.result_details or {}), "reason": reason}
        if running_status == TestExecution.Status.NOT_RUN:
            ex.started_at = None
            ex.error_type = None
        else:
            ex.finished_at = max(now, ex.started_at)
            ex.duration_ms = int((ex.finished_at - ex.started_at).total_seconds() * 1000)
            ex.error_type = (TestExecution.ErrorType.TIMEOUT if running_status == TestExecution.Status.TIMEOUT
                             else error_type or TestExecution.ErrorType.OTHER)
            ex.error_summary = EXECUTION_FAILURE_MESSAGES.get(reason, reason)[:2000]
        ex.save()
        n += 1
    return n


def close_open_executions_for_failed_run(run: AnalysisRun, reason: str) -> None:
    """``mark_run_failed`` tarafından çağrılır (ör. bayat EXECUTING → TASK_LOST): açık satır bırakılmaz."""
    attempt = _exec_meta(run).get("attempt")
    if attempt:
        _close_open(run, attempt, running_status=TestExecution.Status.ERROR, reason=reason)


@dataclass
class _Recorder:
    run_id: int
    attempt: int
    ids: dict[str, int]          # node id → GeneratedTest id
    results: int = 0
    # H9-04 / #67: "start" satırının host'a ulaştığı monotonic an (okuyucu iş parçacığı damgası).
    started_mono: dict[str, float] = field(default_factory=dict)

    def _row(self, nodeid: str) -> TestExecution | None:
        gt = self.ids.get(nodeid)
        if gt is None:
            return None
        return (TestExecution.objects.select_related("generated_test")
                .filter(generated_test_id=gt, attempt_number=self.attempt).first())

    def collected(self, nodeids: list[str]) -> None:
        missing = [gid for nid, gid in self.ids.items() if nid not in set(nodeids)]
        TestExecution.objects.filter(generated_test_id__in=missing, attempt_number=self.attempt,
                                     status=TestExecution.Status.PENDING).update(
            status=TestExecution.Status.NOT_RUN, error_type=TestExecution.ErrorType.COLLECTION,
            error_origin=TestExecution.ErrorOrigin.TEST_CODE,
            error_summary="Test toplanamadı (modül import/sözdizimi hatası veya test bulunamadı).",
            result_details={"reason": "NOT_COLLECTED"})
        log_event(logger, logging.WARNING if missing else logging.INFO, "sandbox.collection",
                  "Test toplama tamamlandı.", analysis_run_id=self.run_id, attempt=self.attempt,
                  collected=len(nodeids), not_collected=len(missing))
        self._heartbeat(collected=len(nodeids), phase="RUNNING_TESTS")

    def event(self, ev) -> None:
        row = self._row(ev.nodeid)
        if row is None or row.is_terminal:
            return
        now = timezone.now()
        if ev.kind == "start":
            if row.status == TestExecution.Status.PENDING:
                row.status = TestExecution.Status.RUNNING
                row.started_at = now
                row.result_details = {"nodeid": ev.nodeid}
                row.save(update_fields=["status", "started_at", "result_details"])
            if getattr(ev, "received_at", None) is not None:
                self.started_mono.setdefault(ev.nodeid, ev.received_at)
            return
        d = ev.data
        if row.started_at is None:
            row.started_at = now
        row.status = d["status"]
        row.finished_at = max(now, row.started_at)
        start_mono = self.started_mono.get(ev.nodeid)
        if start_mono is not None and getattr(ev, "received_at", None) is not None:
            # Üst sınır, satırların akışa geliş anlarından hesaplanır (olay işleme gecikmesinden bağımsız).
            observed_ms = int((ev.received_at - start_mono) * 1000)
        else:
            observed_ms = int((row.finished_at - row.started_at).total_seconds() * 1000)
        row.duration_ms = min(d["duration_ms"], observed_ms) if observed_ms > 0 else d["duration_ms"]
        row.error_type = d["error_type"]
        row.error_origin = d["error_origin"]
        row.error_summary = redact(d.get("summary") or "")[:2000]
        # H10-07 / B4: gözlenen HTTP durumu her FAIL'de kaydedilir (güvenlik bulgusu adayından bağımsız). Yalnızca
        # kesin kanıt kabul edilir: H3-04 mesajı veya diğer tarafı testin beklenen durumuna eşit pytest assert'i.
        row.observed_status = observed_status_of(row.status, d.get("summary") or "",
                                                 row.generated_test.expected_status)
        row.result_details = redact_data({"nodeid": ev.nodeid, "pytest_outcome": d.get("pytest_outcome"),
                                          "skip_reason": d.get("skip_reason") or None, "phase": d.get("phase")})
        row.save()
        self.results += 1
        # Test bazında sonuç (DEBUG): FAIL geçerli bir test sonucudur, sistem hatası değildir.
        log_event(logger, logging.DEBUG, "execution.test_result", "Test sonucu.", analysis_run_id=self.run_id,
                  attempt=self.attempt, nodeid=ev.nodeid, status=row.status, error_type=row.error_type or None,
                  error_origin=row.error_origin or None, duration_ms=row.duration_ms)
        self._heartbeat()

    def _heartbeat(self, **changes) -> None:
        with transaction.atomic():
            run = AnalysisRun.objects.select_for_update().get(pk=self.run_id)
            if run.status != AnalysisRun.Status.EXECUTING:
                return
            if changes:
                _save_meta(run, **changes)
            run.save(update_fields=["processing_metadata", "updated_at"])  # bayatlık algılaması için


# ---------------------------------------------------------------------------------------------- görev gövdesi

def observed_status_of(status: str, summary: str, expected_status: int | None) -> int | None:
    """FAIL sonucunun hata mesajından gözlenen HTTP durumu; kanıt yoksa veya sonuç FAIL değilse ``None``."""
    if status != TestExecution.Status.FAIL:
        return None
    from .security_analysis import observed_from_failure
    parsed = observed_from_failure(summary, expected_status)
    if parsed is None or not 100 <= parsed[1] <= 599:
        return None
    return parsed[1]


def _fixture_names(run: AnalysisRun, tree) -> list[str]:
    from .ast_analysis.summary import select_fixtures
    chosen = select_fixtures(run.ast_results or {}, tree.fixtures)
    return [p.rsplit("/", 1)[-1][:-5] for p in chosen["all"]]


def _mark_conflicted(attempt: int, generated_test_ids: list[int]) -> None:
    """Çelişkili olay alan testlerin (ilk kabul edilen) sonucu güvenilmez: PROTOCOL hatasına çevrilir.

    PASS/FAIL uydurulmaz; satır ERROR + PROTOCOL + INFRASTRUCTURE olur ve nedeni ``result_details``'e yazılır."""
    for ex in TestExecution.objects.filter(generated_test_id__in=generated_test_ids, attempt_number=attempt):
        reported = ex.status
        ex.status = TestExecution.Status.ERROR
        ex.error_type = TestExecution.ErrorType.PROTOCOL
        ex.error_origin = TestExecution.ErrorOrigin.INFRASTRUCTURE
        ex.error_summary = ("Bu test için çelişkili sonuç olayları alındı (olası kurcalama); bildirilen sonuç "
                            "güvenilir kabul edilmedi.")
        ex.result_details = {**(ex.result_details or {}), "reason": "CONFLICTING_EVENTS",
                             "reported_status": reported}
        if ex.started_at is None:
            ex.started_at = timezone.now()
        if ex.finished_at is None:
            ex.finished_at = max(timezone.now(), ex.started_at)
        ex.save()


def _fail(run_id: int, attempt: int, code: str, *, technical: str = "", running_status=None,
          error_type: str | None = None, extra: dict | None = None) -> dict:
    from .tasks import mark_run_failed
    ex = extra or {}
    log_event(logger, logging.WARNING if code in _EXPECTED_FAILURES else logging.ERROR, "execution.failed",
              "Test yürütmesi başarısız sonlandı.", analysis_run_id=run_id, attempt=attempt, error_code=code,
              category="sandbox_timeout" if code == "EXECUTION_TIMEOUT" else
              "resource_limit" if error_type == "OOM" or ex.get("output_truncated") else
              "test_collection" if code == "EXECUTION_COLLECTION_FAILED" else "system",
              exit_code=ex.get("exit_code"), wall_ms=ex.get("wall_ms"), timed_out=ex.get("timed_out"),
              oom_killed=ex.get("oom_killed"), output_truncated=ex.get("output_truncated"))
    with transaction.atomic():
        run = AnalysisRun.objects.select_for_update().get(pk=run_id)
        if run.status in (AnalysisRun.Status.EXECUTING, AnalysisRun.Status.SCANNING):
            _close_open(run, attempt, running_status=running_status or TestExecution.Status.ERROR, reason=code,
                        error_type=error_type)
            _save_meta(run, state="FAILED", phase="DONE", outcome=code, finished_at=timezone.now().isoformat(),
                       **(extra or {}))
            run.save(update_fields=["processing_metadata", "updated_at"])
    mark_run_failed(run_id, code, EXECUTION_FAILURE_MESSAGES.get(code), technical=technical or None)
    return {"status": AnalysisRun.Status.FAILED, "error_code": code}


#: Ortamın değil yürütülen kodun/sınırın sonucu olan sonlanmalar (WARNING); diğerleri sistem hatasıdır (ERROR).
_EXPECTED_FAILURES = frozenset({"EXECUTION_TIMEOUT", "EXECUTION_COLLECTION_FAILED"})


def _log_execution_summary(run_id: int, attempt: int, wall_ms: int | None) -> None:
    """H8-04 / #61: yürütme özeti. Test sonuçları (PASS/FAIL/SKIPPED/TIMEOUT), test/hedef uygulama kaynaklı hatalar
    (``test_errors``) ve altyapı (sistem) hataları ayrı sayılır; geçerli test başarısızlığı (FAIL) ve test kaynaklı
    ERROR sistem hatası olarak değerlendirilmez (log seviyesi yalnızca altyapı hatasında WARNING olur)."""
    counts: dict[str, int] = {}
    system_errors = test_errors = 0
    for status, origin in TestExecution.objects.filter(generated_test__analysis_run_id=run_id,
                                                        attempt_number=attempt).values_list("status", "error_origin"):
        counts[status] = counts.get(status, 0) + 1
        if status == TestExecution.Status.ERROR:
            if origin == TestExecution.ErrorOrigin.INFRASTRUCTURE:
                system_errors += 1
            else:  # test kodu veya hedef uygulama kaynaklı hata: yürütülen testin sonucudur
                test_errors += 1
    log_event(logger, logging.WARNING if system_errors else logging.INFO, "execution.completed",
              "Test yürütmesi tamamlandı.", analysis_run_id=run_id, attempt=attempt,
              by_status=dict(sorted(counts.items())), test_failures=counts.get(TestExecution.Status.FAIL, 0),
              test_errors=test_errors, system_errors=system_errors, wall_ms=wall_ms)


def execute_run(run_id: int, attempt: int, *, task_id: str | None = None, runner=None) -> dict:
    from .ast_analysis import SourceError
    from .ast_analysis.source import read_project
    from .sandbox.config import SandboxSettings
    from .sandbox.runner import SandboxError, SandboxRunner
    from .sandbox.workspace import WorkspaceError, build_workspace, group_modules

    with transaction.atomic():
        try:
            run = AnalysisRun.objects.select_for_update().select_related("project").get(pk=run_id)
        except AnalysisRun.DoesNotExist:
            return {"skipped": True, "status": None}
        meta = _exec_meta(run)
        if run.status != AnalysisRun.Status.EXECUTING or meta.get("attempt") != attempt:
            return {"skipped": True, "status": run.status}
        if meta.get("state") != "QUEUED":
            # Yeniden teslim: önceki teslimat bu denemeyi üstlenmiş ama bitirememiş (işçi çöktü/yeniden başladı).
            redelivered = True
        else:
            redelivered = False
            _save_meta(run, state="RUNNING", phase="PREPARING", task_id=task_id, started_at=timezone.now().isoformat())
            run.save(update_fields=["processing_metadata", "updated_at"])
    if redelivered:
        log_event(logger, logging.WARNING, "execution.redelivered",
                  "Yürütme görevi yeniden teslim edildi; yarım deneme kapatılıyor.", analysis_run_id=run_id,
                  attempt=attempt)
        return _fail(run_id, attempt, "EXECUTION_INTERRUPTED")

    prepare_started = time.perf_counter()
    tests = list(eligible_tests(run).filter(executions__attempt_number=attempt))
    modules, rejected = group_modules(tests)
    log_event(logger, logging.INFO, "execution.started", "Test yürütmesi başladı.", analysis_run_id=run_id,
              attempt=attempt, tests=len(tests), modules=len(modules), rejected_modules=len(rejected))
    if rejected:
        rejected_ids = [r["generated_test"] for r in rejected]
        TestExecution.objects.filter(generated_test_id__in=rejected_ids, attempt_number=attempt).update(
            status=TestExecution.Status.NOT_RUN, error_type=TestExecution.ErrorType.COLLECTION,
            error_origin=TestExecution.ErrorOrigin.INFRASTRUCTURE, result_details={"reason": "REJECTED_MODULE"})

    try:
        sandbox = SandboxSettings.from_settings()
        runner = runner or SandboxRunner(sandbox)
        docker_version = runner.ensure_available()
    except SandboxError as exc:
        return _fail(run_id, attempt, "SANDBOX_UNAVAILABLE", technical=exc.technical,
                     running_status=TestExecution.Status.NOT_RUN)
    except ValueError as exc:
        return _fail(run_id, attempt, "SANDBOX_UNAVAILABLE", technical=str(exc), running_status=TestExecution.Status.NOT_RUN)

    ws = None
    try:
        report = run.ast_results or {}
        settings_module = ((report.get("settings") or {}).get("settings_module") or "")
        project_root = report.get("project_root") or ""
        try:
            tree = read_project(run.project)
        except SourceError as exc:
            raise WorkspaceError("SOURCE_UNREADABLE", exc.__class__.__name__) from None
        from .generation import _agentpath  # noqa: F401 — depo kökünü sys.path'e ekler
        from agent.test_generation.rule_based import codegen
        from agent.test_generation.rule_based.runtime_support import __file__ as support_path
        fixtures = _fixture_names(run, tree)
        with open(support_path, encoding="utf-8") as fh:
            support_source = fh.read()
        ws = build_workspace(run_id=run.pk, project=run.project, project_root=project_root,
                             settings_module=settings_module, modules=modules, fixtures=fixtures,
                             support_source=support_source,
                             conftest_source=codegen.build_conftest(fixtures) + SANDBOX_HTTPS_CLIENT)
    except WorkspaceError as exc:
        return _fail(run_id, attempt, "WORKSPACE_ERROR", technical=f"{exc.code}: {exc.message}",
                     running_status=TestExecution.Status.NOT_RUN)
    except Exception as exc:  # noqa: BLE001
        log_event(logger, logging.ERROR, "sandbox.workspace_failed", "Sandbox çalışma alanı hazırlanamadı.",
                  analysis_run_id=run_id, attempt=attempt, exception_type=type(exc).__name__, exc_info=exc)
        return _fail(run_id, attempt, "WORKSPACE_ERROR", technical=type(exc).__name__,
                     running_status=TestExecution.Status.NOT_RUN)

    # H9-03 / #66: sandbox hazırlığı (Docker erişim denetimi + çalışma alanı), ms; perf_counter (sahte monotonic
    # saat kullanan zaman aşımı testlerinin dizisini tüketmez).
    prepare_ms = int((time.perf_counter() - prepare_started) * 1000)
    recorder = _Recorder(run_id=run_id, attempt=attempt, ids=dict(ws.nodeids))
    try:
        recorder._heartbeat(phase="RUNNING_TESTS", docker_server_version=docker_version,
                            limits=sandbox.limits.as_dict(), skipped_entries=len(ws.skipped_entries))
        result = runner.run(run_id=run_id, workspace_root=str(ws.root), settings_module=ws.settings_module,
                            expected=set(ws.nodeids), on_event=recorder.event, on_collected=recorder.collected)
        proto = result.protocol
        check_exit_consistency(proto, result.exit_code, killed=result.timed_out or result.output_truncated)
        check_exit_result_consistency(proto, result.exit_code, killed=result.timed_out or result.output_truncated)
        summary = {
            "exit_code": result.exit_code, "timed_out": result.timed_out, "oom_killed": result.oom_killed,
            "output_truncated": result.output_truncated, "wall_ms": result.wall_ms, "prepare_ms": prepare_ms,
            "violations": proto.violations[:20], "collect_errors": proto.collect_errors[:20],
            "unexpected_nodeids": proto.unexpected_collected[:20], "output_tail": result.output_tail[-15:],
            "evidence": result.evidence, "results": len(proto.finished),
            # Olay akışının bütünlük özeti (bkz. core/sandbox/protocol.py güven sınırı notu).
            "integrity": {"tamper_suspected": proto.tamper_suspected,
                          "authenticated_violations": proto.authenticated_violations,
                          "conflicted_tests": len(proto.conflicted)},
        }
        if result.timed_out:
            return _fail(run_id, attempt, "EXECUTION_TIMEOUT", running_status=TestExecution.Status.TIMEOUT,
                         extra=summary)
        if result.oom_killed:
            return _fail(run_id, attempt, "EXECUTION_ERROR", technical="OOM", error_type="OOM", extra=summary)
        if proto.collected is None:
            return _fail(run_id, attempt, "EXECUTION_COLLECTION_FAILED", running_status=TestExecution.Status.NOT_RUN,
                         technical="; ".join(e["summary"] for e in proto.collect_errors[:3]), extra=summary)
        if proto.violations and not proto.finished:
            return _fail(run_id, attempt, "EXECUTION_PROTOCOL", technical=",".join(proto.violations[:5]),
                         extra=summary)
        if proto.session_end is None or result.output_truncated:
            # Süreç yarıda bitti (çöküş/çıktı sınırı): tamamlananlar korunur, açık satırlar teknik hata olur.
            return _fail(run_id, attempt, "EXECUTION_ERROR", technical="session_end yok veya çıktı sınırı",
                         extra=summary)
        with transaction.atomic():
            run = AnalysisRun.objects.select_for_update().get(pk=run_id)
            if run.status != AnalysisRun.Status.EXECUTING:
                return {"skipped": True, "status": run.status}
            # Toplanmış ama sonuç olayı gelmemiş test kalmamalı; kaldıysa sonuç uydurulmaz → protokol hatası.
            _close_open(run, attempt, running_status=TestExecution.Status.ERROR, reason="NO_RESULT_EVENT",
                        error_type=TestExecution.ErrorType.PROTOCOL)
            _mark_conflicted(attempt, [recorder.ids[n] for n in proto.conflicted if n in recorder.ids])
            run.status = AnalysisRun.Status.SCANNING
            _save_meta(run, state="SCANNING", phase="SCANNING", **summary)
            run.save(update_fields=["status", "processing_metadata", "updated_at"])
        from .security_analysis import post_execution_scan
        security_started = time.perf_counter()
        security = post_execution_scan(run_id, attempt=attempt, runner=runner, workspace=ws,
                                       events_trusted=not proto.tamper_suspected)
        with transaction.atomic():
            run = AnalysisRun.objects.select_for_update().get(pk=run_id)
            if run.status != AnalysisRun.Status.SCANNING:
                return {"skipped": True, "status": run.status}
            run.status = AnalysisRun.Status.COMPLETED
            run.finished_at = timezone.now()
            _save_meta(run, state="COMPLETED", phase="DONE", outcome="COMPLETED", finished_at=run.finished_at.isoformat(),
                       security_ms=int((time.perf_counter() - security_started) * 1000))
            meta = dict(run.processing_metadata)
            sec = dict(meta.get("security") or {})
            sec.update(redact_data(security))
            meta["security"] = sec
            run.processing_metadata = meta
            run.save(update_fields=["status", "finished_at", "processing_metadata", "updated_at"])
        _log_execution_summary(run_id, attempt, result.wall_ms)
        return {"status": AnalysisRun.Status.COMPLETED, "results": len(proto.finished)}
    except Exception as exc:  # noqa: BLE001 — kontrollü FAILED, ham ayrıntı yalnızca maskelenmiş logda
        log_event(logger, logging.ERROR, "execution.error", "Beklenmeyen yürütme hatası.", analysis_run_id=run_id,
                  attempt=attempt, exception_type=type(exc).__name__, exc_info=exc)
        return _fail(run_id, attempt, "EXECUTION_ERROR", technical=type(exc).__name__)
    finally:
        if ws is not None:
            try:
                ws.cleanup()
                log_event(logger, logging.DEBUG, "sandbox.workspace.cleaned", "Çalışma alanı silindi.",
                          analysis_run_id=run_id, attempt=attempt)
            except Exception as exc:  # noqa: BLE001 — temizlik hatası sonucu değiştirmez ama izlenir
                log_event(logger, logging.ERROR, "sandbox.cleanup_failed", "Çalışma alanı silinemedi.",
                          analysis_run_id=run_id, attempt=attempt, exception_type=type(exc).__name__)
