"""H9-01 / #64 — H8-06 Compose E2E betiğinin (e2e/h8-06/run.py) canlı ilerleme/ETA kararı için regresyon testleri.

Kök neden (koşular 51302365309 ve 51304956163, FLOW-04): ``destek_api``'nin 17 testi ~1,3 sn'de bitti. Ürün ETA'yı
yalnızca en az ``MIN_SAMPLES`` ölçülmüş test süresinden üretir; bu pencere ~0,5 sn'lik örneklemeden kısa kaldı ve
eski koşul ("en az bir örnekte ETA dolu") örneklemenin şansına bağlı olarak FAIL verdi. Aynı koşulun geçtiği koşuda
(51304956163, 2. deneme) tek ETA değeri, tüm testler bittikten sonra gösterilen ``0`` idi; yani eski koşul geçtiğinde
de ileriye dönük bir tahmini kanıtlamıyordu.

Yeni karar deterministiktir: gözlenen her örnek ürünün ETA sözleşmesine uymalıdır. Gerçek (``>= 1``) ETA'nın
gözlendiğinin pozitif kanıtı, ETA penceresini en az ``OVERRUN_GRACE_MS`` açık tutan OUT-01 adımında aranır. Aşağıdaki
örnek dizileri bu üç CI koşusunun kanıt dosyalarından (``compose-evidence``) birebir alınmıştır.
"""
import importlib.util
from pathlib import Path

import pytest

from core.sandbox import eta as product_eta

RUN_PY = Path(__file__).resolve().parents[3] / "e2e" / "h8-06" / "run.py"


@pytest.fixture(scope="module")
def e2e():
    spec = importlib.util.spec_from_file_location("h8_06_run", RUN_PY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def running(eta, **counts):
    return {"state": "RUNNING", "eta_seconds": eta, "counts": counts}


# 51302365309 ve 51304956163 (1. deneme): ETA penceresinden örnek gelmedi.
FLOW_MISSED_WINDOW_1 = [running(None, PENDING=17)]
FLOW_MISSED_WINDOW_2 = [running(None, PENDING=17), running(None, PENDING=16, RUNNING=1)]
# 51304956163 (2. deneme): eski koşulu geçiren tek ETA, kalan test yokken gösterilen 0.
FLOW_ONLY_FINAL_ZERO = [running(None, PENDING=17), running(0, FAIL=1, PASS=16)]
# Üç koşunun OUT-01 örnekleri (aynı): 4 ölçülmüş test, kalan 2 → gerçek ETA; çalışan test aşınca belirsiz.
OUT_SAMPLES = [running(None, PENDING=6), running(1, ERROR=2, FAIL=1, PASS=1, PENDING=1, RUNNING=1),
               running(None, ERROR=2, FAIL=1, PASS=1, PENDING=1, RUNNING=1)]
# main kontrol koşusu 51307151198: FLOW-04 pencereden gerçek ETA yakaladı; OUT-01 aşım sonrası belirsiz ve bitişte 0.
FLOW_MAIN_WINDOW_HIT = [running(None, PENDING=17), running(1, FAIL=1, PASS=15, PENDING=1)]
OUT_MAIN = [running(None, PENDING=6), running(None, PENDING=5, RUNNING=1),
            running(1, ERROR=2, FAIL=1, PASS=1, PENDING=1, RUNNING=1),
            running(None, ERROR=2, FAIL=1, PASS=1, PENDING=1, RUNNING=1),
            running(0, ERROR=2, FAIL=1, PASS=1, SKIPPED=1, TIMEOUT=1)]


def test_min_samples_matches_product(e2e):
    assert e2e.ETA_MIN_SAMPLES == product_eta.MIN_SAMPLES


def test_measured_statuses_match_product_estimator_inputs(e2e):
    """Kalan test yokken ürün 0 döner; ölçülen süre MIN_SAMPLES'tan azsa None döner (sözleşmenin kaynağı)."""
    assert product_eta.estimate_remaining_seconds([10, 20, 30], 0) == 0
    assert product_eta.estimate_remaining_seconds([10, 20], 5) is None
    assert product_eta.estimate_remaining_seconds([100, 100, 100], 2) >= 1
    assert set(e2e._MEASURED) == {"PASS", "FAIL", "ERROR", "SKIPPED", "TIMEOUT"}


@pytest.mark.parametrize("samples", [FLOW_MISSED_WINDOW_1, FLOW_MISSED_WINDOW_2, FLOW_ONLY_FINAL_ZERO],
                         ids=["51302365309", "51304956163-1", "51304956163-2"])
def test_fast_execution_without_window_sample_is_not_a_failure(e2e, samples):
    contract = e2e.eta_contract(samples)
    assert contract["fabricated"] == [] and contract["invalid"] == [] and contract["window"] == []
    assert contract["eta_observed"] is False  # kalan test yokken 0, ileriye dönük tahmin sayılmaz
    assert e2e.flow_eta_ok(samples) is True


def test_window_hit_in_main_control_run_passes(e2e):
    contract = e2e.eta_contract(FLOW_MAIN_WINDOW_HIT)
    assert len(contract["window"]) == 1 and contract["eta_observed"] is True
    assert e2e.flow_eta_ok(FLOW_MAIN_WINDOW_HIT) is True


@pytest.mark.parametrize("samples", [OUT_SAMPLES, OUT_MAIN], ids=["pr-runs", "51307151198"])
def test_out_01_samples_prove_a_real_forward_eta(e2e, samples):
    """OUT-01: gerçek ETA gözlenir; zaman aşımına giden test gözlenen süreyi aşınca ETA belirsizdir (ürün
    sözleşmesi). Bu yüzden FLOW-04'ün "pencerede ETA zorunlu" kuralı OUT-01'e uygulanmaz."""
    contract = e2e.eta_contract(samples)
    assert contract["eta_observed"] is True
    assert contract["fabricated"] == [] and contract["invalid"] == []
    assert e2e.flow_eta_ok(samples) is False


@pytest.mark.parametrize("samples,key", [
    ([running(4, PASS=1, PENDING=10)], "fabricated"),            # 1 ölçüm varken tahmin uydurulmuş
    ([running(2, PASS=2, RUNNING=1, PENDING=3)], "fabricated"),  # 2 ölçüm: hâlâ MIN_SAMPLES altında
    ([running(0, PASS=3, PENDING=4)], "invalid"),                # kalan test varken 0 sn
    ([running(-1, PASS=3, PENDING=4)], "invalid"),
    ([running(1.5, PASS=3, PENDING=4)], "invalid"),               # tam sayı değil
    ([running(True, PASS=3, PENDING=4)], "invalid"),              # bool tam sayı sayılmaz
    ([running(3, PASS=17)], "invalid"),                           # kalan test yokken 0 dışı ETA
])
def test_contract_violations_fail_flow_04(e2e, samples, key):
    assert e2e.eta_contract(samples)[key]
    assert e2e.flow_eta_ok(samples) is False


def test_window_sample_without_eta_fails_flow_04(e2e):
    """Hesaplanabilir pencereden gelen örnekte ETA yoksa (milisaniyelik destek_api testlerinde) FLOW-04 FAIL olur."""
    samples = [running(None, PENDING=17), running(None, PASS=5, RUNNING=1, PENDING=11)]
    assert len(e2e.eta_contract(samples)["window"]) == 1
    assert e2e.flow_eta_ok(samples) is False


def test_window_sample_with_eta_passes_flow_04(e2e):
    samples = [running(None, PENDING=17), running(1, PASS=5, RUNNING=1, PENDING=11), running(0, FAIL=1, PASS=16)]
    contract = e2e.eta_contract(samples)
    assert contract["eta_observed"] is True and e2e.flow_eta_ok(samples) is True


def test_eta_before_running_is_fabricated(e2e):
    """Ürün ETA'yı yalnızca yürütme RUNNING iken hesaplar; kuyruktaki örnekte ETA uydurmadır."""
    queued = [{"state": "QUEUED", "eta_seconds": None, "counts": {"PENDING": 17}}]
    assert e2e.flow_eta_ok(queued) is True
    assert e2e.flow_eta_ok([{**queued[0], "eta_seconds": 99}]) is False
