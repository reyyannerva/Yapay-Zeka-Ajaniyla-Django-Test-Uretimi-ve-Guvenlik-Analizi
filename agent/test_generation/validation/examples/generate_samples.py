"""Örnek giriş-çıkış kayıtlarını GERÇEK çalıştırmayla üretir — H6-04 / Issue #48.

Çıktı uydurulmaz; her kayıt ``validate_generated_test`` çağrısının gerçek sonucudur.

Çalıştırma (depo kökünden):
    cd agent/test_generation/validation/examples
    ../../../../backend/bvenv/Scripts/python.exe generate_samples.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO_ROOT))

from agent.test_generation.validation.service import validate_generated_test  # noqa: E402

REQ_GET = {
    "requirement_code": "REQ-ART-LIST",
    "category": "ACCESS_RULE",
    "specification": {
        "endpoint": "/api/articles/",
        "method": "GET",
        "expected_status_by_role": {"anonymous": 401, "user": 200, "owner": 200, "admin": 200},
    },
}

VALID = (
    "import pytest\n"
    "from rest_framework.test import APIClient\n\n\n"
    "def test_list(api_client):\n"
    "    response = api_client.get('/api/articles/')\n"
    "    assert response.status_code == 401\n"
)
FENCED = "```python\n" + VALID + "```\n"
MISMATCH = VALID.replace("== 401", "== 500")
NO_TEST = "import pytest\n\n\ndef helper():\n    return 1\n"

CASES = [
    ("valid_with_reference", VALID, REQ_GET),
    ("repaired_markdown_fences", FENCED, None),
    ("invalid_reference_mismatch", MISMATCH, REQ_GET),
    ("invalid_missing_test_function", NO_TEST, None),
]


def main() -> None:
    records = []
    for name, code, reference in CASES:
        result = validate_generated_test(code, reference)
        records.append({
            "case": name,
            "input_code": code,
            "reference": reference,
            "result": result.to_metadata(),
        })
    out = Path(__file__).resolve().parent / "sample_results.json"
    out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(records)} örnek kayıt yazıldı: {out}")


if __name__ == "__main__":
    main()
