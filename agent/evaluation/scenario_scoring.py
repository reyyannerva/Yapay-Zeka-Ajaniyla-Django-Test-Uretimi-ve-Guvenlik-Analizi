"""Senaryo düzeyinde güvenlik tespiti puanlaması — öneri formu tanımı (``scenario_score_v1``).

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
* Aynı senaryoya birden çok tespit tek kayıttır (tekilleştirme). Senaryoya eşlenemeyen tespitler (etiketli kümede
  olmayan uç nokta) ``unmatched_detections`` olarak raporlanır ve FP sayılmaz (etiket yok; kapsam dışı).
"""
from __future__ import annotations

from dataclasses import dataclass, field

SCORER_VERSION = "scenario_score_v1"


@dataclass(frozen=True)
class LabeledScenario:
    scenario_id: str
    endpoint: str
    method: str
    vulnerable: bool
    expected_secure_status: int
    vulnerability_type: str | None = None
    applicable: bool = True


@dataclass(frozen=True)
class Detection:
    endpoint: str
    method: str
    vulnerability_type: str
    expected_status: int | None
    test_status: str | None = None          # PASS / FAIL / ERROR / ...
    observed_status: int | None = None
    finding_classification: str | None = None  # VERIFIED / POSSIBLE / UNCERTAIN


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
        claims = [d for d in by_key.get(_key(s.endpoint, s.method), []) if has_evidence(d)]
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


# --------------------------------------------------------------------------------------------- scenario_score_v2
#
# v1 tespitleri yalnızca (endpoint, metot) ile eşler. Aynı uçta birden çok aktör senaryosu varsa (ör. ANONYMOUS
# güvenli, USER açıklı), USER için doğru tespit ANONYMOUS senaryosunda da FP sayılır: aktör, "beklenen davranış"ın
# parçasıdır. v2 (v1 değişmeden korunur; geçmiş sonuçlar v1 ile kalır):
#
# * Anahtar (endpoint, metot, aktör). Aktörü olmayan senaryo/tespit v1 gibi (endpoint, metot) ile eşlenir.
# * Eşleşme dört koşulun hepsini ister: (1) uç nokta+metot(+aktör), (2) açıklık türü, (3) davranış yorumu —
#   tespitin beklenen durumu senaryonun beklenen güvenli durumuyla aynı VE gözlenen durum erişim verildiğini (2xx)
#   gösteriyor, (4) yeterli kanıt (yürütme kanıtlı FAIL veya VERIFIED bulgu).
# * Kanıtsız iddialar (POSSIBLE/UNCERTAIN, gözlenen durumu olmayan FAIL, ERROR) karışıklık matrisine girmez;
#   ``uncertain_detections`` olarak ayrıca sayılır. Teknik hata açıklık sayılmaz.
# * Etiketi belirsiz senaryolar (``applicable=False``, ör. gözlenen 500) ``unsupported`` olarak gerekçesiyle raporlanır.
# * Aynı senaryoya birden çok tespit tek kayıttır; tekrar sayısı ``duplicate_detections`` ile raporlanır.

SCORER_VERSION_V2 = "scenario_score_v2"


@dataclass(frozen=True)
class LabeledScenarioV2:
    scenario_id: str
    endpoint: str
    method: str
    actor: str | None
    vulnerable: bool
    expected_secure_status: int
    vulnerability_type: str | None = None
    applicable: bool = True
    note: str = ""


@dataclass(frozen=True)
class DetectionV2:
    endpoint: str
    method: str
    actor: str | None
    vulnerability_type: str
    expected_status: int | None
    observed_status: int | None
    test_status: str | None = None
    finding_classification: str | None = None


def has_evidence_v2(d: DetectionV2) -> bool:
    """Kanıt: VERIFIED bulgu ya da gözlenen durumu kayıtlı, beklenenden farklı FAIL. ERROR/TIMEOUT kanıt değildir."""
    if d.test_status in ("ERROR", "TIMEOUT", "SKIPPED", "NOT_RUN"):
        return False
    if d.observed_status is None or d.expected_status is None or d.observed_status == d.expected_status:
        return False
    return d.finding_classification == "VERIFIED" or d.test_status == "FAIL"


def _key2(endpoint: str, method: str, actor: str | None) -> tuple:
    return (endpoint.rstrip("/") + "/", method.upper(), (actor or "").upper() or None)


@dataclass
class ScenarioScoreV2(ScenarioScore):
    uncertain_detections: list = field(default_factory=list)
    duplicate_detections: int = 0
    unsupported_reasons: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        d = super().as_dict()
        evaluated = self.tp + self.fn + self.tn + sum(1 for v in self.per_scenario.values() if v == "FP")
        d.update(scorer_version=SCORER_VERSION_V2, uncertain_detections=self.uncertain_detections,
                 duplicate_detections=self.duplicate_detections, unsupported_reasons=self.unsupported_reasons,
                 evaluated=evaluated,
                 labeled=evaluated + len(self.unsupported) + len(self.not_attempted),
                 evaluation_coverage=None if not (evaluated + len(self.not_attempted)) else
                 round(evaluated / (evaluated + len(self.not_attempted)), 4),
                 positives=sum(1 for v in self.per_scenario.values() if v in ("TP", "FN", "MISMATCH")),
                 negatives=sum(1 for v in self.per_scenario.values() if v in ("TN", "FP")))
        return d


def score_v2(scenarios: list[LabeledScenarioV2], detections: list[DetectionV2],
             attempted: set[str] | None = None, match_type: bool = True) -> ScenarioScoreV2:
    """``match_type=False``: açıklık türü eşleşmesi aranmaz (H10-02 G-11 kararı: birincil metrik açığın tespit
    edilmesidir, tür doğruluğu ayrı raporlanır). Uç, aktör, beklenen davranış ve kanıt koşulları değişmez.
    Varsayılan (``True``) yayımlanmış geliştirme sonuçlarının tanımıdır."""
    result = ScenarioScoreV2()
    known = {_key2(s.endpoint, s.method, s.actor) for s in scenarios}
    by_key: dict[tuple, list[DetectionV2]] = {}
    for d in detections:
        k = _key2(d.endpoint, d.method, d.actor)
        # Açıklık iddiası yalnızca kanıtlı ve erişimin verildiğini (2xx) gösteren tespittir. Beklenen ret yerine
        # 500/400/404 gibi bir sonuç, güvenlik açığı değil davranış sapmasıdır (ör. teknik hata) → belirsiz.
        if not has_evidence_v2(d) or not (200 <= d.observed_status < 300):
            result.uncertain_detections.append({"endpoint": d.endpoint, "method": d.method, "actor": d.actor,
                                                "type": d.vulnerability_type, "test_status": d.test_status,
                                                "observed_status": d.observed_status,
                                                "classification": d.finding_classification})
            continue
        if k not in known:
            result.unmatched_detections.append({"endpoint": d.endpoint, "method": d.method, "actor": d.actor,
                                                "type": d.vulnerability_type})
            continue
        by_key.setdefault(k, []).append(d)
    for s in scenarios:
        if not s.applicable:
            result.unsupported.append(s.scenario_id)
            result.unsupported_reasons[s.scenario_id] = s.note
            continue
        if attempted is not None and s.scenario_id not in attempted:
            result.not_attempted.append(s.scenario_id)
            continue
        claims = by_key.get(_key2(s.endpoint, s.method, s.actor), [])
        if len(claims) > 1:
            result.duplicate_detections += len(claims) - 1
        matching = [d for d in claims if s.vulnerable
                    and (not match_type or d.vulnerability_type == s.vulnerability_type)
                    and d.expected_status == s.expected_secure_status
                    and d.observed_status is not None and 200 <= d.observed_status < 300]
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
