"""pytest_v2 istem düzeltmesinin regresyonları: URL ve kimlik doğrulama satırı gerçek rota bilgisinden üretilir."""
import pytest

from agent.test_generation.llm import PROMPT_VERSION, prompt, prompt_v1
from agent.test_generation.llm.contracts import Case


def case(**kw):
    base = dict(scenario_id="X-1", http_method="GET", endpoint_path="/api/talepler/ozet/", url_name="talep-ozet",
                pk=None, user_username="u1", user_role="user", request_input=None, writable_fields={},
                category="ACCESS_CONTROL", expected_secure_status=403, expected_behavior="x")
    return Case(**{**base, **kw})


@pytest.mark.parametrize("kwargs, path, name, expected", [
    ({}, "/api/talepler/ozet/", "talep-ozet", "url = reverse('talep-ozet')"),
    ({"pk": 3}, "/api/talepler/3/", "talep-detail", "url = reverse('talep-detail', kwargs={'pk': 3})"),
    ({"slug": "ilk-not"}, "/api/notlar/ilk-not/", "notlar:detay",
     "url = reverse('notlar:detay', kwargs={'slug': 'ilk-not'})"),
    ({"yil": 2026, "slug": "a"}, "/api/notlar/2026/a/ozet/", "notlar:yil-ozeti",
     "url = reverse('notlar:yil-ozeti', kwargs={'yil': 2026, 'slug': 'a'})"),
    ({}, "/api/durum/", None, "url = '/api/durum/'"),  # url adı bilinmiyor: ad uydurulmaz
])
def test_url_line_follows_route_metadata(kwargs, path, name, expected):
    text = prompt.render(case(url_kwargs=kwargs, endpoint_path=path, url_name=name))
    assert expected in text
    assert "None})" not in text and '"pk": None' not in text


def test_pk_free_route_never_instructs_pk_none_even_without_url_kwargs():
    text = prompt.render(case())  # eski sözleşme: url_kwargs yok, pk None
    assert "url = reverse('talep-ozet')" in text and "kwargs" not in text


def test_authentication_line_matches_view_type_and_anonymity():
    assert "force_authenticate(user=User.objects.get(username='u1'))" in prompt.render(case())
    assert "force_login(User.objects.get(username='u1'))" in prompt.render(case(session_login=True))
    anon = prompt.render(case(user_username=None, user_role="anonymous"))
    assert "ANONİM" in anon and "User.objects.get" not in anon


def test_prompt_has_no_example_project_wording_and_is_versioned():
    assert "makale" not in prompt.render(case()).lower()
    assert PROMPT_VERSION == prompt.version() == "pytest_v2"


def test_original_v1_prompt_is_preserved_for_historical_reproduction():
    text = prompt_v1.render(case())
    assert prompt_v1.version() == "pytest_v1"
    assert 'reverse("talep-ozet", kwargs={"pk": None})' in text and "makale" in text
