"""Doğrulama sonuç sözleşmesi — H6-04 / Issue #48.

Bellek içi veri yapıları; DB'ye yazılmaz. ``ValidationResult.to_metadata()`` çıktısı #47 (H6-03)
``GeneratedTest`` alanlarına (validation_status, validation_errors, repair_count, generation_metadata)
eşlenebilir — eşleme #45/#47'nin işidir.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class ValidationOutcome(str, Enum):
    """Genel doğrulama sonucu."""

    VALID = "VALID"               # statik kontrollerden geçti, referans uyumu kesin (ya da referans yok)
    INVALID = "INVALID"           # engelleyici hata (yürütmeye aktarılmaz)
    REPAIRED = "REPAIRED"         # teknik hata ≤1 düzeltmeyle giderildi, sonra geçerli
    UNVERIFIABLE = "UNVERIFIABLE" # engelleyici hata yok ama referans uyumu statik olarak kesinleşmedi


class IssueType(str, Enum):
    """Geçersiz üretim sınıfları (engelleyici)."""

    EMPTY_OUTPUT = "EMPTY_OUTPUT"
    BROKEN_OUTPUT_FORMAT = "BROKEN_OUTPUT_FORMAT"
    SYNTAX_ERROR = "SYNTAX_ERROR"
    MISSING_TEST_FUNCTION = "MISSING_TEST_FUNCTION"
    STRUCTURAL_ERROR = "STRUCTURAL_ERROR"
    REFERENCE_MISMATCH = "REFERENCE_MISMATCH"
    SECURITY_POLICY = "SECURITY_POLICY"   # F-004: üretilen kod güvenlik politikası ihlali (düzeltilmez)
    UNDEFINED_NAME = "UNDEFINED_NAME"     # F-024: hiçbir yerde bağlanmayan ad (yürütmede NameError)


class AlignmentStatus(str, Enum):
    """Referans gereksinim uyumunun statik kesinlik düzeyi."""

    CERTAIN = "certain"            # beklenen davranışla tutarlı
    PARTIAL = "partial"           # kısmen/çalışma zamanında doğrulanabilir (otomatik başarılı sayılmaz)
    MISMATCH = "mismatch"         # açık çelişki (engelleyici)
    NOT_APPLICABLE = "not_applicable"


# Yürütmeye aktarımı engelleyen hata türleri.
BLOCKING_ISSUE_TYPES = frozenset({
    IssueType.EMPTY_OUTPUT,
    IssueType.BROKEN_OUTPUT_FORMAT,
    IssueType.SYNTAX_ERROR,
    IssueType.MISSING_TEST_FUNCTION,
    IssueType.STRUCTURAL_ERROR,
    IssueType.REFERENCE_MISMATCH,
    IssueType.SECURITY_POLICY,
    IssueType.UNDEFINED_NAME,
})

# Yalnızca bu teknik hatalar için otomatik düzeltme denenir.
REPAIRABLE_ISSUE_TYPES = frozenset({
    IssueType.BROKEN_OUTPUT_FORMAT,
    IssueType.SYNTAX_ERROR,
    IssueType.UNDEFINED_NAME,  # yalnızca sabit eşlemedeki importlar eklenir (names.KNOWN_IMPORTS)
})


@dataclass(frozen=True)
class ValidationIssue:
    type: IssueType
    message: str
    location: str | None = None

    def as_dict(self) -> dict:
        return {"type": self.type.value, "message": self.message, "location": self.location}


@dataclass
class ReferenceAlignment:
    requirement_code: str | None = None
    expected_method: str | None = None
    endpoint_match: bool | None = None
    method_match: bool | None = None
    status_consistency: AlignmentStatus = AlignmentStatus.NOT_APPLICABLE
    details: list[str] = field(default_factory=list)
    # Kimliği doğrulanmış tek rollü referansta testin o aktörü kurup kurmadığı (True/False); anonim rol, çok
    # rollü referans veya modül dışı (bilinmeyen) fixture yüzünden karar verilemiyorsa None.
    actor_match: bool | None = None

    def as_dict(self) -> dict:
        return {
            "requirement_code": self.requirement_code,
            "expected_method": self.expected_method,
            "endpoint_match": self.endpoint_match,
            "method_match": self.method_match,
            "status_consistency": self.status_consistency.value,
            "details": list(self.details),
            "actor_match": self.actor_match,
        }


@dataclass
class ValidationResult:
    outcome: ValidationOutcome
    execution_ready: bool
    reason: str
    issues: list[ValidationIssue] = field(default_factory=list)
    first_pass_outcome: ValidationOutcome | None = None
    repair_applied: bool = False
    repair_count: int = 0
    repair_reason: str = ""
    repaired_code: str | None = None
    reference_alignment: ReferenceAlignment | None = None
    unverifiable_conditions: list[str] = field(default_factory=list)
    structure_info: dict | None = None
    reference_filtering: bool = True
    policy_version: str | None = None

    def to_metadata(self) -> dict:
        """#47 (H6-03) kaydına eşlenebilir güvenli özet (sır/hassas bilgi içermez)."""
        return {
            "outcome": self.outcome.value,
            "execution_ready": self.execution_ready,
            "reason": self.reason,
            "issues": [i.as_dict() for i in self.issues],
            "first_pass_outcome": self.first_pass_outcome.value if self.first_pass_outcome else None,
            "repair_applied": self.repair_applied,
            "repair_count": self.repair_count,
            "repair_reason": self.repair_reason,
            "reference_alignment": self.reference_alignment.as_dict() if self.reference_alignment else None,
            "unverifiable_conditions": list(self.unverifiable_conditions),
            "structure_info": self.structure_info,
            "reference_filtering": self.reference_filtering,
            "policy_version": self.policy_version,
        }
