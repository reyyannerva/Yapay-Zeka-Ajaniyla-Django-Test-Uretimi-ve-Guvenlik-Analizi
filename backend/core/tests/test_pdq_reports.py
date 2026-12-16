"""Rapor API'si (PDF/JSON, seçilebilir bölümler) — deploy öncesi kalite çalışması (PDQ-REPORT, İST-09).

PDF içeriği gerçek metin çıkarımıyla (pypdf) doğrulanır: Türkçe karakterler, yalnızca seçilen bölümler, gerçek
kayıt verisi. Dosyalar her testte geçici bir köke yazılır.
"""
from __future__ import annotations

import io
import json
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from core.models import Report, SecurityFinding

from .conftest import at, make_endpoint, make_execution, make_project, make_run, make_test, sha

pytestmark = pytest.mark.django_db(transaction=True)

ALL = ["ANALYSIS_SUMMARY", "GENERATED_TESTS", "EXECUTION_RESULTS", "SECURITY_FINDINGS"]


@pytest.fixture(autouse=True)
def _report_root(settings, tmp_path):
    settings.REPORT_STORAGE_ROOT = tmp_path / "reports"
    settings.REPORT_LIMITS = {"max_reports_per_run": 20, "max_file_bytes": 25 * 1024 * 1024}
    return settings.REPORT_STORAGE_ROOT


def _client(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user=user)
    return c


@pytest.fixture
def owner():
    return get_user_model().objects.create_user(username="rapor_sahibi", password="Gizli-Parola-123")


@pytest.fixture
def full_run(owner):
    """Gerçek kayıt zinciri: proje → analiz (COMPLETED) → uç nokta → testler → yürütmeler → bulgu."""
    project = make_project(owner, name="Sipariş Yönetimi Şçğıİöü")
    run = make_run(project, status="COMPLETED", started_at=at(0), finished_at=at(60))
    ep = make_endpoint(run, path="/api/siparisler/1/", http_method="PATCH")
    passed = make_test(run, test_name="test_sahip_gunceller", requirement_code="SIP-01-OWNER", role="owner",
                       expected_status=200, endpoint=ep, validation_status="VALID",
                       source_code="def test_sahip_gunceller(api_client):\n    assert 1 == 1  # çalışır\n")
    failed = make_test(run, test_name="test_baskasi_guncelleyemez", requirement_code="SIP-01-USER", role="user",
                       expected_status=403, endpoint=ep, is_security_test=True, validation_status="VALID",
                       source_code="def test_baskasi_guncelleyemez(api_client):\n" + "    x = 1\n" * 120)
    make_execution(passed, status="PASS", observed_status=200, started_at=at(1), finished_at=at(2), duration_ms=40)
    ex = make_execution(failed, status="FAIL", observed_status=200, started_at=at(2), finished_at=at(3),
                        duration_ms=55, error_summary="assert 200 == 403")
    SecurityFinding.objects.create(
        analysis_run=run, endpoint=ep, test_execution=ex, source="AUTH_TEST", rule_id="AUTHZ_OBJECT_ACCESS",
        severity="HIGH", classification="VERIFIED", owasp_category="API1:2023", confidence="HIGH",
        title="Başka kullanıcının siparişi güncellenebiliyor", fingerprint=sha("bola"),
        evidence_excerpt="PATCH /api/siparisler/1/ → 200 (beklenen 403)")
    return run


def _create(client, run, fmt="PDF", sections=None):
    return client.post(f"/api/analysis-runs/{run.pk}/reports/", {"format": fmt, "sections": sections or ALL},
                       format="json")


def _download(client, report_id) -> bytes:
    resp = client.get(f"/api/reports/{report_id}/download/")
    assert resp.status_code == 200, resp.content[:300]
    return b"".join(resp.streaming_content)


def _pdf_text(data: bytes) -> str:
    from pypdf import PdfReader
    return "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(data)).pages)


# ---------------------------------------------------------------- oluşturma + içerik

def test_pdf_report_contains_selected_sections_with_turkish_text(owner, full_run):
    c = _client(owner)
    resp = _create(c, full_run)
    assert resp.status_code == 201, resp.json()
    body = resp.json()
    assert body["format"] == "PDF" and body["scope"] == "FULL" and body["sections"] == ALL
    assert "file_path" not in body and body["download_url"] == f"/api/reports/{body['id']}/download/"
    data = _download(c, body["id"])
    assert data.startswith(b"%PDF") and len(data) == body["file_size_bytes"]
    text = _pdf_text(data)
    for expected in ("TestKalkan Analiz Raporu", "Sipariş Yönetimi Şçğıİöü", "İçindekiler", "Analiz özeti",
                     "Üretilen testler", "Test yürütme sonuçları", "Güvenlik bulguları",
                     "Başka kullanıcının siparişi güncellenebiliyor", "Doğrulanmış", "API1:2023",
                     "test_baskasi_guncelleyemez", "Kapsam ve sınırlılıklar", "Sayfa 2"):
        assert expected in text, expected
    assert "kısaltıldı" in text                        # 120 satırlık kod PDF'te kısaltılır


def test_only_selected_sections_are_rendered(owner, full_run):
    c = _client(owner)
    body = _create(c, full_run, sections=["SECURITY_FINDINGS"]).json()
    text = _pdf_text(_download(c, body["id"]))
    assert "Güvenlik bulguları" in text and "Başka kullanıcının siparişi" in text
    assert "Üretilen testler" not in text and "Test yürütme sonuçları" not in text and "Ürün ölçütleri" not in text


def test_json_report_matches_database_records(owner, full_run):
    c = _client(owner)
    body = _create(c, full_run, fmt="JSON", sections=["GENERATED_TESTS", "ANALYSIS_SUMMARY"]).json()
    doc = json.loads(_download(c, body["id"]).decode("utf-8"))
    assert doc["schema_version"] == "testkalkan_report_v1"
    assert doc["sections"] == ["ANALYSIS_SUMMARY", "GENERATED_TESTS"]      # kanonik sıra
    assert doc["project"]["name"] == "Sipariş Yönetimi Şçğıİöü"
    assert {t["test_name"] for t in doc["tests"]} == {"test_sahip_gunceller", "test_baskasi_guncelleyemez"}
    m = doc["summary"]["metrics"]
    assert m["generated_tests"] == 2 and m["executed_tests"] == 2
    assert m["first_pass_executable"] == {**m["first_pass_executable"], "count": 2, "of": 2, "ratio": 1.0}
    assert m["endpoint_coverage"]["covered"] == 1 and m["endpoint_coverage"]["of"] == 1
    assert m["llm_calls"] == 0 and m["mean_llm_latency_ms"] is None             # LLM yok: uydurulmaz
    assert "findings" not in doc and "executions" not in doc
    assert "celery_task_id" not in doc["summary"]["analysis"]
    assert "sample_app" not in json.dumps(doc)                                   # sunucu yolu sızmaz


def test_incomplete_run_report_is_partial(owner):
    run = make_run(make_project(owner), status="FAILED", error_code="SANDBOX_ERROR", started_at=at(0),
                   finished_at=at(5))
    body = _create(_client(owner), run, fmt="JSON", sections=["ANALYSIS_SUMMARY"]).json()
    assert body["scope"] == "PARTIAL"


@pytest.mark.parametrize("status", ["QUEUED", "ANALYZING", "GENERATING", "EXECUTING"])
def test_active_run_cannot_be_reported(owner, status):
    run = make_run(make_project(owner), status=status, started_at=None if status == "QUEUED" else at(0))
    resp = _create(_client(owner), run)
    assert resp.status_code == 409 and resp.json()["code"] == "report_not_ready"
    assert Report.objects.count() == 0


# ---------------------------------------------------------------- doğrulama

@pytest.mark.parametrize("payload,fragment", [
    ({"format": "PDF", "sections": []}, "sections"),
    ({"format": "DOCX", "sections": ["ANALYSIS_SUMMARY"]}, "format"),
    ({"format": "PDF", "sections": ["ANALYSIS_SUMMARY", "BILINMEYEN"]}, "Bilinmeyen rapor bölümü"),
    ({"format": "PDF", "sections": ["EVALUATION_METRICS"]}, "değerlendirme verisi yok"),
    ({"format": "PDF"}, "sections"),
])
def test_invalid_requests_are_rejected_without_files(owner, full_run, _report_root, payload, fragment):
    resp = _client(owner).post(f"/api/analysis-runs/{full_run.pk}/reports/", payload, format="json")
    assert resp.status_code == 400
    assert fragment in json.dumps(resp.json(), ensure_ascii=False)
    assert Report.objects.count() == 0 and not any(Path(_report_root).rglob("*.*"))


# ---------------------------------------------------------------- izolasyon

def test_other_user_cannot_list_create_read_download_or_delete(owner, full_run):
    c = _client(owner)
    rid = _create(c, full_run).json()["id"]
    intruder = _client(get_user_model().objects.create_user(username="baskasi", password="Gizli-Parola-123"))
    assert intruder.get(f"/api/analysis-runs/{full_run.pk}/reports/").status_code == 404
    assert _create(intruder, full_run).status_code == 404
    for path in (f"/api/reports/{rid}/", f"/api/reports/{rid}/download/"):
        assert intruder.get(path).status_code == 404
    assert intruder.delete(f"/api/reports/{rid}/").status_code == 404
    assert intruder.get(f"/api/reports/?analysis_run={full_run.pk}").status_code == 404
    assert intruder.get("/api/reports/").json() == []
    assert Report.objects.filter(pk=rid).exists()


def test_anonymous_is_rejected(full_run):
    assert APIClient().get(f"/api/analysis-runs/{full_run.pk}/reports/").status_code == 401
    assert APIClient().get("/api/reports/").status_code == 401


# ---------------------------------------------------------------- saklama, silme, sınırlar

def test_list_is_newest_first(owner, full_run):
    c = _client(owner)
    first = _create(c, full_run, fmt="JSON", sections=["ANALYSIS_SUMMARY"]).json()["id"]
    second = _create(c, full_run, fmt="PDF", sections=["SECURITY_FINDINGS"]).json()["id"]
    ids = [r["id"] for r in c.get(f"/api/analysis-runs/{full_run.pk}/reports/").json()]
    assert ids == [second, first]


def test_global_list_spans_runs_with_project_name_and_filter(owner, full_run, django_assert_max_num_queries):
    c = _client(owner)
    first = _create(c, full_run, fmt="JSON", sections=["ANALYSIS_SUMMARY"]).json()["id"]
    other_run = make_run(full_run.project, status="GENERATED", started_at=at(100), finished_at=at(160))
    second = _create(c, other_run, fmt="PDF", sections=["ANALYSIS_SUMMARY"]).json()["id"]
    with django_assert_max_num_queries(3):  # sahiplik + liste; satır başına ek sorgu (N+1) yok
        rows = c.get("/api/reports/").json()
    assert [r["id"] for r in rows] == [second, first]
    assert rows[0]["project_name"] == "Sipariş Yönetimi Şçğıİöü"
    assert rows[0]["project"] == full_run.project_id and rows[0]["analysis_run"] == other_run.pk
    assert rows[0]["scope"] == "PARTIAL" and rows[1]["scope"] == "FULL"
    assert "file_path" not in rows[0]
    assert [r["id"] for r in c.get(f"/api/reports/?analysis_run={full_run.pk}").json()] == [first]
    assert c.get("/api/reports/?analysis_run=999999").status_code == 404


def test_delete_removes_record_and_file(owner, full_run, _report_root):
    c = _client(owner)
    rid = _create(c, full_run).json()["id"]
    path = Path(_report_root) / Report.objects.get(pk=rid).file_path
    assert path.exists()
    assert c.delete(f"/api/reports/{rid}/").status_code == 204
    assert not Report.objects.filter(pk=rid).exists() and not path.exists()


def test_deleting_project_removes_report_files(owner, full_run, _report_root):
    c = _client(owner)
    _create(c, full_run)
    _create(c, full_run, fmt="JSON")
    files = [Path(_report_root) / r.file_path for r in Report.objects.all()]
    assert all(f.exists() for f in files)
    full_run.project.delete()
    assert not any(f.exists() for f in files)


def test_report_count_limit(owner, full_run, settings):
    settings.REPORT_LIMITS = {**settings.REPORT_LIMITS, "max_reports_per_run": 2}
    c = _client(owner)
    assert _create(c, full_run, fmt="JSON").status_code == 201
    assert _create(c, full_run, fmt="JSON").status_code == 201
    resp = _create(c, full_run, fmt="JSON")
    assert resp.status_code == 409 and resp.json()["code"] == "report_limit_reached"


def test_report_size_limit_leaves_no_file(owner, full_run, settings, _report_root):
    settings.REPORT_LIMITS = {**settings.REPORT_LIMITS, "max_file_bytes": 1024}
    resp = _create(_client(owner), full_run)
    assert resp.status_code == 413 and resp.json()["code"] == "report_too_large"
    assert Report.objects.count() == 0 and not any(Path(_report_root).rglob("*.*"))


def test_missing_file_download_is_404_not_500(owner, full_run, _report_root):
    c = _client(owner)
    rid = _create(c, full_run, fmt="JSON").json()["id"]
    (Path(_report_root) / Report.objects.get(pk=rid).file_path).unlink()
    assert c.get(f"/api/reports/{rid}/download/").status_code == 404


def test_download_headers(owner, full_run):
    c = _client(owner)
    rid = _create(c, full_run).json()["id"]
    resp = c.get(f"/api/reports/{rid}/download/")
    assert resp["Content-Type"] == "application/pdf"
    assert resp["Content-Disposition"] == f'attachment; filename="testkalkan-analiz-{full_run.pk}-rapor-{rid}.pdf"'
    assert resp["Cache-Control"] == "private, no-store" and resp["X-Content-Type-Options"] == "nosniff"
    b"".join(resp.streaming_content)


def test_large_run_report_renders(owner):
    """Büyük sonuç kümesi: 300 test + yürütme; PDF üretimi tamamlanır ve sınır içinde kalır."""
    run = make_run(make_project(owner), status="COMPLETED", started_at=at(0), finished_at=at(9))
    for i in range(300):
        t = make_test(run, test_name=f"test_buyuk_{i}", validation_status="VALID",
                      source_code=f"def test_buyuk_{i}(api_client):\n    assert {i} == {i}\n")
        make_execution(t, status="PASS", observed_status=200, started_at=at(1), finished_at=at(2), duration_ms=10)
    c = _client(owner)
    body = _create(c, run).json()
    assert body["file_size_bytes"] < 25 * 1024 * 1024
    text = _pdf_text(_download(c, body["id"]))
    assert "test_buyuk_299" in text and "Toplam 300 test" in text
