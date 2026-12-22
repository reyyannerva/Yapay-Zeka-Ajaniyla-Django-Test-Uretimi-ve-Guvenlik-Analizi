"""API viewset'leri — H4-04 / Issue #36, H6-01 / Issue #45.

Sahiplik H4-02 (#34) `OwnedQuerysetMixin` ile uygulanır: queryset kullanıcıya göre filtrelenir,
başkasının kaydı 404 döner. Analiz oluşturma (H6-01) QUEUED kaydı oluşturur ve test üretimini
Celery görevine gönderir; kuyruğa alınamazsa yanıltıcı başarı dönmez (FAILED + 503). İstek doğrulama,
409/503 durumları ve yarış koşulu koruması H6-02 / #46 kapsamındadır.
"""
import logging

from django.db import IntegrityError, transaction
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from ..auth.permissions import OwnedQuerysetMixin
from ..generation import policy
from ..models import AnalysisRun, GeneratedTest, Project, ReferenceRequirement, Report
from ..observability import log_event
from .errors import ERROR_CATALOG, ApiError
from .serializers import (
    AnalysisRunCreateSerializer,
    AnalysisRunDetailSerializer,
    AnalysisRunListSerializer,
    GeneratedTestDetailSerializer,
    GeneratedTestSerializer,
    ReferenceRequirementAPISerializer,
)

logger = logging.getLogger(__name__)


def int_query_param(request, name: str) -> int | None:
    """H7-05 (H703-D09): sayısal liste filtresi. Yoksa ``None``; geçersizse standart 400 ``validation_error``
    (önceden filtre ya hiç uygulanmıyordu ya da sayısal olmayan değer 500'e yol açabiliyordu)."""
    raw = request.query_params.get(name)
    if raw in (None, ""):
        return None
    try:
        value = int(raw)
    except (TypeError, ValueError):
        value = -1
    if value < 1:
        from rest_framework.exceptions import ValidationError
        raise ValidationError({name: ["Pozitif bir tamsayı olmalıdır."]})
    return value


def require_owned_filter(request, model, pk: int | None, owner_path: str) -> None:
    """H7-05 (H703-OWN-01): başka kullanıcıya ait ya da var olmayan kayıtla filtreleme 404 döner. Ayrıntı uçlarıyla
    aynı yalıtım kuralı uygulanır (önceden 200 + boş liste dönüyordu); iki durum ayırt edilemez."""
    if pk is None:
        return
    if not model.objects.filter(pk=pk, **{owner_path: request.user}).exists():
        from rest_framework.exceptions import NotFound
        raise NotFound()


class AnalysisRunViewSet(OwnedQuerysetMixin, mixins.CreateModelMixin, mixins.ListModelMixin,
                         mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Analiz oluşturma (QUEUED + test üretimi görevi), listeleme ve detay. Güncelleme/silme kapsam dışıdır.

    Oluşturma akışı (H6-01 + H6-02 / #46):

    1. İstek doğrulanır (serializer + politika). Geçersiz istekte kayıt veya görev oluşturulmaz (400).
    2. LLM yöntemi seçilmiş, sağlayıcı sunucuda yapılandırılmamış ve fallback kapalıysa 503
       ``llm_provider_unavailable`` (kayıt/görev yok). Fallback açıksa görevde kural tabanlıya düşülür.
    3. Proje satırı kilitlenerek (``SELECT … FOR UPDATE``) aktif analiz kontrol edilir ve kayıt oluşturulur;
       eş zamanlı ikinci istek 409 ``active_run_exists`` alır (veritabanı kısıtı ek güvencedir).
    4. Kayıt **commit edildikten sonra** görev yayınlanır; işçi commit edilmemiş veriyi okumaz.
       Yayınlanamazsa yanıltıcı başarı dönülmez: kayıt FAILED/``QUEUE_ERROR`` olur ve 503 döner.
    """

    queryset = AnalysisRun.objects.all()

    def get_queryset(self):
        qs = super().get_queryset()  # yalnızca sahibin kayıtları
        if self.action == "list":
            project_id = int_query_param(self.request, "project")  # H7-05 (H703-D09)
            require_owned_filter(self.request, Project, project_id, "owner")
            if project_id is not None:
                qs = qs.filter(project_id=project_id)
        return qs

    def get_serializer_class(self):
        if self.action == "create":
            return AnalysisRunCreateSerializer
        if self.action == "retrieve":
            return AnalysisRunDetailSerializer
        return AnalysisRunListSerializer

    def get_throttles(self):
        if self.action in ("create", "execute"):
            self.throttle_scope = "analysis_create"
            return [ScopedRateThrottle()]
        if self.action == "reports" and self.request.method == "POST":
            self.throttle_scope = "report_create"
            return [ScopedRateThrottle()]
        return super().get_throttles()

    @action(detail=True, methods=["get"], url_path="ast")
    def ast(self, request, pk=None):
        """H7-01 / #52: kaydedilmiş gerçek AST sonucu (H6-07). Sahiplik ``get_object`` ile (başkasınınki 404)."""
        from .presenters import ast_view

        return Response(ast_view(self.get_object()))

    @action(detail=True, methods=["post"], url_path="execute")
    def execute(self, request, pk=None):
        """H7-02 / #53: GENERATED analizin testlerini Docker sandbox'ında yürütmeyi başlatır (202).

        İstek gövdesi kullanılmaz: image, komut, mount, ortam değişkeni veya sınır API'den belirlenemez.
        Sandbox kapalı/erişilemezse 503 ``sandbox_unavailable`` (durum değişmez, sahte sonuç yok)."""
        from django.conf import settings

        from ..tasks import run_test_execution
        from ..test_execution import ExecutionNotAllowed, prepare_execution, revert_unqueued
        run = self.get_object()
        if request.data:
            raise ApiError("validation_error", "Bu uç nokta istek gövdesi kabul etmez.")
        with transaction.atomic():
            active = AnalysisRun.objects.filter(project_id=run.project_id, status__in=AnalysisRun.ACTIVE_STATUSES)
            self._expire_stale(active)
        try:
            run, attempt = prepare_execution(run.pk, sandbox_enabled=bool((settings.SANDBOX or {}).get("ENABLED")))
        except ExecutionNotAllowed as exc:
            raise ApiError(exc.code) from None
        except IntegrityError as exc:
            if "uq_analysis_runs_one_active_per_project" in str(exc):
                raise ApiError("active_run_exists") from None
            raise
        try:
            run_test_execution.delay(run.pk, attempt)
        except Exception as exc:  # noqa: BLE001
            run.refresh_from_db()
            if run.status in AnalysisRun.TERMINAL_STATUSES and run.status != AnalysisRun.Status.GENERATED:
                return self._accepted(run)  # eager modda görev kendi sonucunu kaydetti
            log_event(logger, logging.ERROR, "execution.enqueue_failed", "Yürütme görevi kuyruğa alınamadı.",
                      analysis_run_id=run.pk, attempt=attempt, exception_type=type(exc).__name__)
            revert_unqueued(run.pk, attempt)
            raise ApiError("queue_unavailable", "Test yürütme görevi kuyruğa alınamadı; lütfen daha sonra tekrar deneyin.") \
                from None
        run.refresh_from_db()
        return self._accepted(run)

    def _accepted(self, run):
        detail = AnalysisRunDetailSerializer(run, context=self.get_serializer_context())
        return Response(detail.data, status=status.HTTP_202_ACCEPTED)

    @action(detail=True, methods=["get"], url_path="executions")
    def executions(self, request, pk=None):
        """H7-02 / #53: yürütme satırları. ``?attempt=<n>`` (varsayılan: son deneme), ``?status=<DURUM>``."""
        from ..models import TestExecution
        from .serializers import TestExecutionListSerializer
        run = self.get_object()
        qs = TestExecution.objects.filter(generated_test__analysis_run=run).select_related("generated_test")
        attempt = request.query_params.get("attempt")
        if attempt in (None, "", "latest"):
            latest = qs.order_by("-attempt_number").values_list("attempt_number", flat=True).first()
            qs = qs.filter(attempt_number=latest or 0)
        elif attempt.isdigit() and 0 < int(attempt) < 10**6:
            qs = qs.filter(attempt_number=int(attempt))
        else:
            raise ApiError("validation_error", "attempt pozitif tam sayı veya 'latest' olmalı.")
        st = request.query_params.get("status")
        if st:
            if st not in TestExecution.Status.values:
                raise ApiError("validation_error", "Geçersiz yürütme durumu filtresi.")
            qs = qs.filter(status=st)
        qs = qs.order_by("generated_test__test_module", "generated_test__test_name")
        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(TestExecutionListSerializer(page, many=True).data)
        return Response(TestExecutionListSerializer(qs, many=True).data)

    @action(detail=True, methods=["get"], url_path="findings")
    def findings(self, request, pk=None):
        """H7-02 / #53: güvenlik bulguları. Filtreler: ``classification``, ``severity``, ``source``."""
        from ..models import SecurityFinding
        from .serializers import SecurityFindingSerializer
        run = self.get_object()
        qs = SecurityFinding.objects.filter(analysis_run=run)
        for param, choices in (("classification", SecurityFinding.Classification.values),
                               ("severity", SecurityFinding.Severity.values),
                               ("source", SecurityFinding.Source.values)):
            value = request.query_params.get(param)
            if value:
                if value not in choices:
                    raise ApiError("validation_error", f"Geçersiz {param} filtresi.")
                qs = qs.filter(**{param: value})
        from django.db.models import Case, IntegerField, Value, When
        rank = lambda field, order: Case(*[When(**{field: v}, then=Value(i)) for i, v in enumerate(order)],  # noqa: E731
                                         default=Value(99), output_field=IntegerField())
        qs = qs.order_by(rank("classification", ["VERIFIED", "POSSIBLE", "UNCERTAIN"]),
                         rank("severity", ["HIGH", "MEDIUM", "LOW", "UNKNOWN"]), "rule_id", "id")
        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(SecurityFindingSerializer(page, many=True).data)
        return Response(SecurityFindingSerializer(qs, many=True).data)

    @action(detail=True, methods=["get", "post"], url_path="reports")
    def reports(self, request, pk=None):
        """PDQ-REPORT (İST-09): analizin raporları. GET: liste (yeniden eskiye). POST: ``{format, sections}`` ile
        rapor oluşturur (201). Bölüm anahtarları arayüzle aynıdır; değerlendirme metrikleri yalnızca bağımsız
        etiketli değerlendirme verisi varsa seçilebilir. Tamamlanmamış analizin raporu PARTIAL'dır."""
        from ..models import Report
        from ..reporting.sections import ReportRequestError
        from ..reporting.service import create_report
        from .serializers import ReportCreateSerializer, ReportSerializer
        run = self.get_object()
        if request.method == "GET":
            qs = (Report.objects.filter(analysis_run=run).select_related("analysis_run__project")
                  .order_by("-created_at", "-id"))
            return Response(ReportSerializer(qs, many=True).data)
        body = ReportCreateSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            report = create_report(run, body.validated_data["format"], body.validated_data["sections"])
        except ReportRequestError as exc:
            raise ApiError(exc.code, exc.message) from None
        return Response(ReportSerializer(report).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"], url_path="generation-options")
    def generation_options(self, request):
        """H7-01 / #52: yöntem/sağlayıcı/model seçenekleri (sunucu izin listesi; anahtar/adres içermez)."""
        from .presenters import generation_options

        return Response(generation_options())

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if (data["method"] != AnalysisRun.Method.RULE_BASED and not data.get("fallback_enabled", True)
                and not policy.provider_ready(data["llm_provider"])):
            raise ApiError("llm_provider_unavailable",
                           f"{data['llm_provider']} sağlayıcısı sunucuda yapılandırılmamış ve fallback kapalı; "
                           "test üretimi başlatılamaz.")

        try:
            with transaction.atomic():
                Project.objects.select_for_update().get(pk=data["project"].pk)
                active = AnalysisRun.objects.filter(project=data["project"], status__in=AnalysisRun.ACTIVE_STATUSES)
                self._expire_stale(active)
                if active.exists():
                    raise ApiError("active_run_exists")
                run = serializer.save()
        except IntegrityError as exc:
            # Yalnızca tek-aktif-analiz kısıtı 409'dur (kilit dışı bir yoldan aynı anda oluşturulan kayıt).
            # Diğer kısıt ihlalleri doğrulama açığıdır; standart 500 olarak (maskelenmiş logla) raporlanır.
            if "uq_analysis_runs_one_active_per_project" in str(exc):
                raise ApiError("active_run_exists") from None
            raise

        return self._enqueue(run)

    @staticmethod
    def _expire_stale(active_qs) -> None:
        """Bayat aktif kaydı (hard time limit, worker çökmesi, kaybolan mesaj) TASK_LOST ile sonlandırır.

        Aksi hâlde "proje başına tek aktif analiz" kuralı projeyi kalıcı olarak 409'a kilitlerdi. Eşik
        ``ANALYSIS_STALE_AFTER_SECONDS`` (varsayılan: görev hard limit + 5 dk); bu sürede güncellenmeyen aktif
        kayıt işlenmiyor kabul edilir. Geç gelen bir işçi terminal kaydı zaten atlar."""
        from django.conf import settings
        from django.utils import timezone

        from ..tasks import mark_run_failed
        limit = timezone.now() - timezone.timedelta(seconds=settings.ANALYSIS_STALE_AFTER_SECONDS)
        for run_id in active_qs.filter(updated_at__lt=limit).values_list("id", flat=True):
            log_event(logger, logging.WARNING, "analysis.stale_expired",
                      "Bayat aktif analiz TASK_LOST ile sonlandırılıyor.", analysis_run_id=run_id,
                      stale_after_s=settings.ANALYSIS_STALE_AFTER_SECONDS)
            mark_run_failed(run_id, "TASK_LOST")

    def _enqueue(self, run):
        from ..tasks import mark_run_failed, run_test_generation
        try:
            result = run_test_generation.delay(run.id)
        except Exception as exc:  # noqa: BLE001 — broker/yayınlama hatası; ayrıntı yalnızca maskelenmiş logda
            run.refresh_from_db()
            if run.status == AnalysisRun.Status.FAILED and run.error_code and run.error_code != "QUEUE_ERROR":
                # Eager modda görev çalıştı ve kendi hatasını kaydetti: bu bir arka plan görev hatasıdır,
                # kuyruk hatası değildir. Kayıt izlenebilir durumdadır; istek başarıyla kabul edilmiştir.
                return self._created(run)
            log_event(logger, logging.ERROR, "analysis.enqueue_failed", "Üretim görevi kuyruğa alınamadı.",
                      analysis_run_id=run.id, exception_type=type(exc).__name__, exc_info=exc)
            mark_run_failed(run.id, "QUEUE_ERROR", ERROR_CATALOG["queue_unavailable"][1])
            run.refresh_from_db()
            detail = AnalysisRunDetailSerializer(run, context=self.get_serializer_context())
            raise ApiError("queue_unavailable",
                           extra={"error_code": "QUEUE_ERROR", "analysis_run": detail.data}) from None
        task_id = getattr(result, "id", None)
        if task_id:
            AnalysisRun.objects.filter(pk=run.pk, celery_task_id__isnull=True).update(celery_task_id=task_id)
        log_event(logger, logging.INFO, "analysis.started", "Analiz başlatıldı; üretim görevi kuyruğa alındı.",
                  analysis_run_id=run.pk, celery_task_id=task_id, project_id=run.project_id,
                  user_id=self.request.user.pk, method=run.method, llm_provider=run.llm_provider or None,
                  llm_model=run.llm_model or None, fallback_enabled=run.fallback_enabled)
        run.refresh_from_db()
        return self._created(run)

    def _created(self, run):
        detail = AnalysisRunDetailSerializer(run, context=self.get_serializer_context())
        return Response(detail.data, status=status.HTTP_201_CREATED)


class GeneratedTestViewSet(OwnedQuerysetMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                           viewsets.GenericViewSet):
    """Üretilen testlerin salt-okunur sorgulanması (H6-03 / #47). Sahiplik ``OwnedQuerysetMixin`` ile.

    Liste metadata'yı (ağır ``source_code`` hariç) döndürür; detay kaynak kodu, ilk üretim kodunu,
    doğrulama ayrıntısını ve yürütme denemelerini içerir. ``?analysis_run=<id>`` ve
    ``?validation_status=<VALID|INVALID_SYNTAX|REJECTED_POLICY|PENDING>`` ile filtrelenebilir.
    """

    queryset = (GeneratedTest.objects.all()
                .prefetch_related("executions")
                .order_by("analysis_run_id", "test_module", "test_name"))

    def get_serializer_class(self):
        return GeneratedTestDetailSerializer if self.action == "retrieve" else GeneratedTestSerializer

    def get_queryset(self):
        qs = super().get_queryset()  # OwnedQuerysetMixin: yalnızca sahibin kayıtları
        run_id = int_query_param(self.request, "analysis_run")
        if self.action == "list":
            require_owned_filter(self.request, AnalysisRun, run_id, "project__owner")
        if run_id is not None:
            qs = qs.filter(analysis_run_id=run_id)
        validation_status = self.request.query_params.get("validation_status")
        if validation_status:
            qs = qs.filter(validation_status=validation_status)
        return qs


class ReferenceRequirementViewSet(OwnedQuerysetMixin, viewsets.ModelViewSet):
    """Referans gereksinim JSON CRUD (GET/POST/PUT/PATCH/DELETE). Doğrulama #33 serializer'ında."""

    queryset = ReferenceRequirement.objects.all()
    serializer_class = ReferenceRequirementAPISerializer

    def get_queryset(self):
        qs = super().get_queryset()  # yalnızca sahibin kayıtları
        if self.action == "list":
            project_id = int_query_param(self.request, "project")  # H7-05 (H703-D09)
            require_owned_filter(self.request, Project, project_id, "owner")
            if project_id is not None:
                qs = qs.filter(project_id=project_id)
        return qs

    def perform_update(self, serializer):
        # Beklenen davranış değiştiğinde revizyon artırılır (model sözleşmesi).
        serializer.save(revision=serializer.instance.revision + 1)


class ReportViewSet(OwnedQuerysetMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.DestroyModelMixin,
                    viewsets.GenericViewSet):
    """PDQ-REPORT: kullanıcının raporları (liste, meta veri, indirme, silme). Başkasının raporu 404
    (``OwnedQuerysetMixin``). Liste yeniden eskiye sıralıdır ve ``?analysis_run=<id>`` ile süzülebilir.

    Silme kaydı ve dosyayı kaldırır (dosya işlem commit edildikten sonra silinir). Oluşturma analiz altındadır:
    ``POST /api/analysis-runs/{id}/reports/``."""

    queryset = Report.objects.select_related("analysis_run__project").order_by("-created_at", "-id")

    def get_queryset(self):
        qs = super().get_queryset()  # OwnedQuerysetMixin: yalnızca sahibin kayıtları
        if self.action == "list":
            run_id = int_query_param(self.request, "analysis_run")
            require_owned_filter(self.request, AnalysisRun, run_id, "project__owner")
            if run_id is not None:
                qs = qs.filter(analysis_run_id=run_id)
        return qs

    def get_serializer_class(self):
        from .serializers import ReportSerializer
        return ReportSerializer

    @action(detail=True, methods=["get"], url_path="download")
    def download(self, request, pk=None):
        from django.http import FileResponse

        from ..reporting.service import CONTENT_TYPES, download_name, storage
        report = self.get_object()
        try:
            handle = storage().open(report.file_path, "rb")
        except FileNotFoundError:
            logger.error("Rapor dosyası bulunamadı: rapor %s", report.pk)
            raise ApiError("not_found", "Rapor dosyası bulunamadı.") from None
        response = FileResponse(handle, as_attachment=True, filename=download_name(report),
                                content_type=CONTENT_TYPES[report.format])
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, no-store"
        return response
