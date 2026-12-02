"""Üretilen Pytest kodu için ortak doğrulama ve sınırlı düzeltme modülü — H6-04 / Issue #48.

Saf-statik: hedef proje import/çalıştırma yok, LLM çağrısı yok, DB yazma yok. Girdi olarak üretilen
test kodu + bağımsız referans gereksinim JSON'u alır; yürütmeye-uygunluk kararını gerekçesiyle üretir.

Genel giriş noktaları paket kök modüllerinden içe aktarılır (örn.
``from agent.test_generation.validation.service import validate_generated_test``).
"""
from .contracts import (
    AlignmentStatus,
    IssueType,
    ReferenceAlignment,
    ValidationIssue,
    ValidationOutcome,
    ValidationResult,
)
from .service import validate_generated_test

__all__ = [
    "AlignmentStatus",
    "IssueType",
    "ReferenceAlignment",
    "ValidationIssue",
    "ValidationOutcome",
    "ValidationResult",
    "validate_generated_test",
]
