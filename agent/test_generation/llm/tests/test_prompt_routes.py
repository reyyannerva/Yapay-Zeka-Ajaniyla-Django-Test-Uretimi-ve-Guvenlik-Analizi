"""pytest_v2 istem düzeltmesinin regresyonları: URL ve kimlik doğrulama satırı gerçek rota bilgisinden üretilir."""
import pytest

from agent.test_generation.llm import PROMPT_VERSION, PROMPT_VERSIONS, prompt, prompt_v1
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


@pytest.mark.parametrize("version", ["pytest_v2", "pytest_v3", "pytest_v4", "pytest_v5_scaffold"])
def test_prompt_has_no_example_project_wording(version):
    assert "makale" not in prompt.render(case(), version).lower()


def test_default_version_is_registered():
    assert PROMPT_VERSION == prompt.version() == "pytest_v3" and PROMPT_VERSION in PROMPT_VERSIONS
    with pytest.raises(ValueError):
        prompt.render(case(), "pytest_v99")


@pytest.mark.parametrize("version", ["pytest_v3", "pytest_v4", "pytest_v5_scaffold"])
def test_request_line_always_assigns_response(version):
    """DST-09-USER gerilemesi (v2): istek satırı atamasız verildiği için model `response` tanımlamadı."""
    text = prompt.render(case(http_method="PUT", endpoint_path="/api/talepler/", url_name="talep-list",
                              expected_secure_status=405, url_kwargs={}), version)
    assert "response = api_client.put(url, format='json')" in text


def test_request_line_includes_body_only_for_body_methods():
    assert prompt.request_line("POST", {"baslik": "a"}) == "response = api_client.post(url, {'baslik': 'a'}, format='json')"
    assert prompt.request_line("GET", {"q": 1}) == "response = api_client.get(url, format='json')"


@pytest.mark.parametrize("role, user, kwargs, expected", [
    ("anonymous", None, {"pk": 1}, "kimliği doğrulanmamış ziyaretçi"),
    ("user", "u1", {"pk": 1}, "SAHİBİ DEĞİL"),
    ("owner", "u2", {"pk": 1}, "hedef kaynağın SAHİBİ"),
    ("admin", "a1", {"pk": 1}, "yönetici (is_staff)"),
    ("user", "u1", {}, "sıradan kullanıcı (yönetici değil)"),
])
def test_v4_role_specific_context_without_other_roles(role, user, kwargs, expected):
    c = case(user_role=role, user_username=user, url_kwargs=kwargs,
             expected_behavior="Anonim 401; başka müşteri 403; sahibi 200.")
    text = prompt.render(c, "pytest_v4")
    assert expected in text
    assert "başka müşteri 403" not in text and "Anonim 401" not in text  # diğer rollerin beklentisi verilmez
    assert ("User.objects.get" in text) == (user is not None)


def test_original_v1_prompt_is_preserved_for_historical_reproduction():
    text = prompt_v1.render(case())
    assert prompt_v1.version() == "pytest_v1"
    assert 'reverse("talep-ozet", kwargs={"pk": None})' in text and "makale" in text


# ---------------------------------------------------------------- pytest_v6 (PDQ-AI)

def test_v6_gives_header_and_required_lines_as_code_without_instruction_comments():
    text = prompt.render(case(url_kwargs={"pk": 1}, endpoint_path="/api/talepler/1/", url_name="talep-detail"),
                         "pytest_v6")
    assert ("```python\nimport pytest\nfrom django.contrib.auth.models import User\nfrom django.urls import reverse\n\n"
            "pytestmark = pytest.mark.django_db\n```") in text
    assert ("```python\napi_client.force_authenticate(user=User.objects.get(username='u1'))\n"
            "url = reverse('talep-detail', kwargs={'pk': 1})\nresponse = api_client.get(url, format='json')\n```") in text
    code_blocks = text.split("```python")[1:]
    assert not any("#" in block.split("```")[0] for block in code_blocks)   # kopyalanabilecek talimat yorumu yok
    assert "(varsa)" not in text and "aynen yaz" not in text.lower()


def test_v6_anonymous_actor_has_no_auth_line_and_explicit_prohibition():
    text = prompt.render(case(user_username=None, user_role="anonymous"), "pytest_v6")
    assert "User.objects.get" not in text and "ANONİMDİR" in text


def test_v6_keeps_answer_key_out_of_prompt():
    text = prompt.render(case(is_known_flaw=True, observed_flawed_status=200, expected_behavior="GİZLİ-DAVRANIŞ"),
                         "pytest_v6")
    assert "GİZLİ-DAVRANIŞ" not in text and "is_known_flaw" not in text and "200" not in text
