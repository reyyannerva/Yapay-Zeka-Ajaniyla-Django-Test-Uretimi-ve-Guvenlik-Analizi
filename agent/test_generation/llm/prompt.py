"""Prompt şablonu (pytest_v2) — H3-05 / Issue #31; Hafta 1–7 denetimi düzeltmesi.

pytest_v1'den farklar (özgün metin ``prompt_v1.py``): URL ve kimlik doğrulama satırı gerçek rota bilgisinden
KOŞULLU üretilir (pk'sız rotada ``kwargs={"pk": None}`` talimatı verilmez; adlandırılmış/çoklu parametreler
desteklenir; url adı yoksa somut yol kullanılır) ve örnek uygulamaya özgü "makale" ifadesi kaldırılmıştır.

İsteme yalnızca ÜRETİM girdisi (metot, endpoint, rol, girdi, beklenen güvenli durum/davranış)
verilir. Cevap anahtarı meta (is_known_flaw, observed_flawed_status, dev/test ayrımı) KONMAZ.
"""
from __future__ import annotations

import json

from . import PROMPT_VERSION
from .contracts import Case

SYSTEM = (
    "Sen bir yazılım test otomasyonu uzmanısın. Django REST Framework tabanlı KONTROLLÜ bir hedef "
    "uygulama için TEK bir çalıştırılabilir Pytest test fonksiyonu yazarsın. Yalnızca istenen "
    "kodu üretirsin; açıklama veya ek metin yazmazsın."
)

_TEMPLATE = """\
Aşağıdaki kontrollü DRF uç noktası için tek bir Pytest test fonksiyonu yaz.

Ortam (hazır verilenler):
- pytest-django kullanılır; modül başında `pytestmark = pytest.mark.django_db` bulunur.
- İki fixture hazırdır (conftest.py sağlar): `seeded_db` (projenin fixture verisini yükler; veritabanında
  yalnızca bu veriler vardır) ve `api_client` (DRF APIClient). Test fonksiyonu bu ikisini parametre olarak ALMALIDIR.
- Başka yardımcı fonksiyon veya fixture YOKTUR; kendin nesne oluşturma.
- Kimlik doğrulama satırı: {auth_line}
- URL (bu satırı AYNEN kullan): `{url_line}`
- İstek: `api_client.{method_lower}(url, <gövde>, format="json")` (GET/DELETE'te gövde gönderilmez).

Test edilecek durum:
- Senaryo kimliği: {scenario_id}
- HTTP metodu: {http_method}
- Uç nokta: {endpoint_path}
- Kullanıcı: {user_display} (rol: {user_role})
- İstek gövdesi (JSON): {request_input}
- Endpoint yazılabilir alanları: {writable_fields}
- BEKLENEN HTTP durum kodu: {expected_status}
- Beklenen davranış: {expected_behavior}

Gereksinimler:
- Fonksiyon adı tam olarak: {test_name}
- Parametreler: (seeded_db, api_client)
- Fonksiyonun ilk satırları, yukarıdaki kimlik doğrulama satırı (varsa) ve URL satırıdır; kodu aynen yaz.
- İsteği gönder ve `assert response.status_code == {expected_status}` ile doğrula.
- Importlar: `import pytest`, `from django.contrib.auth.models import User`, `from django.urls import reverse`.
- Modül başında `pytestmark = pytest.mark.django_db` bulunsun.
- SADECE Python kodunu TEK bir ```python kod bloğu içinde döndür. Başka hiçbir şey yazma.
"""


def url_line(url_name: str | None, url_kwargs: dict, endpoint_path: str) -> str:
    """Testin kullanacağı URL satırı. Parametre uydurulmaz: yalnızca rota çözümlemesinden gelen adlar kullanılır;
    url adı bilinmiyorsa referanstaki somut yol yazılır."""
    if url_name:
        if url_kwargs:
            return f"url = reverse({url_name!r}, kwargs={url_kwargs!r})"
        if "{" not in endpoint_path:
            return f"url = reverse({url_name!r})"
    return f"url = {endpoint_path!r}"


def auth_line(username: str | None, session_login: bool) -> str:
    if not username:
        return "YOK (bu istek ANONİM; force_authenticate veya force_login YAZMA)."
    call = "force_login(User.objects.get(username={u!r}))" if session_login \
        else "force_authenticate(user=User.objects.get(username={u!r}))"
    return "(bu satırı AYNEN kullan) `api_client." + call.format(u=username) + "`"


def test_name(scenario_id: str) -> str:
    return "test_" + scenario_id.lower().replace("-", "_")


def render(case: Case) -> str:
    f = case.prompt_fields()
    body = json.dumps(f["request_input"], ensure_ascii=False) if f["request_input"] else "(gövde yok)"
    writable = json.dumps(f["writable_fields"], ensure_ascii=False) if f["writable_fields"] else "(yok)"
    return _TEMPLATE.format(
        url_line=url_line(f["url_name"], case.route_kwargs(), f["endpoint_path"]),
        auth_line=auth_line(f["user_username"], case.session_login),
        endpoint_path=f["endpoint_path"],
        method_lower=f["http_method"].lower(),
        scenario_id=f["scenario_id"],
        http_method=f["http_method"],
        user_display=f["user_username"] or "anonim",
        user_role=f["user_role"],
        request_input=body,
        writable_fields=writable,
        expected_status=f["expected_status"],
        expected_behavior=f["expected_behavior"],
        test_name=test_name(f["scenario_id"]),
    )


def version() -> str:
    return PROMPT_VERSION
