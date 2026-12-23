"""Ortak üretim servisi veri sözleşmesi — H6-01 / Issue #45.

Saf dataclass'lar; Django/DB bağımlılığı yoktur. ``GeneratedArtifact`` tek bir üretilen testi ve onun
#48 doğrulama sonucunu taşır; ``GenerationServiceResult`` seçilen/kullanılan yöntemi, sağlayıcıyı,
fallback bilgisini ve üretilen testleri taşır. Bu nesneler ``core.tasks`` tarafından ``GeneratedTest``
satırlarına eşlenir.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class GenerationMethod(str, Enum):
    """AnalysisMethod ile aynı değerler (RULE_BASED/DIRECT_LLM/HYBRID)."""

    RULE_BASED = "RULE_BASED"
    DIRECT_LLM = "DIRECT_LLM"
    HYBRID = "HYBRID"


# Tek bir testin hangi motorla üretildiği (GeneratedTest.GenerationMethod ile uyumlu).
class GenerationEngine(str, Enum):
    RULE_BASED = "RULE_BASED"
    LLM = "LLM"


@dataclass
class GeneratedArtifact:
    """Üretilen tek test + #48 doğrulama sonucu (bellek içi)."""

    test_module: str
    test_name: str
    http_method: str
    source_code: str
    engine: GenerationEngine
    requirement_code: str = ""
    role: str = ""
    expected_status: int | None = None
    is_security_test: bool = False
    endpoint_id: str | None = None
    endpoint_path: str = ""
    # agent.test_generation.validation.contracts.ValidationResult (tür bağımlılığı yaratmamak için Any).
    validation: object | None = None
    # H7-05 (H703-D08): hibrit politikada yerine kural tabanlı test konan LLM adayının özeti (geçmiş korunur).
    hybrid_replaced: dict | None = None
    # Faz II: pytest_v5_scaffold'da model yalnızca assert satırı döndürdü ve satır iskelete yerleştirildi.
    scaffold_rendered: bool = False
    # F-033: planlayıcının aktör–kaynak ilişkisi (kaynak_sahibi, sahip_olmayan, yonetici, ...); bilinmiyorsa None.
    actor_relation: str | None = None


@dataclass
class GenerationServiceResult:
    """Bir üretim çalıştırmasının tüm sonucu."""

    method_requested: GenerationMethod
    method_used: GenerationMethod
    provider_used: str | None = None
    model_used: str | None = None
    fallback_applied: bool = False
    fallback_reason: str = ""
    artifacts: list[GeneratedArtifact] = field(default_factory=list)
    diagnostics: list[str] = field(default_factory=list)
    # Sır içermeyen LLM çağrı özetleri (model, token, gecikme).
    llm_calls: list[dict] = field(default_factory=list)
    # H6-02 / #46: LLM yolu başarısızsa sınıflandırılmış hata türü (LLMProviderError.kind); fallback
    # uygulandıysa da dolu kalır. Boşsa LLM yolu hatasız tamamlanmıştır (veya kullanılmamıştır).
    error_kind: str = ""
    # H8-03 / #60: sağlayıcı çağrı hatasından önce yapılan toplam deneme (0 = sağlayıcı çağrı hatası yok).
    llm_error_attempts: int = 0
    # H6-02 / #46: üretim girdisi doğrulama özeti (endpoint özeti kaynağı/metot sayıları; sır içermez).
    inputs: dict = field(default_factory=dict)
    # F-005: yöntemin bilimsel tanımı (istem sürümü, LLM atfı, referans filtresi, güvenlik politikası).
    protocol: dict = field(default_factory=dict)
    # H9-03 / #66: statik doğrulama + teknik düzeltmeye harcanan toplam süre (ms, ondalıklı birikir; monotonik saat,
    # LLM çağrısı hariç). Okuyan taraf tamsayıya yuvarlar.
    validation_ms: float = 0.0

    @property
    def failed(self) -> bool:
        """LLM yolu başarısız oldu ve fallback uygulanmadı (üretim başarısız sayılmalı)."""
        return bool(self.error_kind) and not self.fallback_applied

    def summary_metadata(self) -> dict:
        """AnalysisRun.processing_metadata'ya yazılabilir güvenli özet (sır içermez)."""
        return {
            "method_requested": self.method_requested.value,
            "method_used": self.method_used.value,
            "provider_used": self.provider_used,
            "model_used": self.model_used,
            "fallback_applied": self.fallback_applied,
            "fallback_reason": self.fallback_reason,
            "error_kind": self.error_kind,
            "llm_error_attempts": self.llm_error_attempts,
            "inputs": dict(self.inputs),
            "generated_count": len(self.artifacts),
            "diagnostics": list(self.diagnostics),
            "llm_calls": list(self.llm_calls),
            "protocol": dict(self.protocol),
        }
