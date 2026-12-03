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
from ..models import AnalysisRun, GeneratedTest, Project, ReferenceRequirement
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

    def get_serializer_class(self):
        if self.action == "create":
            return AnalysisRunCreateSerializer
        if self.action == "retrieve":
            return AnalysisRunDetailSerializer
        return AnalysisRunListSerializer

    def get_throttles(self):
        if self.action == "create":
            self.throttle_scope = "analysis_create"
            return [ScopedRateThrottle()]
        return super().get_throttles()

    @action(detail=True, methods=["get"], url_path="ast")
    def ast(self, request, pk=None):
        """H7-01 / #52: kaydedilmiş gerçek AST sonucu (H6-07). Sahiplik ``get_object`` ile (başkasınınki 404)."""
        from .presenters import ast_view

        return Response(ast_view(self.get_object()))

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
            logger.warning("AnalysisRun %s bayat (güncellenmiyor); TASK_LOST ile sonlandırılıyor.", run_id)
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
            logger.error("AnalysisRun %s için görev kuyruğa alınamadı (%s)", run.id, type(exc).__name__,
                         exc_info=exc)
            mark_run_failed(run.id, "QUEUE_ERROR", ERROR_CATALOG["queue_unavailable"][1])
            run.refresh_from_db()
            detail = AnalysisRunDetailSerializer(run, context=self.get_serializer_context())
            raise ApiError("queue_unavailable",
                           extra={"error_code": "QUEUE_ERROR", "analysis_run": detail.data}) from None
        task_id = getattr(result, "id", None)
        if task_id:
            AnalysisRun.objects.filter(pk=run.pk, celery_task_id__isnull=True).update(celery_task_id=task_id)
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
        run_id = self.request.query_params.get("analysis_run")
        if run_id:
            qs = qs.filter(analysis_run_id=run_id)
        validation_status = self.request.query_params.get("validation_status")
        if validation_status:
            qs = qs.filter(validation_status=validation_status)
        return qs


class ReferenceRequirementViewSet(OwnedQuerysetMixin, viewsets.ModelViewSet):
    """Referans gereksinim JSON CRUD (GET/POST/PUT/PATCH/DELETE). Doğrulama #33 serializer'ında."""

    queryset = ReferenceRequirement.objects.all()
    serializer_class = ReferenceRequirementAPISerializer

    def perform_update(self, serializer):
        # Beklenen davranış değiştiğinde revizyon artırılır (model sözleşmesi).
        serializer.save(revision=serializer.instance.revision + 1)
