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
    partial = next(r for r in bad["main"] if r["gerceklesme_durumu"] == "KISMEN TAMAMLANDI")
    partial["kalan_eksiklikler"] = "—"  # kısmen tamamlanan isterin eksiklik kaydı kaldırıldı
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
    # Kural güncel duruma bağlı kalmadan sınanır: Hafta 10'da tüm alt kontroller tamamlandı; kopyada biri kısmen yapılır.
    open_sub = bad["sub"][0]
    open_sub["durum"] = "KISMEN TAMAMLANDI"
    group = next(r for r in bad["ek"] if r["ek_id"] == open_sub["ek_id"])
    group["gerceklesme_durumu"] = "TAMAMLANDI"
    assert any(group["ek_id"] in e and "alt kontrol" in e for e in m.validate(bad))


def test_requirement_cannot_be_complete_while_linked_supplementary_feature_is_open(m, data):
    bad = copy.deepcopy(data)
    # Kural güncel duruma bağlı kalmadan sınanır: EK-08 (Hafta 9'da tamamlandı) kopyada kısmen yapılır.
    ek08 = next(r for r in bad["ek"] if r["ek_id"] == "EK-08")
    ek08["gerceklesme_durumu"] = "KISMEN TAMAMLANDI"
    ist08 = next(r for r in bad["main"] if r["ister_id"] == "İST-08")
    assert "EK-08" in ist08["ilgili_ek_gereksinimler"].split("|")
    ist08["gerceklesme_durumu"] = "TAMAMLANDI"
    assert any("İST-08" in e and "bağlı ek özellik" in e for e in m.validate(bad))


# ------------------------------------------------------------------ H8-06 / #63: kapanan eksiklikler tarihçede kalır
def test_closed_gap_cannot_be_listed_as_remaining(m, data):
    bad = copy.deepcopy(data)
    closed = next(g for g in bad["gaps"] if g["durum"] == "KAPANDI")
    row = next(r for r in bad["main"] if r["ister_id"] == closed["ister_id"])
    row["kalan_eksiklikler"] = closed["eksiklik_id"]
    assert any("kapanmış eksiklik" in e for e in m.validate(bad))


def test_closed_gap_requires_registered_closing_evidence(m, data):
    bad = copy.deepcopy(data)
    closed = next(g for g in bad["gaps"] if g["durum"] == "KAPANDI")
    closed["kapanis"] = "Kapandı (kanıt belirtilmedi)"
    assert any("kapanış kanıtı" in e for e in m.validate(bad))
    closed["kapanis"] = "Kapandı — K-999"
    assert any("K-999" in e for e in m.validate(bad))


def test_week8_update_keeps_history_and_counts_only_open_gaps(m, data):
    s = m.summary(data)
    assert s["eksiklik_sayisi"] == len(data["gaps"])  # kapanan eksiklik silinmez
    assert s["acik_eksiklik_sayisi"] + len(s["kapanan_eksiklikler"]) == len(data["gaps"])
    assert sum(s["eksiklik_oncelik"].values()) == s["acik_eksiklik_sayisi"]
    assert (m.HERE / "evidence/ozet-h7-04-taban-04b235f.json").exists()  # ilk H7-04 tabanı saklı
