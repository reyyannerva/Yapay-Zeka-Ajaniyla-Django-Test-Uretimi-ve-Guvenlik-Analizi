"""Örnek üretim çıktısı kayıtlarını GERÇEK koşudan üretir — H6-01 / Issue #45.

Kontrollü fixture üzerinde kural tabanlı üretimi çalıştırır (DB/ağ gerektirmez), servisin gerçek
çıktısını ve bir örnek testin #48 doğrulama + ``GeneratedTest`` alan eşlemesini kaydeder. Çıktı
uydurulmaz. Örnek API istek/yanıt şekli için README'ye bakın.

Çalıştırma (backend/ içinde):
    bvenv/Scripts/python.exe -m core.generation.examples.generate_samples
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()

from core.generation.contracts import GenerationEngine, GenerationMethod  # noqa: E402
from core.generation.service import generate_tests  # noqa: E402

# Örnek API istek gövdesi (kural tabanlı).
SAMPLE_REQUEST = {
    "method": "POST",
    "path": "/api/analysis-runs/",
    "body": {"project": 1, "method": "RULE_BASED", "fallback_enabled": True},
}


def _artifact_record(a) -> dict:
    vr = a.validation
    source = (vr.repaired_code if (vr and vr.repair_applied) else None) or a.source_code
    sha = hashlib.sha256(source.encode("utf-8")).hexdigest()
    return {
        "generated_test_fields": {
            "test_module": a.test_module,
            "test_name": a.test_name,
            "generation_method": a.engine.value,
            "requirement_code": a.requirement_code,
            "role": a.role,
            "expected_status": a.expected_status,
            "is_security_test": a.is_security_test,
            "code_sha256": sha,
            "validation_status": vr.outcome.value if vr else None,
            "repair_count": vr.repair_count if vr else 0,
        },
        "validation_metadata": vr.to_metadata() if vr else None,
        "source_code_excerpt": source[:400],
    }


def main() -> None:
    result = generate_tests(method=GenerationMethod.RULE_BASED)
    valid = [a for a in result.artifacts if getattr(a.validation, "execution_ready", False)]
    sample = valid[0] if valid else (result.artifacts[0] if result.artifacts else None)

    out = {
        "note": "Gerçek kural tabanlı koşu (kontrollü fixture). Üretim tamamlanınca AnalysisRun durumu "
                "GENERATED olur (gerçek yürütme yapılmaz).",
        "api_request_example": SAMPLE_REQUEST,
        "service_result_summary": result.summary_metadata(),
        "generated_total": len(result.artifacts),
        "execution_ready_total": len(valid),
        "http_methods_covered": sorted({a.http_method for a in result.artifacts}),
        "sample_generated_test": _artifact_record(sample) if sample else None,
    }
    dest = Path(__file__).resolve().parent / "sample_generation.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Yazıldı: {dest} · üretilen={out['generated_total']} · yürütmeye uygun={out['execution_ready_total']}")


if __name__ == "__main__":
    main()
