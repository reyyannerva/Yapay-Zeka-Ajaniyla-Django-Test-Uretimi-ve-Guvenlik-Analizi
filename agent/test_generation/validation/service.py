"""Ortak doğrulama servisi (orkestrasyon) — H6-04 / Issue #48.

Akış: sözdizim → (geçerse) yapı + referans uyumu → yalnızca izin verilen teknik hata varsa ≤1
deterministik düzeltme → kontrolleri tekrar → sonucu ve yürütmeye-uygunluğu gerekçesiyle sonlandır.
İkinci düzeltme denemesi yapılmaz. H6-01 (#45) bu servisi çağırır; doğrulama/düzeltme #45'te
yeniden geliştirilmez. DB'ye yazmaz."""
from __future__ import annotations

from .policy import POLICY_VERSION, check_policy
from .contracts import (
    BLOCKING_ISSUE_TYPES,
    REPAIRABLE_ISSUE_TYPES,
    AlignmentStatus,
    IssueType,
    ReferenceAlignment,
    ValidationIssue,
    ValidationOutcome,
    ValidationResult,
)
from .reference import check_reference_alignment
from .names import check_names
from .repair import repair
from .structure import check_module_name, check_structure, collect_structure_info
from .syntax import check_syntax


def _evaluate(
    code: str, reference: dict | None, module_name: str | None, test_name: str | None = None,
    reference_filtering: bool = True, actor_check_blocking: bool = False,
) -> tuple[list[ValidationIssue], ReferenceAlignment | None, dict | None]:
    """Tek bir kod metnini statik olarak değerlendirir (düzeltme yapmaz)."""
    issues = check_syntax(code)
    alignment: ReferenceAlignment | None = None
    if issues:
        return issues, alignment, None  # sözdizimi bozuksa yapı/referans AST'i güvenilmez
    issues += check_structure(code)
    issues += check_module_name(module_name)
    issues += check_policy(code)
    issues += check_names(code)
    structure_info = collect_structure_info(code)
    alignment = check_reference_alignment(code, reference, focus_function=test_name,
                                          actor_check_blocking=actor_check_blocking)
    if reference_filtering and alignment and alignment.status_consistency == AlignmentStatus.MISMATCH:
        issues.append(ValidationIssue(
            IssueType.REFERENCE_MISMATCH,
            "Üretilen test bağımsız referans gereksinimiyle açıkça çelişiyor: " + "; ".join(alignment.details),
        ))
    return issues, alignment, structure_info


def _classify(
    issues: list[ValidationIssue],
    alignment: ReferenceAlignment | None,
    repair_applied: bool,
    reference_filtering: bool = True,
) -> tuple[ValidationOutcome, bool, list[str], str]:
    """(outcome, execution_ready, unverifiable_conditions, reason)."""
    blocking = [i for i in issues if i.type in BLOCKING_ISSUE_TYPES]
    if blocking:
        reason = "Engelleyici hata(lar): " + "; ".join(f"{i.type.value}" for i in blocking)
        return ValidationOutcome.INVALID, False, [], reason

    unverifiable: list[str] = []
    if reference_filtering and alignment and alignment.status_consistency == AlignmentStatus.PARTIAL:
        unverifiable.extend(alignment.details or ["Referans uyumu statik olarak kesinleşmedi."])

    if unverifiable:
        reason = "Engelleyici hata yok ancak referans uyumu statik olarak kesinleşmedi (otomatik başarılı sayılmaz)."
        return ValidationOutcome.UNVERIFIABLE, True, unverifiable, reason
    if repair_applied:
        return ValidationOutcome.REPAIRED, True, [], "Teknik biçim hatası bir kez düzeltildi; kontroller geçti."
    return ValidationOutcome.VALID, True, [], "Statik kontroller geçti; referans uyumu kesin ya da uygulanmıyor."


def validate_generated_test(
    code: str, reference: dict | None = None, module_name: str | None = None,
    test_name: str | None = None, reference_filtering: bool = True, actor_check_blocking: bool = False,
) -> ValidationResult:
    """Üretilen Pytest kodunu doğrular ve gerekirse en fazla bir kez düzeltir.

    ``module_name`` verilirse ``test_*.py`` dosya adı kuralı da denetlenir. ``test_name`` verilirse (çok
    testli modüllerde) referans uyumu yalnızca o test fonksiyonunun kapsamında değerlendirilir.

    ``reference_filtering=False`` (F-005, bilimsel doğrudan LLM karşılaştırması): referans uyumu hesaplanıp KAYDEDİLİR
    ama adayı elemek veya "doğrulanamadı" yapmak için KULLANILMAZ. Sözdizimi, yapı ve güvenlik politikası her zaman
    uygulanır."""
    issues, alignment, structure_info = _evaluate(code, reference, module_name, test_name, reference_filtering,
                                                   actor_check_blocking)
    first_outcome, _ready, _unv, _reason = _classify(issues, alignment, repair_applied=False,
                                                     reference_filtering=reference_filtering)

    repair_applied = False
    repair_count = 0
    repair_reason = ""
    repaired_code: str | None = None

    # Yalnızca izin verilen teknik hata varsa TEK düzeltme denemesi.
    if any(i.type in REPAIRABLE_ISSUE_TYPES for i in issues):
        attempt = repair(code)
        if attempt is not None:
            repaired_code, repair_reason = attempt
            repair_applied = True
            repair_count = 1
            # Düzeltilmiş kodu yeniden değerlendir — ikinci düzeltme YOK.
            issues, alignment, structure_info = _evaluate(repaired_code, reference, module_name, test_name,
                                                         reference_filtering, actor_check_blocking)

    outcome, execution_ready, unverifiable, reason = _classify(issues, alignment, repair_applied, reference_filtering)

    return ValidationResult(
        outcome=outcome,
        execution_ready=execution_ready,
        reason=reason,
        issues=issues,
        first_pass_outcome=first_outcome,
        repair_applied=repair_applied,
        repair_count=repair_count,
        repair_reason=repair_reason,
        repaired_code=repaired_code,
        reference_alignment=alignment,
        unverifiable_conditions=unverifiable,
        structure_info=structure_info,
        reference_filtering=reference_filtering,
        policy_version=POLICY_VERSION,
    )
