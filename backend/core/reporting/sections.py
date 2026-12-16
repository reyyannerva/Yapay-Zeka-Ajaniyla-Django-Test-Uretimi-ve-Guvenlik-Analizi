"""Rapor bölümleri ve içerik toplayıcı — deploy öncesi kalite çalışması (PDQ-REPORT, İST-09).

Bölüm anahtarları arayüzdeki seçimle birebir aynıdır (``frontend/src/lib/report-sections.ts``) ve
``Report.sections``'a kanonik sırayla yazılır. İçerik, API'nin aynı kayıtlar için döndürdüğü serializer'lardan
türetilir; böylece rapor ile ekran aynı veriyi gösterir (ayrı, tutarsız bir hesap yoktur).

Bilimsel dürüstlük kuralları:
* Değerlendirme metrikleri (Precision/Recall/F1, mutasyon skoru) yalnızca analize ait bağımsız altın etiketli
  değerlendirme verisi varsa üretilebilir. Ürün analizleri bu veriyi taşımadığından ``EVALUATION_METRICS`` seçimi
  açık bir hatayla reddedilir; etiketsiz projede metrik uydurulmaz.
* Ürün ölçütleri (ilk geçişte çalıştırılabilirlik, uç nokta kapsamı, token, gecikme) yalnızca kayıtlı veriden
  hesaplanır; veri yoksa değer ``None`` olur ve PDF'te "ölçülmedi" yazılır.
* Sunucu yolları, görev kimlikleri ve ham yürütme çıktıları rapora girmez; serbest metinler kayıt sırasında
  maskelenmiştir.
"""
from __future__ import annotations

from collections import Counter

from django.db.models import Avg, Count, Sum
from django.utils import timezone

SCHEMA_VERSION = "testkalkan_report_v1"

SECTION_TITLES: dict[str, str] = {
    "ANALYSIS_SUMMARY": "Analiz özeti",
    "GENERATED_TESTS": "Üretilen testler",
    "EXECUTION_RESULTS": "Test yürütme sonuçları",
    "SECURITY_FINDINGS": "Güvenlik bulguları",
    "EVALUATION_METRICS": "Değerlendirme metrikleri",
}
SECTION_KEYS: tuple[str, ...] = tuple(SECTION_TITLES)

#: Rapor hazırlanabilen analiz durumları (arayüzdeki ``canPrepareReport`` ile aynı).
REPORTABLE_STATUSES = frozenset({"COMPLETED", "GENERATED", "FAILED", "CANCELLED"})

#: JSON raporda test kaynak kodu bu uzunlukta kesilir (kesildiği açıkça işaretlenir).
MAX_SOURCE_CHARS = 20_000

LIMITATIONS = (
    "Sonuçlar yalnızca yüklenen projenin statik olarak çözümlenebilen uç noktalarını ve bağımsız referans "
    "gereksinimlerini kapsar; dinamik olarak oluşturulan rotalar kapsam dışında kalabilir.",
    "Güvenlik bulgularının sınıfı (Doğrulanmış / Olası / Belirsiz) kanıt düzeyini gösterir; Olası ve Belirsiz bulgular "
    "elle doğrulanmalıdır.",
    "Testler yalıtılmış Docker sandbox'ında, ağ erişimi olmadan yürütülür; üretim ortamı davranışı farklı olabilir.",
    "Bu raporda altın etiketli değerlendirme metrikleri (Precision, Recall, F1) yer almaz: ürün analizlerinde bağımsız "
    "etiket verisi bulunmaz.",
)


class ReportRequestError(ValueError):
    """Bölüm seçimi veya analiz durumu rapora uygun değil (API'de 400/409'a çevrilir)."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def has_evaluation(run) -> bool:
    """Analize bağlı bağımsız altın etiketli değerlendirme verisi var mı? Ürün analizlerinde yoktur."""
    return False


def normalize_sections(raw, run) -> list[str]:
    """Seçimi doğrular, tekilleştirir ve kanonik sıraya koyar."""
    if not isinstance(raw, list) or not raw:
        raise ReportRequestError("validation_error", "Rapora en az bir bölüm ekleyin.")
    if not all(isinstance(s, str) for s in raw):
        raise ReportRequestError("validation_error", "Bölüm anahtarları metin olmalıdır.")
    unknown = sorted(set(raw) - set(SECTION_KEYS))
    if unknown:
        raise ReportRequestError("validation_error", "Bilinmeyen rapor bölümü: " + ", ".join(unknown))
    if "EVALUATION_METRICS" in raw and not has_evaluation(run):
        raise ReportRequestError(
            "validation_error",
            'Bu analiz için değerlendirme verisi yok; "Değerlendirme metrikleri" bölümü eklenemez.')
    return [k for k in SECTION_KEYS if k in raw]


def scope_for(run) -> str:
    return "FULL" if run.status == "COMPLETED" else "PARTIAL"


def _latest_executions(run) -> dict[int, object]:
    from ..models import TestExecution
    latest: dict[int, object] = {}
    qs = (TestExecution.objects.filter(generated_test__analysis_run=run).select_related("generated_test")
          .order_by("generated_test_id", "attempt_number"))
    for ex in qs:
        latest[ex.generated_test_id] = ex
    return latest


def product_metrics(run, tests, latest) -> dict:
    """Kayıtlı veriden ürün ölçütleri. Paydası olmayan oran ``None`` (uydurulmaz)."""
    from ..models import LlmCall
    total = len(tests)
    meaningful = sum(1 for t in tests if t.repair_count == 0 and getattr(latest.get(t.pk), "status", None)
                     in ("PASS", "FAIL"))
    endpoints_total = run.endpoints.count()
    covered = {t.endpoint_id for t in tests if t.endpoint_id
               and getattr(latest.get(t.pk), "status", None) in ("PASS", "FAIL")}
    calls = LlmCall.objects.filter(analysis_run=run)
    agg = calls.aggregate(prompt=Sum("prompt_tokens"), completion=Sum("completion_tokens"),
                          latency=Avg("latency_ms"), n=Count("id"))
    return {
        "generated_tests": total,
        "executed_tests": sum(1 for t in tests if t.pk in latest),
        "first_pass_executable": {"count": meaningful, "of": total,
                                  "ratio": round(meaningful / total, 4) if total else None,
                                  "definition": "Düzeltmesiz ve yürütmede PASS ya da FAIL (anlamlı sonuç) veren test / "
                                                "üretilen test"},
        "endpoint_coverage": {"covered": len(covered), "of": endpoints_total,
                              "ratio": round(len(covered) / endpoints_total, 4) if endpoints_total else None,
                              "definition": "En az bir testi PASS/FAIL ile yürütülen keşfedilmiş uç nokta / keşfedilen "
                                            "uç nokta (testi uç noktaya bağlı olanlar)"},
        "llm_calls": agg["n"] or 0,
        "llm_calls_by_status": dict(Counter(calls.values_list("status", flat=True))),
        "prompt_tokens": agg["prompt"], "completion_tokens": agg["completion"],
        "mean_llm_latency_ms": round(agg["latency"], 1) if agg["latency"] is not None else None,
    }


def collect(run, sections: list[str]) -> dict:
    """Seçilen bölümlerle rapor belgesi (JSON'a hazır sözlük)."""
    from ..api.serializers import (
        AnalysisRunDetailSerializer,
        GeneratedTestSerializer,
        SecurityFindingSerializer,
        TestExecutionListSerializer,
    )
    from ..models import GeneratedTest, SecurityFinding

    tests = list(GeneratedTest.objects.filter(analysis_run=run).prefetch_related("executions")
                 .order_by("test_module", "test_name", "id"))
    latest = _latest_executions(run)
    doc: dict = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": timezone.now().isoformat(),
        "scope": scope_for(run),
        "sections": list(sections),
        "project": {"id": run.project_id, "name": run.project.name},
        "analysis": {"id": run.pk, "status": run.status, "method": run.method,
                     "created_at": run.created_at.isoformat() if run.created_at else None,
                     "finished_at": run.finished_at.isoformat() if run.finished_at else None},
        "limitations": list(LIMITATIONS),
    }
    if "ANALYSIS_SUMMARY" in sections:
        detail = dict(AnalysisRunDetailSerializer(run).data)
        detail.pop("celery_task_id", None)       # iç görev kimliği rapora girmez
        detail.pop("requirements_snapshot", None)  # referans girdisi kullanıcının yüklediği veridir; özet sayısı yeter
        detail["reference_requirement_count"] = len(run.requirements_snapshot or [])
        doc["summary"] = {"analysis": detail, "metrics": product_metrics(run, tests, latest)}
    if "GENERATED_TESTS" in sections:
        rows = []
        for t in tests:
            row = dict(GeneratedTestSerializer(t).data)
            code = t.source_code or ""
            row["source_code"] = code[:MAX_SOURCE_CHARS]
            row["source_truncated"] = len(code) > MAX_SOURCE_CHARS
            row["validation_errors"] = t.validation_errors
            rows.append(row)
        doc["tests"] = rows
    if "EXECUTION_RESULTS" in sections:
        executions = sorted(latest.values(), key=lambda e: (e.generated_test.test_module, e.generated_test.test_name))
        doc["executions"] = [dict(TestExecutionListSerializer(e).data) for e in executions]
        doc["execution_counts"] = dict(Counter(e.status for e in executions))
    if "SECURITY_FINDINGS" in sections:
        cls_rank = {"VERIFIED": 0, "POSSIBLE": 1, "UNCERTAIN": 2}
        sev_rank = {"HIGH": 0, "MEDIUM": 1, "LOW": 2, "UNKNOWN": 3}
        findings = sorted(SecurityFinding.objects.filter(analysis_run=run),
                          key=lambda f: (cls_rank.get(f.classification, 9), sev_rank.get(f.severity, 9), f.rule_id, f.pk))
        doc["findings"] = [dict(SecurityFindingSerializer(f).data) for f in findings]
        doc["finding_counts"] = {
            "by_classification": dict(Counter(f["classification"] for f in doc["findings"])),
            "by_severity": dict(Counter(f["severity"] for f in doc["findings"])),
        }
    return doc
