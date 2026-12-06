"""Senaryo düzeyinde güvenlik tespiti puanlaması — öneri formu tanımı (``scenario_score_v2``; aktörsüz girdide v1 ile aynı).

Öneri formu: "Endpoint, açıklık türü, beklenen davranış ve test kanıtı referans senaryoyla uyuşuyorsa bulgu doğru
pozitif; uyuşmuyorsa yanlış pozitif sayılacaktır. Gerçekte bulunan ancak tespit edilemeyen açıklar yanlış negatif,
doğru değerlendirilen güvenli senaryolar ise doğru negatif olacaktır. Aynı bulgu birden fazla kez tespit edilirse tek
kayıt olarak alınacaktır."

Tanımlar (her senaryo için TEK sonuç; bulgu düzeyi metrikten ayrıdır):

* **Etiketli senaryo:** ``endpoint`` + ``method`` + ``vulnerable`` (bool) + ``vulnerability_type`` (açık için) +
  ``expected_secure_status``. Etiketler üretimden bağımsız yazılır; üretim yöntemlerine verilmez.
* **Tespit:** bir yöntemin bir uç nokta için "açık var" iddiası. Yalnızca KANITLI tespit sayılır:
  (a) beklenen ret durumunda yürütülen testin FAIL vermesi ve gözlenen durumun beklenenden farklı olması, veya
  (b) yürütme kanıtına bağlı VERIFIED bulgu. Statik/olası uyarılar tespit sayılmaz; teknik ERROR kanıt değildir.
* **Eşleşme:** tespitin endpoint+metot'u, açıklık türü ve beklenen davranışı (beklenen güvenli durum) senaryoyla
  aynı ve kanıtı geçerli olmalıdır.
* **Sonuçlar:**
  - açık senaryo + eşleşen tespit → TP
  - açık senaryo + hiç tespit yok → FN
  - açık senaryo + yalnızca eşleşmeyen tespit (yanlış tür/davranış/kanıt) → FP **ve** FN (yanlış yerelleştirme:
    yanlış iddia + kaçırılan açık); ``mismatch`` olarak ayrıca raporlanır
  - güvenli senaryo + tespit → FP
  - güvenli senaryo + tespit yok → TN
  - ``applicable=False`` veya yöntemin senaryoyu hiç denemediği durum → karışıklık matrisine girmez;
    ``unsupported`` / ``not_attempted`` olarak ayrıca sayılır (gizlenmez).
* **v2 (PDQ-AI, Merve):** senaryo ve tespit isteğe bağlı ``actor`` (rol) taşıyabilir. İkisinde de varsa tespit yalnızca
  aynı aktörün senaryosuna bağlanır. v1'de tespitler senaryoya yalnızca (endpoint, metot) ile bağlandığından aynı uçtaki
  rol başına senaryolarda (ör. anonim 401 güvenli + başka kullanıcı 404 BOLA) BOLA tespiti güvenli anonim senaryoya da
  FP yazılıyordu. Aktör verilmeyen girdilerde davranış v1 ile birebir aynıdır.
* Aynı senaryoya birden çok tespit tek kayıttır (tekilleştirme). Senaryoya eşlenemeyen tespitler (etiketli kümede
  olmayan uç nokta) ``unmatched_detections`` olarak raporlanır ve FP sayılmaz (etiket yok; kapsam dışı).
"""
from __future__ import annotations

from dataclasses import dataclass, field

SCORER_VERSION = "scenario_score_v2"


@dataclass(frozen=True)
class LabeledScenario:
    scenario_id: str
    endpoint: str
    method: str
    vulnerable: bool
    expected_secure_status: int
    vulnerability_type: str | None = None
    applicable: bool = True
    actor: str | None = None


@dataclass(frozen=True)
class Detection:
    endpoint: str
    method: str
    vulnerability_type: str
    expected_status: int | None
    test_status: str | None = None          # PASS / FAIL / ERROR / ...
    observed_status: int | None = None
    finding_classification: str | None = None  # VERIFIED / POSSIBLE / UNCERTAIN
    actor: str | None = None                   # v2: tespiti üreten testin aktörü (rol)


@dataclass
class ScenarioScore:
    tp: int = 0
    fp: int = 0
    fn: int = 0
    tn: int = 0
    per_scenario: dict = field(default_factory=dict)
    unsupported: list = field(default_factory=list)
    not_attempted: list = field(default_factory=list)
    unmatched_detections: list = field(default_factory=list)

    @staticmethod
    def _ratio(n: int, d: int):
        return None if d == 0 else round(n / d, 4)

    @property
    def precision(self):
        return self._ratio(self.tp, self.tp + self.fp)

    @property
    def recall(self):
        return self._ratio(self.tp, self.tp + self.fn)

    @property
    def f1(self):
        p, r = self.precision, self.recall
        if p is None or r is None or (p + r) == 0:
            return None if (p is None or r is None) else 0.0
        return round(2 * p * r / (p + r), 4)

    def as_dict(self) -> dict:
        return {"scorer_version": SCORER_VERSION, "tp": self.tp, "fp": self.fp, "fn": self.fn, "tn": self.tn,
                "precision": self.precision, "recall": self.recall, "f1": self.f1,
                "unsupported": self.unsupported, "not_attempted": self.not_attempted,
                "unmatched_detections": self.unmatched_detections, "per_scenario": self.per_scenario}


def _key(endpoint: str, method: str) -> tuple[str, str]:
    return (endpoint.rstrip("/") + "/", method.upper())


def has_evidence(d: Detection) -> bool:
    if d.finding_classification == "VERIFIED":
        return True
    return (d.test_status == "FAIL" and d.observed_status is not None and d.expected_status is not None
            and d.observed_status != d.expected_status)


def score(scenarios: list[LabeledScenario], detections: list[Detection],
          attempted: set[str] | None = None) -> ScenarioScore:
    """``attempted``: yöntemin gerçekten test ürettiği/çalıştırdığı senaryo kimlikleri (None: hepsi)."""
    result = ScenarioScore()
    by_key: dict[tuple, list[Detection]] = {}
    known = {_key(s.endpoint, s.method) for s in scenarios}
    for d in detections:
        k = _key(d.endpoint, d.method)
        if k not in known:
            result.unmatched_detections.append({"endpoint": d.endpoint, "method": d.method,
                                                "type": d.vulnerability_type})
            continue
        by_key.setdefault(k, []).append(d)
    for s in scenarios:
        if not s.applicable:
            result.unsupported.append(s.scenario_id)
            continue
        if attempted is not None and s.scenario_id not in attempted:
            result.not_attempted.append(s.scenario_id)
            continue
        claims = [d for d in by_key.get(_key(s.endpoint, s.method), []) if has_evidence(d)
                  and (d.actor is None or s.actor is None or d.actor == s.actor)]
        matching = [d for d in claims if s.vulnerable and d.vulnerability_type == s.vulnerability_type
                    and d.expected_status == s.expected_secure_status]
        if s.vulnerable and matching:
            outcome = "TP"
            result.tp += 1
        elif s.vulnerable and claims:
            outcome = "MISMATCH"
            result.fp += 1
            result.fn += 1
        elif s.vulnerable:
            outcome = "FN"
            result.fn += 1
        elif claims:
            outcome = "FP"
            result.fp += 1
        else:
            outcome = "TN"
            result.tn += 1
        result.per_scenario[s.scenario_id] = outcome
    return result
