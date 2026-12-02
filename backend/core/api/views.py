"""API viewset'leri — H4-04 / Issue #36, H6-01 / Issue #45.

Sahiplik H4-02 (#34) `OwnedQuerysetMixin` ile uygulanır: queryset kullanıcıya göre filtrelenir,
başkasının kaydı 404 döner. Analiz oluşturma (H6-01) QUEUED kaydı oluşturur ve test üretimini
Celery görevine gönderir; kuyruğa alınamazsa yanıltıcı başarı dönmez (FAILED + 503). İstek doğrulama,
409/503 durumları ve yarış koşulu koruması H6-02 / #46 kapsamındadır.
"""
import logging

from django.db import IntegrityError, transaction
from rest_framework import mixins, status, viewsets
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from ..auth.permissions import OwnedQuerysetMixin
from ..generation import policy
from ..models import AnalysisRun, Project, ReferenceRequirement
from .errors import ERROR_CATALOG, ApiError
from .serializers import (
    AnalysisRunCreateSerializer,
    AnalysisRunDetailSerializer,
    AnalysisRunListSerializer,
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
                if active.exists():
                    raise ApiError("active_run_exists")
                run = serializer.save()
        except IntegrityError:
            # Kilit dışı bir yoldan aynı anda oluşturulan kayıt: tek-aktif-analiz kısıtı (uq_analysis_runs_…)
            raise ApiError("active_run_exists") from None

        return self._enqueue(run)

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


class ReferenceRequirementViewSet(OwnedQuerysetMixin, viewsets.ModelViewSet):
    """Referans gereksinim JSON CRUD (GET/POST/PUT/PATCH/DELETE). Doğrulama #33 serializer'ında."""

    queryset = ReferenceRequirement.objects.all()
    serializer_class = ReferenceRequirementAPISerializer

    def perform_update(self, serializer):
        # Beklenen davranış değiştiğinde revizyon artırılır (model sözleşmesi).
        serializer.save(revision=serializer.instance.revision + 1)
