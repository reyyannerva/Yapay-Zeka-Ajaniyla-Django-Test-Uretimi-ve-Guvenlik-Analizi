"""H10-02 (K-2 revize): aktör denetimi varsayılan olarak engelleyicidir.

Referans rolü kimliği doğrulanmış olduğu hâlde isteği anonim gönderen (ya da anonim rolde kimlik doğrulayan) test
sözdizimsel olarak geçerli görünür ama gereksinimi sınamaz. Geliştirme verisinde (49752394942) bu denetim kural
tabanlı 99 testte hiç yanlış alarm vermedi; LLM yöntemlerinde 7–8 test yakaladı. Engelleyici modda bu testler
INVALID olur: doğrudan LLM'de yürütülmez, hibritte kural tabanlı eşdeğeriyle değiştirilir. Referans süzgeci kapalı
bilimsel doğrudan LLM protokolü (F-005) etkilenmez. Veritabanı gerektirmez."""
from __future__ import annotations

from types import SimpleNamespace

from core.generation import service
from core.generation.contracts import GeneratedArtifact, GenerationEngine

NO_AUTH = '''
def test_r_1_user(api_client, seeded_db):
    response = api_client.get("/api/kayitlar/")
    assert response.status_code == 200
'''

WITH_AUTH = '''
from django.contrib.auth import get_user_model

def test_r_1_user(api_client, seeded_db):
    user = get_user_model().objects.get(username="ayse")
    api_client.force_authenticate(user=user)
    response = api_client.get("/api/kayitlar/")
    assert response.status_code == 200
'''


def _artifact(code: str, engine: GenerationEngine) -> GeneratedArtifact:
    return GeneratedArtifact(test_module="test_r_1_user.py", test_name="test_r_1_user", http_method="GET",
                             source_code=code, engine=engine, requirement_code="R-1-USER", role="user",
                             expected_status=200, endpoint_path="/api/kayitlar/")


def _outcome(a: GeneratedArtifact) -> str:
    return a.validation.outcome.value


def test_actor_check_is_blocking_by_default():
    from django.conf import settings
    assert settings.GENERATION_ACTOR_CHECK_BLOCKING is True


def test_test_without_actor_for_authenticated_role_is_invalid():
    assert _outcome(service._validate(_artifact(NO_AUTH, GenerationEngine.LLM))) == "INVALID"
    assert _outcome(service._validate(_artifact(WITH_AUTH, GenerationEngine.LLM))) == "VALID"


def test_scientific_protocol_without_reference_filter_is_unchanged():
    # F-005: referans süzgeci kapalı doğrudan LLM, adayları referansa göre elemez; aktör de eleme nedeni olmaz.
    assert _outcome(service._validate(_artifact(NO_AUTH, GenerationEngine.LLM), False)) == "VALID"


def test_blocking_can_be_turned_off_explicitly(settings):
    settings.GENERATION_ACTOR_CHECK_BLOCKING = False
    assert _outcome(service._validate(_artifact(NO_AUTH, GenerationEngine.LLM))) == "VALID"


def test_hybrid_replaces_wrong_actor_llm_test_with_rule_based_equivalent(monkeypatch):
    rb = _artifact(WITH_AUTH, GenerationEngine.RULE_BASED)
    monkeypatch.setattr(service, "run_rule_based", lambda bundle: [rb])
    llm = service._validate(_artifact(NO_AUTH, GenerationEngine.LLM))
    result = SimpleNamespace(diagnostics=[], validation_ms=0.0)
    [final] = service._apply_hybrid_policy([llm], None, result)
    assert final.engine is GenerationEngine.RULE_BASED and _outcome(final) == "VALID"
    assert final.hybrid_replaced["validation_outcome"] == "INVALID"
