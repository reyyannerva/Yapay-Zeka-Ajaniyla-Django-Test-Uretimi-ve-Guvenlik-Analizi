"""API viewset'leri — H4-04 / Issue #36, H6-01 / Issue #45.

Sahiplik H4-02 (#34) `OwnedQuerysetMixin` ile uygulanır: queryset kullanıcıya göre filtrelenir,
başkasının kaydı 404 döner. Analiz oluşturma (H6-01) QUEUED kaydı oluşturur ve test üretimini
Celery görevine gönderir; kuyruğa alınamazsa yanıltıcı başarı dönmez (FAILED + 503).
"""
import logging

from rest_framework import mixins, status, viewsets
from rest_framework.response import Response

from ..auth.permissions import OwnedQuerysetMixin
from ..models import AnalysisRun, ReferenceRequirement
from .serializers import (
    AnalysisRunCreateSerializer,
    AnalysisRunDetailSerializer,
    AnalysisRunListSerializer,
    ReferenceRequirementAPISerializer,
)

logger = logging.getLogger(__name__)


class AnalysisRunViewSet(OwnedQuerysetMixin, mixins.CreateModelMixin, mixins.ListModelMixin,
                         mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Analiz oluşturma (QUEUED), listeleme ve detay (ilerlemeyle). Güncelleme/silme kapsam dışıdır."""

    queryset = AnalysisRun.objects.all()

    def get_serializer_class(self):
        if self.action == "create":
            return AnalysisRunCreateSerializer
        if self.action == "retrieve":
            return AnalysisRunDetailSerializer
        return AnalysisRunListSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        run = serializer.save()

        # Test üretimini arka plan görevine gönder (eager modda senkron çalışır ve kayıt tamamlanır).
        from ..tasks import mark_run_failed, run_test_generation
        try:
            run_test_generation.delay(run.id)
        except Exception as exc:  # broker erişilemez: yanıltıcı başarı dönme (İST-14)
            logger.exception("AnalysisRun %s için görev kuyruğa alınamadı", run.id)
            mark_run_failed(run.id, "QUEUE_ERROR", str(exc))
            run.refresh_from_db()
            detail = AnalysisRunDetailSerializer(run, context=self.get_serializer_context())
            return Response(
                {"error_code": "QUEUE_ERROR",
                 "detail": "Test üretimi görevi kuyruğa alınamadı; lütfen daha sonra tekrar deneyin.",
                 "analysis_run": detail.data},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        run.refresh_from_db()
        detail = AnalysisRunDetailSerializer(run, context=self.get_serializer_context())
        return Response(detail.data, status=status.HTTP_201_CREATED)


class ReferenceRequirementViewSet(OwnedQuerysetMixin, viewsets.ModelViewSet):
    """Referans gereksinim JSON CRUD (GET/POST/PUT/PATCH/DELETE). Doğrulama #33 serializer'ında."""

    queryset = ReferenceRequirement.objects.all()
    serializer_class = ReferenceRequirementAPISerializer

    def perform_update(self, serializer):
        # Beklenen davranış değiştiğinde revizyon artırılır (model sözleşmesi).
        serializer.save(revision=serializer.instance.revision + 1)
