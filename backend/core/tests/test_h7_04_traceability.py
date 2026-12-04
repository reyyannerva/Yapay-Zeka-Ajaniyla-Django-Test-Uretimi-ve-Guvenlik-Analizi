"""H7-04 (Issue #55) — ister izlenebilirlik matrisinin otomatik doğrulanması.

Veritabanı veya ağ gerektirmez. Kanonik CSV'ler ``docs/integration/h7-04/`` altındadır; kurallar
``docs/integration/h7-04/scripts/h7_04_matrix.py`` içinde tanımlıdır.
"""
from __future__ import annotations

import copy
import importlib.util
from fractions import Fraction
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "docs/integration/h7-04/scripts/h7_04_matrix.py"


@pytest.fixture(scope="module")
def m():
    spec = importlib.util.spec_from_file_location("h7_04_matrix", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def data(m):
    return m.load()


def test_matrix_is_valid_and_rendered_outputs_are_up_to_date(m, data):
    assert m.validate(data) == []
    assert m.stale(data) == []


def test_exactly_sixteen_main_requirements_and_ten_supplementary_groups(m, data):
    assert [r["ister_id"] for r in data["main"]] == [f"İST-{i:02d}" for i in range(1, 17)]
    assert [r["ek_id"] for r in data["ek"]] == [f"EK-{i:02d}" for i in range(1, 11)]


def test_main_distribution_uses_denominator_sixteen_and_sums_to_hundred(m, data):
    d = m.distribution(data["main"])
    assert d["payda"] == 16 and sum(d["sayilar"].values()) == 16
    assert sum(Fraction(c * 100, 16) for c in d["sayilar"].values()) == 100
    # Ek gruplar ana paydaya katılmaz.
    assert m.distribution(data["ek"])["payda"] == 10


def test_partial_requirement_is_never_counted_as_completed(m, data):
    bad = copy.deepcopy(data)
    bad["main"][4]["kalan_eksiklikler"] = "—"  # İST-05 KISMEN TAMAMLANDI, eksiklik kaydı kaldırıldı
    assert any("eksiklik kaydı yok" in e for e in m.validate(bad))


def test_fabricated_team_review_is_rejected(m, data):
    bad = copy.deepcopy(data)
    bad["review"] = {"durum": "TAMAMLANDI", "inceleyenler": ["mervecaloglu"], "kanit_baglantilari": []}
    assert any("inceleme bağlantıları" in e for e in m.validate(bad))


def test_unknown_evidence_reference_is_rejected(m, data):
    bad = copy.deepcopy(data)
    bad["main"][0]["dogrulama_kanitlari"] = "K-999"
    assert any("K-999" in e for e in m.validate(bad))


def test_supplementary_group_cannot_be_complete_with_incomplete_subcheck(m, data):
    bad = copy.deepcopy(data)
    ek04 = next(r for r in bad["ek"] if r["ek_id"] == "EK-04")
    ek04["gerceklesme_durumu"] = "TAMAMLANDI"
    assert any("EK-04" in e for e in m.validate(bad))


def test_requirement_cannot_be_complete_while_linked_supplementary_feature_is_open(m, data):
    bad = copy.deepcopy(data)
    ist08 = next(r for r in bad["main"] if r["ister_id"] == "İST-08")  # EK-08 kısmen
    ist08["gerceklesme_durumu"] = "TAMAMLANDI"
    assert any("İST-08" in e and "bağlı ek özellik" in e for e in m.validate(bad))
