"""F-025: LLM testlerinin pytest assert mesajından gözlenen durum kodu (davranışsal bulgu kanıtı)."""
import pytest

from core.security_analysis import observed_from_failure

RESP = '\n +  where {o} = <Response status_code={o}, "application/json">.status_code'


@pytest.mark.parametrize("summary, expected_status, result", [
    # H3-04 kural tabanlı biçim değişmeden okunur
    ("AssertionError: [H304] scenario=X check=status expected=403 observed=200 | x", 403, (403, 200)),
    # LLM: assert response.status_code == 403 → gözlenen 204 yanıt nesnesinden
    ("assert 204 == 403" + RESP.format(o=204), 403, (403, 204)),
    # ters yazım: assert 403 == response.status_code
    ("assert 403 == 200" + RESP.format(o=200), 403, (403, 200)),
    # HttpResponse (Django görünümü)
    ("assert 200 == 401\n +  where 200 = <HttpResponse status_code=200, \"text/html\">.status_code", 401, (401, 200)),
])
def test_observed_status_is_read_from_evidence(summary, expected_status, result):
    assert observed_from_failure(summary, expected_status) == result


@pytest.mark.parametrize("summary, expected_status", [
    # model referanstan farklı beklenti yazmış: kanıt sayılmaz
    ("assert 204 == 400" + RESP.format(o=204), 403),
    # gözlenen değer yanıt nesnesinden gelmiyor (iki sabit veya başka değişken)
    ("assert 204 == 403", 403),
    ("assert 204 == 403\n +  where 204 = foo(1)", 403),
    # yanıt satırındaki iki sayı farklı: yanıt kanıtı değil
    ("assert 204 == 403\n +  where 204 = <Response status_code=200>", 403),
    # beklenen durum bilinmiyorsa yalnızca H3-04 biçimi okunur
    ("assert 204 == 403" + RESP.format(o=204), None),
    ("NameError: name 'User' is not defined", 403),
    ("", 403),
])
def test_no_evidence_no_observed_status(summary, expected_status):
    assert observed_from_failure(summary, expected_status) is None
