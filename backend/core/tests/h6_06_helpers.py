"""H6-06 / Issue #50 test yardımcıları: ikinci kontrollü proje (kütüphane API'si), onun bağımsız referansı ve
sahte (test double) LLM istemcisi. Sahte istemci **gerçek sağlayıcı çağrısı değildir**; yalnızca hata/fallback ve
kalıcılık yollarını ağ/kota harcamadan sınamak içindir."""
from __future__ import annotations

import hashlib
import json
import re

from django.core.files.base import ContentFile

from core.generation.providers import LLMCompletion
from core.models import Project

from .conftest import make_project
from .h6_02_helpers import REQS
from .h6_07_helpers import AST_PROJECTS, zip_dir

KUTUPHANE = AST_PROJECTS / "kutuphane_api"
KUTUPHANE_REFERENCE = AST_PROJECTS / "references" / "kutuphane_api.json"
SAMPLE_REFERENCE = AST_PROJECTS / "references" / "sample_app.json"


def reference_items(path=KUTUPHANE_REFERENCE) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def archive_project(owner, data: bytes, name: str = "kaynak.zip") -> Project:
    return make_project(owner, source_type=Project.SourceType.ARCHIVE, source_directory=None,
                        source_archive=ContentFile(data, name=name),
                        archive_sha256=hashlib.sha256(data).hexdigest())


def kutuphane_project(owner, prefix: str = "") -> Project:
    return archive_project(owner, zip_dir(KUTUPHANE, prefix))


def upload_references(api, project_id: int, items: list[dict]) -> list[dict]:
    """Referans JSON'unu frontend'in yaptığı gibi kayıt kayıt API'ye yazar (JSON_UPLOAD)."""
    out = []
    for item in items:
        resp = api.post(REQS, {**item, "project": project_id, "source": "JSON_UPLOAD"}, format="json")
        assert resp.status_code == 201, resp.json()
        out.append(resp.json())
    return out


_FIELD = {k: re.compile(rf"^- {re.escape(label)}: (.+)$", re.M) for k, label in {
    "method": "HTTP metodu", "url_name": "reverse url adı", "pk": "pk", "user": "Kullanıcı",
    "status": "BEKLENEN HTTP durum kodu"}.items()}
_NAME = re.compile(r"Fonksiyon adı tam olarak: (\w+)")


def scripted_test(prompt: str, *, broken: bool = False, fenced_prose: bool = False) -> str:
    """İstemdeki alanlardan, istenen biçimde tek bir Pytest testi yazar (iyi davranan model taklidi)."""
    f = {k: rx.search(prompt).group(1).strip() for k, rx in _FIELD.items()}
    name = _NAME.search(prompt).group(1)
    user = f["user"].split(" (rol")[0]
    url = (f'reverse("{f["url_name"]}", kwargs={{"pk": {f["pk"]}}})' if f["pk"] != "None"
           else f'reverse("{f["url_name"]}")')
    auth = "" if user == "anonim" else f'    api_client.force_authenticate(user=User.objects.get(username="{user}"))\n'
    body = ("import pytest\nfrom django.contrib.auth.models import User\nfrom django.urls import reverse\n\n"
            "pytestmark = pytest.mark.django_db\n\n\n"
            f"def {name}(seeded_db, api_client):\n{auth}    url = {url}\n"
            f'    response = api_client.{f["method"].lower()}(url, format="json")\n'
            f'    assert response.status_code == {f["status"]}\n')
    if broken:
        body = body.replace("def ", "def (", 1)
    if fenced_prose:
        return f"İşte test:\n{body}"  # çitsiz düz metin önsözü: ayıklayıcı temizlemez, H6-04 onarır
    return f"```python\n{body}```"


class ScriptedClient:
    """``LLMClient`` yerine geçen sahte istemci (mock). Gerçek çağrı olarak raporlanmaz."""

    def __init__(self, *, raises=None, broken=False, fenced_prose=False, model="openai/gpt-oss-120b"):
        self.raises, self.broken, self.fenced_prose, self.model = raises, broken, fenced_prose, model
        self.prompts: list[str] = []

    def complete(self, system, user):
        self.prompts.append(user)
        if self.raises is not None:
            raise self.raises
        return LLMCompletion(text=scripted_test(user, broken=self.broken, fenced_prose=self.fenced_prose),
                             provider="GROQ", model=self.model, prompt_tokens=100, completion_tokens=50,
                             latency_ms=5)
