"""PDQ-AI (Aşama D-9): üretilen kod politikasının atlatma yollarına karşı negatif/pozitif testler.

v1 izin listesi yalnızca içe aktarılan **modül yolunu** denetliyordu. İzin verilen bir modülün yeniden dışa
aktardığı tehlikeli modül/çağrılar (``from django.conf import os``, ``rest_framework.settings.import_from_string``)
ve izinli bir kökten başlayan öznitelik zincirleri (``django.utils.module_loading.import_string``) denetimden
geçiyordu; gerçek Django 5.2 / DRF ortamında bunlar ``os.system`` gibi yeteneklere ulaşıyor (denetimde doğrulandı).
"""
import pytest

from agent.test_generation.validation.contracts import ValidationOutcome
from agent.test_generation.validation.policy import POLICY_VERSION, check_policy
from agent.test_generation.validation.service import validate_generated_test

HEAD = "import pytest\nfrom django.contrib.auth.models import User\nfrom django.urls import reverse\n\n" \
       "pytestmark = pytest.mark.django_db\n\n\n"


def rules(code: str) -> set[str]:
    return {i.message.split("]")[0].lstrip("[") for i in check_policy(code)}


@pytest.mark.parametrize("code, rule", [
    # İzinli modülün yeniden dışa aktardığı tehlikeli modüller
    ("from django.conf import os\n" + HEAD + "def test_x():\n    os.system('id')\n", "IMPORT_NOT_ALLOWED"),
    ("from django.utils.autoreload import subprocess\n" + HEAD + "def test_x():\n    subprocess.run(['id'])\n",
     "IMPORT_NOT_ALLOWED"),
    ("from django.conf import sys as s\n" + HEAD + "def test_x():\n    s.modules\n", "IMPORT_NOT_ALLOWED"),
    ("from rest_framework.compat import importlib\n" + HEAD + "def test_x():\n    pass\n", "IMPORT_NOT_ALLOWED"),
    # İzinli modüldeki dinamik içe aktarma / komut çağrıları
    ("from rest_framework.settings import import_from_string\n" + HEAD
     + "def test_x():\n    import_from_string('os.system', 'x')('id')\n", "IMPORT_NOT_ALLOWED"),
    ("from rest_framework.settings import perform_import as p\n" + HEAD + "def test_x():\n    p('os.system', 'x')\n",
     "IMPORT_NOT_ALLOWED"),
    ("from django.utils.module_loading import import_string\n" + HEAD + "def test_x():\n    pass\n",
     "IMPORT_NOT_ALLOWED"),
    ("from django.apps import apps\n" + HEAD + "def test_x():\n    apps.get_app_config('auth').module.os\n",
     "DANGEROUS_ATTRIBUTE"),
    # İzinli kökten öznitelik zinciri
    ("import django.utils\n" + HEAD + "def test_x():\n    django.utils.module_loading.import_string('os.system')\n",
     "DANGEROUS_ATTRIBUTE"),
    ("import django\n" + HEAD + "def test_x():\n    django.core.management.call_command('flush')\n",
     "DANGEROUS_ATTRIBUTE"),
    ("import json\n" + HEAD + "def test_x():\n    json.decoder.re.sys.modules\n", "DANGEROUS_ATTRIBUTE"),
    # Nesne üzerinden dosya sistemi / ortam
    ("from django.conf import settings\n" + HEAD
     + "def test_x():\n    settings.BASE_DIR.joinpath('x.py').write_text('x')\n", "DANGEROUS_ATTRIBUTE"),
    ("from django.conf import settings\n" + HEAD + "def test_x():\n    settings.BASE_DIR.joinpath('a').unlink()\n",
     "DANGEROUS_ATTRIBUTE"),
    # Biçim dizgesiyle dunder erişimi (getattr yasağını dolanır)
    (HEAD + "def test_x():\n    '{0.__class__.__mro__}'.format(1)\n", "DUNDER_FORMAT"),
    # Koşucu/hedef davranışını değiştiren fikstürler
    (HEAD + "def test_x(monkeypatch):\n    monkeypatch.setattr('a.b', 1)\n", "RESULT_MANIPULATION"),
    (HEAD + "def test_x(pytester):\n    pytester.run('id')\n", "RUNNER_HOOK"),
    (HEAD + "def test_x(pytestconfig):\n    pass\n", "RUNNER_HOOK"),
    (HEAD + "def test_x(request):\n    request.config.pluginmanager.register(object())\n", "RUNNER_HOOK"),
    (HEAD + "def test_x(request):\n    request.getfixturevalue('monkeypatch')\n", "RUNNER_HOOK"),
])
def test_bypass_routes_are_rejected(code, rule):
    assert rule in rules(code)
    result = validate_generated_test(code)
    assert result.outcome == ValidationOutcome.INVALID and not result.execution_ready
    assert result.repair_count == 0


@pytest.mark.parametrize("snippet", [
    # Meşru DRF/Django test kalıpları politikaya takılmamalı (yanlış pozitif yok).
    "response = api_client.post(reverse('talep-list'), {'baslik': 'x'}, format='json')\n"
    "    assert response.status_code == 201",
    "response = api_client.get(reverse('talep-detail', kwargs={'pk': 1}))\n    assert response.data['id'] == 1",
    "data = json.loads(response.content.decode())\n    assert data == {}",
    "assert User.objects.filter(username='u1').exists()",
    "assert response['Content-Type'].startswith('application/json')",
    "assert 'detail' in response.json()",
    "assert response.status_code == HTTPStatus.FORBIDDEN",
    "msg = 'Beklenen {} ama {}'.format(200, response.status_code)\n    assert response.status_code == 200, msg",
    "assert response.data['os'] == 'linux'",
    "url = reverse('talep-list') + '?path=x'\n    assert url",
])
def test_legitimate_patterns_still_pass(snippet):
    code = (HEAD + "import json\nfrom http import HTTPStatus\n\n"
            "def test_x(seeded_db, api_client, settings, django_user_model, request):\n"
            "    response = api_client.get('/api/x/')\n    " + snippet + "\n")
    assert check_policy(code) == []


def test_policy_version_is_bumped():
    assert POLICY_VERSION == "generated_code_policy_v2"
