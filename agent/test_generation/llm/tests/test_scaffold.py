"""pytest_v5_scaffold deterministik birleştirme testleri."""
import pytest

from agent.test_generation.llm import prompt, scaffold
from agent.test_generation.llm.tests.test_prompt_routes import case


def test_scaffold_matches_the_prompt_code_block_exactly():
    c = case(http_method="POST", endpoint_path="/api/x/", url_name="x-list", url_kwargs={},
             request_input={"a": 1}, expected_secure_status=201)
    text = prompt.render(c, "pytest_v5_scaffold")
    block = text.split("```python\n", 1)[1].split("```", 1)[0]
    assert block == prompt.scaffold_code(c)


@pytest.mark.parametrize("code, status", [
    ("assert response.status_code == 201", 201),
    ("assert 403 == response.status_code\n", 403),
    ("    assert response.status_code == 404", 404),   # iskeletteki konumuyla girintili
])
def test_assertion_only(code, status):
    assert scaffold.assertion_only(code) == status


@pytest.mark.parametrize("code", [
    "",
    "assert response.status_code == 201, 'mesaj'",          # mesajlı assert
    "assert response.status_code != 201",                    # farklı işleç
    "assert response.status_code == 2010",                   # geçersiz durum kodu
    "assert response.status_code == '201'",                  # metin
    "assert response.json() == 201",                         # durum kodu değil
    "assert resp.status_code == 201",                        # başka ad
    "assert response.status_code == 201\nimport os",         # birden fazla ifade
    "x = 1",
    "def test_x():\n    assert response.status_code == 201",
    "assert response.status_code == __import__('os').getpid()",
])
def test_anything_else_is_left_untouched(code):
    sc = "def t(seeded_db, api_client):\n    response = 1\n    <DOĞRULAMA>\n"
    assert scaffold.complete(code, sc) == (code, False)


def test_complete_fills_placeholder_and_stays_valid_python():
    c = case(expected_secure_status=403)
    out, rendered = scaffold.complete("assert response.status_code == 403", prompt.scaffold_code(c))
    assert rendered and "<DOĞRULAMA>" not in out
    assert out.rstrip().endswith("    assert response.status_code == 403")
    compile(out, "t.py", "exec")


def test_full_model_output_is_not_rewritten():
    c = case(expected_secure_status=403)
    full = prompt.scaffold_code(c).replace("<DOĞRULAMA>", "assert response.status_code == 403")
    assert scaffold.complete(full, prompt.scaffold_code(c)) == (full, False)
