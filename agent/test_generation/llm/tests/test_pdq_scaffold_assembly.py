"""PDQ-AI (D-5): pytest_v5_scaffold birleştirme protokolü.

v5 istemi modelden ``<DOĞRULAMA>`` yer tutucusunu TEK bir assert satırıyla değiştirmesini ister. qwen2.5-coder:7b
talimata harfiyen uyup yalnızca ``assert response.status_code == 404`` döndürdü; ayıklayıcı bunu tam modül sandığı
için 5 projede 17/17 çıktı ``MISSING_TEST_FUNCTION`` + ``UNDEFINED_NAME`` ile geçersiz sayıldı (1.5b'de 255 çıktının
57'si). İskelet protokolünde yer tutucuyu iskelete yerleştirmek sistemin işidir; model katkısı yalnızca assert'tir.
"""
import ast

import pytest

from agent.test_generation.llm import prompt
from agent.test_generation.llm.contracts import Case


def case(**kw):
    base = dict(scenario_id="DST-02-USER", http_method="GET", endpoint_path="/api/talepler/3/", url_name="talep-detail",
                pk=3, user_username="u1", user_role="user", request_input=None, writable_fields={},
                category="ACCESS_CONTROL", expected_secure_status=404, expected_behavior="x", url_kwargs={"pk": 3})
    return Case(**{**base, **kw})


def test_scaffold_is_embedded_verbatim_in_v5_prompt():
    c = case()
    assert prompt.scaffold_module(c) in prompt.render(c, "pytest_v5_scaffold")
    assert prompt.SCAFFOLD_PLACEHOLDER in prompt.scaffold_module(c)


@pytest.mark.parametrize("answer", [
    "assert response.status_code == 404",
    "    assert response.status_code == 404\n",
    "assert response.status_code == 404, response.content",
])
def test_single_assert_answer_is_assembled_into_scaffold(answer):
    c = case()
    code, assembled = prompt.assemble_scaffold(c, answer)
    assert assembled is True
    tree = ast.parse(code)
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef))
    assert fn.name == prompt.test_name(c.scenario_id)
    assert isinstance(fn.body[-1], ast.Assert)
    assert prompt.SCAFFOLD_PLACEHOLDER not in code
    assert "force_authenticate(user=User.objects.get(username='u1'))" in code
    assert code.count("assert ") == 1


def test_full_module_answer_is_used_as_is():
    c = case()
    full = prompt.scaffold_module(c).replace(prompt.SCAFFOLD_PLACEHOLDER, "assert response.status_code == 404")
    code, assembled = prompt.assemble_scaffold(c, full)
    assert assembled is False and code == full


@pytest.mark.parametrize("answer", [
    "",
    "response = api_client.get('/x/')\nassert response.status_code == 404",  # assert dışında satır
    "assert response.status_code == 404\nassert response.status_code == 403",  # iki assert
    "import os\nassert response.status_code == 404",
    "print('x')",
    "assert (",  # sözdizimi hatası
])
def test_anything_but_a_single_assert_is_not_assembled(answer):
    code, assembled = prompt.assemble_scaffold(case(), answer)
    assert assembled is False and code == answer


def test_non_scaffold_versions_render_unchanged():
    c = case()
    assert prompt.SCAFFOLD_PLACEHOLDER not in prompt.render(c, "pytest_v6")
