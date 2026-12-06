"""Referans çakışma denetimi istek gövdesini hesaba katar — deploy öncesi kalite çalışması (PDQ-AI).

Kök neden: ``find_reference_conflict_details`` kuralları yalnızca (uç nokta, metot) ile grupluyordu. Gövde
(``request_body``) desteği eklendikten sonra aynı uca farklı gövdelerle gönderilen girdi doğrulama senaryoları
(ör. geçerli gövde → 201, eksik zorunlu alan → 400) "çelişkili beklenen durum" sayılıp tüm referans kümesi
reddediliyordu (kurs_api/siparis_api teşhis koşusu 47407590563). Aynı gövde + farklı durum ise gerçek çelişkidir.
"""
from core.generation.inputs import find_reference_conflict_details


def _rule(code, statuses, body=None, endpoint="/api/siparisler/", method="POST"):
    spec = {"schema_version": 1, "endpoint": endpoint, "method": method, "expected_status_by_role": statuses}
    if body is not None:
        spec["request_body"] = body
    return {"requirement_code": code, "category": "ACCESS_RULE", "specification": spec, "is_active": True}


def test_different_bodies_with_different_statuses_are_not_conflicts():
    rules = [_rule("SIP-01", {"anonim": 401, "kullanici": 201}, {"urun": "Kalem", "adet": 2}),
             _rule("SIP-02", {"kullanici": 400}, {"adet": 2}),
             _rule("SIP-07", {"kullanici": 400}, {})]
    assert find_reference_conflict_details(rules) == []


def test_same_body_with_different_status_is_still_a_conflict():
    rules = [_rule("A", {"kullanici": 201}, {"adet": 2, "urun": "x"}),
             _rule("B", {"kullanici": 400}, {"urun": "x", "adet": 2})]   # anahtar sırası farklı, gövde aynı
    problems = find_reference_conflict_details(rules)
    assert len(problems) == 1 and problems[0]["codes"] == {"A", "B"}


def test_rules_without_body_keep_previous_behaviour():
    rules = [_rule("A", {"kullanici": 200}), _rule("B", {"kullanici": 403})]
    assert len(find_reference_conflict_details(rules)) == 1
    dup = [_rule("A", {"kullanici": 200}), _rule("B", {"kullanici": 200})]
    assert "birden fazla kez" in find_reference_conflict_details(dup)[0]["message"]


def test_bodyless_and_empty_body_rules_are_distinct_scenarios():
    rules = [_rule("A", {"kullanici": 201}), _rule("B", {"kullanici": 400}, {})]
    assert find_reference_conflict_details(rules) == []
