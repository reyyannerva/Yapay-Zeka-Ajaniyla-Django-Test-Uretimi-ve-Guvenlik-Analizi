"""API serializer'ları — H4-04 / Issue #36, H6-03 / Issue #47."""
from rest_framework import serializers

from ..generation import policy
from ..generation.inputs import find_reference_conflict_details, find_reference_conflicts
from ..models import (AnalysisRun, GeneratedTest, Project, ReferenceRequirement, Report, SecurityFinding,
                      TestExecution)
from ..progress import execution_progress
from ..serializers import ReferenceRequirementSerializer


class _OwnedProjectMixin:
    """`project` alanının queryset'ini istekteki kullanıcının projelerine indirger.

    Böylece başkasına ait / var olmayan proje kimliği, varlığı ifşa etmeden geçersiz pk (400) olur.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request is not None and "project" in self.fields:
            self.fields["project"].queryset = Project.objects.filter(owner=request.user)


# --- AnalysisRun ---
class AnalysisRunListSerializer(serializers.ModelSerializer):
    class Meta:
        model = AnalysisRun
        fields = [
            "id", "project", "status", "method", "llm_provider", "llm_model", "fallback_enabled",
            "celery_task_id", "coverage_percent", "error_code", "error_message",
            "created_at", "started_at", "finished_at", "updated_at",
        ]
        read_only_fields = fields


class AnalysisRunDetailSerializer(AnalysisRunListSerializer):
    progress = serializers.SerializerMethodField()
    # Üretilmiş test sayısı (TestExecution bazlı ilerlemeden ayrı; henüz çalıştırılmamış testleri de sayar).
    generated_test_count = serializers.SerializerMethodField()
    requirements_snapshot = serializers.JSONField(read_only=True)
    # H7-01 / #52: istenen/kullanılan yöntem-sağlayıcı-model ve fallback özeti (üretim çalışmadıysa null).
    generation = serializers.SerializerMethodField()
    # H7-02 / #53: yürütme durumu/ETA/izolasyon kanıtı ve güvenlik araç durumları (yoksa null).
    execution = serializers.SerializerMethodField()
    security = serializers.SerializerMethodField()

    class Meta(AnalysisRunListSerializer.Meta):
        fields = AnalysisRunListSerializer.Meta.fields + [
            "requirements_snapshot", "generated_test_count", "progress", "generation", "execution", "security",
        ]
        read_only_fields = fields

    def get_generated_test_count(self, obj) -> int:
        return GeneratedTest.objects.filter(analysis_run=obj).count()

    def get_generation(self, obj) -> dict | None:
        from .presenters import generation_summary

        return generation_summary(obj)

    def get_execution(self, obj) -> dict | None:
        from .presenters import execution_summary

        return execution_summary(obj)

    def get_security(self, obj) -> dict | None:
        from .presenters import security_summary

        return security_summary(obj)

    def get_progress(self, obj) -> dict:
        # Henüz yürütme kaydı yoksa percent None döner; yanıltıcı 0 ilerleme üretilmez.
        return execution_progress(obj).as_dict()


class AnalysisRunCreateSerializer(_OwnedProjectMixin, serializers.ModelSerializer):
    """Test üretimi başlatma isteği (H6-01 endpoint'i) — doğrulama H6-02 / #46.

    * Yalnızca tanımlı alanlar kabul edilir; ``owner``, ``status``, ``api_key``, ``base_url`` gibi alanlar
      sessizce yok sayılmaz, reddedilir (sahiplik/yapılandırma manipülasyonu).
    * Yöntem/sağlayıcı/model kuralları ``core.generation.policy`` ile uygulanır.
    * Proje kullanıcının olmalıdır (başkasınınki ``does_not_exist`` — varlık ifşa edilmez) ve arşivi
      reddedilmiş (INVALID) olmamalıdır; aktif referans kuralları çelişkisiz olmalıdır.
    * "Aktif analiz var" (409) ve yarış koşulu kontrolü, satır kilidiyle view'da yapılır.
    """

    WRITABLE = ("project", "method", "llm_provider", "llm_model", "fallback_enabled")

    class Meta:
        model = AnalysisRun
        fields = ["id", "project", "method", "llm_provider", "llm_model", "fallback_enabled", "status"]
        read_only_fields = ["id", "status"]
        extra_kwargs = {"llm_model": {"max_length": policy.MODEL_MAX_LENGTH}}
        # Koşullu tek-aktif-analiz kısıtından DRF'nin otomatik ürettiği benzersizlik doğrulayıcısı kapatılır:
        # o doğrulayıcı anlamsız bir 400 mesajı veriyordu ("H4-04 bilinen kusuru"). Kontrol view'da proje satırı
        # kilitlenerek yapılır ve 409 `active_run_exists` döner; veritabanı kısıtı son güvencedir.
        validators = []

    def to_internal_value(self, data):
        if isinstance(data, dict):
            unknown = sorted(k for k in data if k not in self.WRITABLE)
            if unknown:
                raise serializers.ValidationError(
                    {k: [serializers.ErrorDetail("Bu alan kabul edilmez.", code="unknown_field")] for k in unknown})
        return super().to_internal_value(data)

    def validate_project(self, project):
        if project.validation_status == Project.ValidationStatus.INVALID:
            raise serializers.ValidationError("Projenin arşivi doğrulamadan geçmedi; test üretimi başlatılamaz.",
                                              code="project_not_ready")
        return project

    def validate(self, attrs):
        method = attrs.get("method")
        # Boş metin "verilmedi" demektir; veritabanına "" yazılmaz (ck_analysis_runs_llm_settings).
        for key in ("llm_provider", "llm_model"):
            if attrs.get(key) == "":
                attrs[key] = None
        provider = attrs.get("llm_provider")
        model = attrs.get("llm_model")
        if method == AnalysisRun.Method.RULE_BASED:
            if provider or model:
                raise serializers.ValidationError(
                    {"llm_provider": "RULE_BASED yönteminde LLM sağlayıcı/model verilmez."},
                    code="method_provider_mismatch")
        else:
            if not provider or not model:
                raise serializers.ValidationError(
                    {"llm_model": "LLM yöntemlerinde llm_provider ve llm_model zorunludur."},
                    code="required")
            problem = policy.model_problem(provider, model)
            if problem:
                raise serializers.ValidationError({problem.field: problem.message}, code=problem.code)
            attrs["llm_model"] = policy.strip_prefix(provider, model)
        conflicts = find_reference_conflicts(list(
            attrs["project"].reference_requirements.filter(is_active=True)
            .values("requirement_code", "category", "specification", "is_active")))
        if conflicts:
            raise serializers.ValidationError({"project": conflicts}, code="reference_conflict")
        self._require_reference(attrs["project"])
        return attrs

    @staticmethod
    def _require_reference(project):
        """Erken ``REFERENCE_MISSING`` (Hafta 6 nihai denetimi): etkin ACCESS_RULE yoksa ve kaynak kontrollü
        ``sample_app`` değilse beklenen sonuç uydurulamaz; analiz kaydı/Celery işi oluşturulmadan 400 döner.
        Görevdeki aynı kontrol (``prepare_ast_input``) savunma katmanı olarak kalır."""
        from ..generation.ast_input import may_use_benchmark_reference

        has_rule = project.reference_requirements.filter(is_active=True, category="ACCESS_RULE").exists()
        if not has_rule and not may_use_benchmark_reference(project):
            raise serializers.ValidationError(
                {"project": [serializers.ErrorDetail(
                    "Projenin etkin erişim kuralı (ACCESS_RULE) referansı yok; beklenen sonuç uydurulmadan test "
                    "üretilemez. Önce referans gereksinimlerini yükleyin.", code="reference_missing")]},
                code="reference_missing")

    def create(self, validated_data):
        project = validated_data["project"]
        # Aktif referans gereksinimlerin anlık görüntüsü; her analiz kendi referans kümesini taşır.
        snapshot = ReferenceRequirementSerializer(
            project.reference_requirements.filter(is_active=True), many=True
        ).data
        return AnalysisRun.objects.create(
            status=AnalysisRun.Status.QUEUED, requirements_snapshot=snapshot, **validated_data
        )


# --- GeneratedTest (H6-03 / #47 sorgulama) ---
class TestExecutionSummarySerializer(serializers.ModelSerializer):
    """Tek yürütme denemesinin güvenli özeti (serbest metinler kayıt sırasında maskelenmiştir)."""

    class Meta:
        model = TestExecution
        fields = ["id", "attempt_number", "status", "observed_status", "started_at", "finished_at",
                  "duration_ms", "error_type", "error_origin", "error_summary"]
        read_only_fields = fields


class TestExecutionListSerializer(serializers.ModelSerializer):
    """H7-02 / #53: çalıştırmanın yürütme satırları (test kimliğiyle). Tam log/çıktı dönmez."""
    __test__ = False
    generated_test = serializers.IntegerField(source="generated_test_id", read_only=True)
    test_module = serializers.CharField(source="generated_test.test_module", read_only=True)
    test_name = serializers.CharField(source="generated_test.test_name", read_only=True)
    requirement_code = serializers.CharField(source="generated_test.requirement_code", read_only=True)
    is_security_test = serializers.BooleanField(source="generated_test.is_security_test", read_only=True)
    skip_reason = serializers.SerializerMethodField()
    pytest_outcome = serializers.SerializerMethodField()

    class Meta:
        model = TestExecution
        fields = ["id", "generated_test", "test_module", "test_name", "requirement_code", "is_security_test",
                  "attempt_number", "status", "observed_status", "started_at", "finished_at", "duration_ms",
                  "error_type", "error_origin", "error_summary", "skip_reason", "pytest_outcome"]
        read_only_fields = fields

    def get_skip_reason(self, obj) -> str | None:
        return (obj.result_details or {}).get("skip_reason") or None

    def get_pytest_outcome(self, obj) -> str | None:
        return (obj.result_details or {}).get("pytest_outcome") or None


class SecurityFindingSerializer(serializers.ModelSerializer):
    """H7-02 / #53: güvenlik bulgusu. Sınıf (VERIFIED/POSSIBLE/UNCERTAIN), önem ve güven ayrı alanlardır."""
    recommendation = serializers.SerializerMethodField()
    evidence = serializers.SerializerMethodField()
    sources = serializers.SerializerMethodField()

    class Meta:
        model = SecurityFinding
        fields = ["id", "analysis_run", "source", "sources", "rule_id", "severity", "confidence", "classification",
                  "owasp_category", "title", "description", "file_path", "line_number", "evidence_excerpt",
                  "evidence", "recommendation_key", "recommendation", "endpoint", "test_execution", "created_at"]
        read_only_fields = fields

    def get_recommendation(self, obj) -> str | None:
        from ..security_analysis import RECOMMENDATIONS
        return RECOMMENDATIONS.get(obj.recommendation_key or "")

    def get_evidence(self, obj) -> list[dict]:
        return list((obj.details or {}).get("evidence") or [])[:20]

    def get_sources(self, obj) -> list[str]:
        return list((obj.details or {}).get("sources") or [obj.source])


class GeneratedTestSerializer(serializers.ModelSerializer):
    """Üretilen test listesi: üretim/doğrulama metadata'sı (ağır ``source_code`` hariç)."""

    http_method = serializers.SerializerMethodField()
    has_original_source = serializers.SerializerMethodField()
    latest_execution_status = serializers.SerializerMethodField()

    class Meta:
        model = GeneratedTest
        fields = ["id", "analysis_run", "test_module", "test_name", "generation_method", "requirement_code",
                  "role", "expected_status", "is_security_test", "http_method", "validation_status",
                  "repair_count", "has_original_source", "latest_execution_status", "created_at", "updated_at"]
        read_only_fields = fields

    def get_http_method(self, obj) -> str | None:
        return (obj.generation_metadata or {}).get("http_method")

    def get_has_original_source(self, obj) -> bool:
        return bool(obj.original_source_code)

    def get_latest_execution_status(self, obj) -> str | None:
        # En yüksek deneme numaralı yürütmenin durumu; yürütme yoksa None (yanıltıcı sonuç üretilmez).
        ex = max(obj.executions.all(), key=lambda e: e.attempt_number, default=None)
        return ex.status if ex else None


class GeneratedTestDetailSerializer(GeneratedTestSerializer):
    """Tek test detayı: kaynak kod, ilk üretim kodu, doğrulama ayrıntısı ve yürütme denemeleri."""

    executions = TestExecutionSummarySerializer(many=True, read_only=True)

    class Meta(GeneratedTestSerializer.Meta):
        fields = GeneratedTestSerializer.Meta.fields + [
            "source_code", "original_source_code", "code_sha256", "validation_errors",
            "generation_metadata", "executions",
        ]
        read_only_fields = fields


# --- Report (PDQ-REPORT, İST-09) ---

class ReportSerializer(serializers.ModelSerializer):
    """Rapor meta verisi. Sunucu dosya yolu dönmez; dosya yalnızca indirme ucundan verilir."""

    project = serializers.IntegerField(source="analysis_run.project_id", read_only=True)
    project_name = serializers.CharField(source="analysis_run.project.name", read_only=True)
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = Report
        fields = ["id", "analysis_run", "project", "project_name", "format", "scope", "sections", "file_size_bytes",
                  "created_at", "download_url"]
        read_only_fields = fields

    def get_download_url(self, obj) -> str:
        return f"/api/reports/{obj.pk}/download/"


class ReportCreateSerializer(serializers.Serializer):
    format = serializers.ChoiceField(choices=["PDF", "JSON"])
    sections = serializers.ListField(child=serializers.CharField(max_length=40), min_length=1, max_length=10)


# --- ReferenceRequirement ---
class ReferenceRequirementAPISerializer(_OwnedProjectMixin, ReferenceRequirementSerializer):
    """#33'ün doğrulamasını (kategori/spesifikasyon/HTTP metodu) miras alır; projeyi sahibe sınırlar.

    H6-02 / #46: aynı projedeki aktif ACCESS_RULE kurallarıyla çelişen (aynı uç nokta + metot + rol için
    farklı beklenen durum) veya birebir tekrarlanan kural reddedilir."""

    def validate(self, attrs):
        attrs = super().validate(attrs)
        instance = self.instance
        category = attrs.get("category", getattr(instance, "category", None))
        is_active = attrs.get("is_active", getattr(instance, "is_active", True))
        project = attrs.get("project", getattr(instance, "project", None))
        if category != "ACCESS_RULE" or not is_active or project is None:
            return attrs
        others = ReferenceRequirement.objects.filter(project=project, is_active=True, category="ACCESS_RULE")
        if instance is not None:
            others = others.exclude(pk=instance.pk)
        candidate = {"requirement_code": attrs.get("requirement_code", getattr(instance, "requirement_code", "")),
                     "category": category, "is_active": True,
                     "specification": attrs.get("specification", getattr(instance, "specification", {}))}
        conflicts = [c["message"] for c in find_reference_conflict_details(
            [candidate, *others.values("requirement_code", "category", "specification", "is_active")])
            if candidate["requirement_code"] in c["codes"]]
        if conflicts:
            raise serializers.ValidationError({"specification": conflicts}, code="reference_conflict")
        return attrs
