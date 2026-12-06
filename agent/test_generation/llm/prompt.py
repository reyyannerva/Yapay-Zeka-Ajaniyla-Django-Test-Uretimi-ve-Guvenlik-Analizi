"""Sürümlü prompt şablonları — H3-05 / Issue #31; Hafta 1–7 denetimi düzeltmeleri.

Sürümler (her biri ayrı ölçülür; ``render(case, version=...)``):
* ``pytest_v1`` — özgün tarihsel şablon (``prompt_v1.py``; değiştirilmez).
* ``pytest_v2`` — URL ve kimlik doğrulama satırı rota bilgisinden (aşağıdaki açıklama).
* ``pytest_v3`` — v2 + istek satırı ``response = ...`` atamasıyla birlikte verilir (v2'de istek satırı atamasız
  verildiği için model ``response`` tanımlamadan assert yazabiliyordu: NameError gerilemesi).
* ``pytest_v4`` — v3 + TEK ROLE ÖZGÜ bağlam: beklenen davranış yalnızca bu senaryonun aktörü için yazılır
  (referans metnindeki diğer rollerin beklentileri verilmez); aktörün kaynakla ilişkisi açıkça yazılır.
* ``pytest_v5_scaffold`` — v4 + tam kod iskeleti; model yalnızca durum kodu doğrulamasını tamamlar.
  **İskelet destekli LLM**: test mantığının büyük kısmı deterministiktir; doğrudan LLM olarak raporlanmaz.
* ``pytest_v6`` — PDQ-AI (Merve). v3/v4'ün ölçülmüş iki kök nedenine yönelik: (1) v3'te model "Gereksinimler"
  talimat cümlesini (``# Kimlik doğrulama satırı (varsa) … aynen yaz``) YORUM olarak kopyalayıp kimlik satırını
  atlıyordu (22 FAIL'in 21'i 401); (2) v4'te import başlığı yalnızca kural cümlesinde verildiği için atlanıyordu
  (35 ERROR, ``NameError: User/reverse``). v6'da ortam başlığı ve zorunlu satırlar talimat metni içermeyen iki kod
  bloğu olarak verilir; fonksiyon tanımını, satırların birleştirilmesini ve durum doğrulamasını model yazar. Bilgi
  içeriği v4 ile aynıdır (yapılandırılmış bağlam); iskelet (v5) değildir. Anonim aktörde kimlik satırı verilmez ve
  açıkça yasaklanır.

pytest_v2 ayrıntısı:

pytest_v1'den farklar (özgün metin ``prompt_v1.py``): URL ve kimlik doğrulama satırı gerçek rota bilgisinden
KOŞULLU üretilir (pk'sız rotada ``kwargs={"pk": None}`` talimatı verilmez; adlandırılmış/çoklu parametreler
desteklenir; url adı yoksa somut yol kullanılır) ve örnek uygulamaya özgü "makale" ifadesi kaldırılmıştır.

İsteme yalnızca ÜRETİM girdisi (metot, endpoint, rol, girdi, beklenen güvenli durum/davranış)
verilir. Cevap anahtarı meta (is_known_flaw, observed_flawed_status, dev/test ayrımı) KONMAZ.
"""
from __future__ import annotations

import ast
import json

from . import PROMPT_VERSION, PROMPT_VERSIONS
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
- İstek: {request_line}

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


_ROLE_TEXT = {
    "anonymous": "kimliği doğrulanmamış ziyaretçi (oturum açmamış)",
    "user": "oturum açmış sıradan kullanıcı; hedef kaynağın SAHİBİ DEĞİL",
    "owner": "oturum açmış kullanıcı; hedef kaynağın SAHİBİ",
    "admin": "oturum açmış yönetici (is_staff)",
}

_TEMPLATE_V4 = """\
Aşağıdaki kontrollü DRF uç noktası için TEK bir Pytest test fonksiyonu yaz.

Ortam (hazır verilenler):
- pytest-django kullanılır; modül başında `pytestmark = pytest.mark.django_db` bulunur.
- İki fixture hazırdır (conftest.py sağlar): `seeded_db` (projenin fixture verisini yükler; veritabanında
  yalnızca bu veriler vardır) ve `api_client` (DRF APIClient). Test fonksiyonu bu ikisini parametre olarak ALMALIDIR.
- Başka yardımcı fonksiyon veya fixture YOKTUR; kendin nesne veya kullanıcı oluşturma.

Bu testin TEK senaryosu:
- Senaryo kimliği: {scenario_id}
- Uç nokta: {http_method} {endpoint_path}
- Aktör: {actor}
- İstek gövdesi (JSON): {request_input}
- Bu aktör için BEKLENEN HTTP durum kodu: {expected_status}

Kod satırları (sırasıyla ve AYNEN yaz):
{code_lines}
- Son satır: `assert response.status_code == {expected_status}`

Kurallar:
- Fonksiyon adı tam olarak: {test_name}; parametreler: (seeded_db, api_client).
- Yalnızca BU aktörü test et: tek istek, tek durum kodu doğrulaması. Başka rolleri, başka kullanıcıları veya
  ikinci bir isteği EKLEME.
- Importlar: `import pytest`, `from django.contrib.auth.models import User`, `from django.urls import reverse`.
- SADECE Python kodunu TEK bir ```python kod bloğu içinde döndür. Başka hiçbir şey yazma.
"""

SCAFFOLD_PLACEHOLDER = "<DOĞRULAMA>"

#: v5 iskeleti (deterministik); istem metnine olduğu gibi gömülür ve yanıt birleştirmesinde yeniden kullanılır.
_SCAFFOLD_V5 = """\
import pytest
from django.contrib.auth.models import User
from django.urls import reverse

pytestmark = pytest.mark.django_db


def {test_name}(seeded_db, api_client):
{body}    <DOĞRULAMA>
"""

_TEMPLATE_V5 = """\
Aşağıdaki Pytest testindeki `<DOĞRULAMA>` yer tutucusunu, yanıtın durum kodunu doğrulayan TEK bir assert satırıyla
değiştir. Diğer satırları değiştirme.

Senaryo: {scenario_id} — {http_method} {endpoint_path}; aktör: {actor}; beklenen HTTP durum kodu: {expected_status}.

```python
{scaffold}```

SADECE tamamlanmış Python kodunu TEK bir ```python kod bloğu içinde döndür.
"""

_TEMPLATE_V6 = """\
Kontrollü bir Django REST Framework uç noktası için TEK bir Pytest test modülü yaz.

Senaryo {scenario_id}: {http_method} {endpoint_path}
Aktör: {actor}
İstek gövdesi (JSON): {request_input}
Bu aktör için beklenen HTTP durum kodu: {expected_status}

Ortam: `seeded_db` fixture'ı projenin verisini yükler; `api_client` bir DRF APIClient'tır. Başka fixture veya yardımcı
yoktur; nesne ya da kullanıcı oluşturma.{anonymous_note}

Modül bu başlıkla başlar:
```python
import pytest
from django.contrib.auth.models import User
from django.urls import reverse

pytestmark = pytest.mark.django_db
```

`{test_name}(seeded_db, api_client)` fonksiyonunun gövdesi şu satırları bu sırayla içerir:
```python
{code_lines}
```
Son satır, yanıtın durum kodunun {expected_status} olduğunu doğrulayan tek bir assert'tir.

Yalnızca tam modülü tek bir ```python kod bloğunda döndür. Yorum satırı veya açıklama yazma.
"""


def request_line(method: str, request_input) -> str:
    m = method.lower()
    if request_input and m not in ("get", "delete"):
        return f"response = api_client.{m}(url, {request_input!r}, format='json')"
    return f"response = api_client.{m}(url, format='json')"


def _actor(case) -> str:
    who = case.user_username or "anonim"
    text = _ROLE_TEXT.get(case.user_role, case.user_role)
    if case.user_role == "user" and not case.route_kwargs():
        text = "oturum açmış sıradan kullanıcı (yönetici değil)"  # koleksiyon ucunda sahiplik yok
    return f"{text} — kullanıcı adı: {who}"


def _code_lines(case) -> list[str]:
    lines = []
    if case.user_username:
        call = "force_login(User.objects.get(username={u!r}))" if case.session_login \
            else "force_authenticate(user=User.objects.get(username={u!r}))"
        lines.append("api_client." + call.format(u=case.user_username))
    lines.append(url_line(case.url_name, case.route_kwargs(), case.endpoint_path))
    lines.append(request_line(case.http_method, case.request_input))
    return lines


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


def render(case: Case, version: str | None = None) -> str:
    version = version or PROMPT_VERSION
    if version == "pytest_v1":
        from .prompt_v1 import render as render_v1
        return render_v1(case)
    if version not in PROMPT_VERSIONS:
        raise ValueError(f"Bilinmeyen prompt sürümü: {version}")
    f = case.prompt_fields()
    body = json.dumps(f["request_input"], ensure_ascii=False) if f["request_input"] else "(gövde yok)"
    if version in ("pytest_v4", "pytest_v5_scaffold", "pytest_v6"):
        lines = _code_lines(case)
        common = dict(scenario_id=f["scenario_id"], http_method=f["http_method"], endpoint_path=f["endpoint_path"],
                      actor=_actor(case), expected_status=f["expected_status"], test_name=test_name(f["scenario_id"]))
        if version == "pytest_v6":
            note = ("" if case.user_username else
                    "\nBu istek ANONİMDİR: force_authenticate veya force_login satırı YAZMA.")
            return _TEMPLATE_V6.format(request_input=body, code_lines="\n".join(lines), anonymous_note=note, **common)
        if version == "pytest_v4":
            return _TEMPLATE_V4.format(request_input=body, code_lines="\n".join(f"- `{x}`" for x in lines), **common)
        return _TEMPLATE_V5.format(scaffold=scaffold_module(case), **common)
    writable = json.dumps(f["writable_fields"], ensure_ascii=False) if f["writable_fields"] else "(yok)"
    request = (f"`{request_line(f['http_method'], f['request_input'])}` (bu satırı AYNEN kullan)"
               if version == "pytest_v3" else
               f'`api_client.{f["http_method"].lower()}(url, <gövde>, format="json")` (GET/DELETE\'te gövde gönderilmez).')
    return _TEMPLATE.format(
        url_line=url_line(f["url_name"], case.route_kwargs(), f["endpoint_path"]),
        auth_line=auth_line(f["user_username"], case.session_login),
        request_line=request,
        endpoint_path=f["endpoint_path"],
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


def scaffold_module(case: Case) -> str:
    """pytest_v5_scaffold'un deterministik iskeleti (``<DOĞRULAMA>`` yer tutucusuyla)."""
    body = "".join(f"    {x}\n" for x in _code_lines(case))
    return _SCAFFOLD_V5.format(test_name=test_name(case.prompt_fields()["scenario_id"]), body=body)


def assemble_scaffold(case: Case, code: str) -> tuple[str, bool]:
    """İskelet protokolü: model yalnızca yer tutucunun yerine geçen TEK assert ifadesini döndürdüyse onu iskelete
    yerleştirir ve ``(modül, True)`` döner. Başka her yanıt (tam modül dahil) değiştirilmeden ``(code, False)`` döner;
    geçersiz yanıt doğrulamada geçersiz kalır. Modelin katkısı yalnızca assert ifadesidir (iskelet destekli LLM)."""
    snippet = (code or "").strip()
    if not snippet:
        return code, False
    try:
        tree = ast.parse(snippet)
    except SyntaxError:
        return code, False
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.Assert) or "\n" in snippet:
        return code, False
    return scaffold_module(case).replace(SCAFFOLD_PLACEHOLDER, snippet), True


def version() -> str:
    return PROMPT_VERSION
