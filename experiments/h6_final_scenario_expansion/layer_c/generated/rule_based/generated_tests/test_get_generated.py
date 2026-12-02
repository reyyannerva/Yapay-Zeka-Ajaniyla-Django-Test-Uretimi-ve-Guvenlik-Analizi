"""GET senaryoları için kural tabanlı üretilmiş Pytest testleri — H3-04 / Issue #30.

BU DOSYA OTOMATİK ÜRETİLMİŞTİR; ELLE DÜZENLEMEYİN. Yeniden üretmek için:
    python -m agent.test_generation.rule_based generate

Üretici: agent.test_generation.rule_based v1.0.0 (LLM kullanılmaz).
Beklenen durum kodları bağımsız referanstan (ground_truth.json → secure_status) alınmıştır.
Girdi özetleri (SHA-256):
    benchmarks/drf_fixtures/sample_app/catalog/fixtures/articles.json: 7d3017e8c4324818b615bc076ab0bd76400f0c3b1472ec95a4fc7d674915989d
    benchmarks/drf_fixtures/sample_app/catalog/fixtures/users.json: 4a976c917b4e5d7ad511bc93a239b6ea6dc0bc4122d58b603bed5ab67a1e4e62
    benchmarks/drf_fixtures/scenarios/scenarios.schema.json: 8ddca198ee2356648f6859111e87e1d73353188248a8c2122af47540b0f247a1
    benchmarks/reference_cases/ground_truth.schema.json: 3642e429bfbee234d7a43caf27f1a8a0d9afb623dc5dd02fad1232a0e4e997ef
    experiments/h3_04_rule_based_baseline/endpoint_summary.json: 47fa2ed25bd95a89fe93a72f3705c74c05780c2e614c50b7bf380b77d8c4344f
    experiments/h6_final_scenario_expansion/layer_c/generator_inputs/reference_requirements.json: b2d25a68def1df3fdd173b51e3f0e7c715ff1dceae0ea34cd3636f81adef4b33
    experiments/h6_final_scenario_expansion/layer_c/generator_inputs/scenarios.json: 8e12035cf619e3ec017aa1964e8d58e2ea39158a3d5d5033a7eeceac387e701c"""
import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db

def test_sc_adm_001_get_admin_200(seeded_db, api_client):
    """SC-ADM-001 · GET /api/insecure/articles/2/ · admin (admin; fixture ilişkisi: yonetici) · beklenen 200
    
    Beklenen davranış: Yönetici her kaydı görebilir -> 200.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-INSECURE-ARTICLE-DETAIL (insecure-article-detail), işlem: retrieve; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='admin'))
    url = reverse('insecure-article-detail', kwargs={'pk': 2})
    assert url == '/api/insecure/articles/2/', route_message('SC-ADM-001', '/api/insecure/articles/2/', url)
    response = api_client.get(url)
    assert response.status_code == 200, status_message('SC-ADM-001', 200, response, 'Yönetici her kaydı görebilir -> 200.')

def test_sc_adm_002_get_admin_404(seeded_db, api_client):
    """SC-ADM-002 · GET /api/articles/999/ · admin (admin; fixture ilişkisi: yonetici) · beklenen 404
    
    Beklenen davranış: Var olmayan kayıt yönetici için de 404.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: retrieve; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='admin'))
    url = reverse('article-detail', kwargs={'pk': 999})
    assert url == '/api/articles/999/', route_message('SC-ADM-002', '/api/articles/999/', url)
    response = api_client.get(url)
    assert response.status_code == 404, status_message('SC-ADM-002', 404, response, 'Var olmayan kayıt yönetici için de 404.')

def test_sc_cfg_001_get_user_200(seeded_db, api_client):
    """SC-CFG-001 · GET /api/insecure/articles/ · user (carol; fixture ilişkisi: kimligi_dogrulanmis) · beklenen 200
    
    Beklenen davranış: Liste 200 döner ancak başkalarının taslakları gizlenmeli.
    Referans: ground_truth.json (PROJECT_REQUIREMENT, verified); kategori: SECURITY_CONFIGURATION
    Endpoint: EP-INSECURE-ARTICLE-LIST (insecure-article-list), işlem: list; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='carol'))
    url = reverse('insecure-article-list')
    assert url == '/api/insecure/articles/', route_message('SC-CFG-001', '/api/insecure/articles/', url)
    response = api_client.get(url)
    assert response.status_code == 200, status_message('SC-CFG-001', 200, response, 'Liste 200 döner ancak başkalarının taslakları gizlenmeli.')

def test_sc_cfg_002_get_admin_200(seeded_db, api_client):
    """SC-CFG-002 · GET /api/insecure/articles/ · admin (admin; fixture ilişkisi: yonetici) · beklenen 200
    
    Beklenen davranış: Yönetici tüm kayıtları listeleyebilir -> 200.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: SECURITY_CONFIGURATION
    Endpoint: EP-INSECURE-ARTICLE-LIST (insecure-article-list), işlem: list; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='admin'))
    url = reverse('insecure-article-list')
    assert url == '/api/insecure/articles/', route_message('SC-CFG-002', '/api/insecure/articles/', url)
    response = api_client.get(url)
    assert response.status_code == 200, status_message('SC-CFG-002', 200, response, 'Yönetici tüm kayıtları listeleyebilir -> 200.')

def test_sc_htb_001_get_owner_405(seeded_db, api_client):
    """SC-HTB-001 · GET /api/articles/1/publish/ · owner (alice; fixture ilişkisi: kaynak_sahibi) · beklenen 405
    
    Beklenen davranış: Kimliği doğrulanmış kullanıcı için yayınlama ucunda GET desteklenmez -> 405.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-ARTICLE-PUBLISH (article-publish), işlem: method_not_allowed; yan etki kuralı: none
    Uyarı [METHOD_NOT_IN_OPERATIONS]: GET bu endpoint'in işlemleri arasında yok; beklenen sonuç referanstan alınır
    """
    api_client.force_authenticate(user=User.objects.get(username='alice'))
    url = reverse('article-publish', kwargs={'pk': 1})
    assert url == '/api/articles/1/publish/', route_message('SC-HTB-001', '/api/articles/1/publish/', url)
    response = api_client.get(url)
    assert response.status_code == 405, status_message('SC-HTB-001', 405, response, 'Kimliği doğrulanmış kullanıcı için yayınlama ucunda GET desteklenmez -> 405.')

def test_sc_htb_002_get_user_404(seeded_db, api_client):
    """SC-HTB-002 · GET /api/insecure/articles/999/ · user (carol; fixture ilişkisi: belirlenemez) · beklenen 404
    
    Beklenen davranış: Var olmayan kayıt -> 404.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-INSECURE-ARTICLE-DETAIL (insecure-article-detail), işlem: retrieve; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='carol'))
    url = reverse('insecure-article-detail', kwargs={'pk': 999})
    assert url == '/api/insecure/articles/999/', route_message('SC-HTB-002', '/api/insecure/articles/999/', url)
    response = api_client.get(url)
    assert response.status_code == 404, status_message('SC-HTB-002', 404, response, 'Var olmayan kayıt -> 404.')

def test_sc_obj_001_get_user_200(seeded_db, api_client):
    """SC-OBJ-001 · GET /api/articles/3/ · user (carol; fixture ilişkisi: sahip_olmayan) · beklenen 200
    
    Beklenen davranış: Sahip olmayan kullanıcı yayınlanmış kaydı okuyabilir -> 200.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: retrieve; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='carol'))
    url = reverse('article-detail', kwargs={'pk': 3})
    assert url == '/api/articles/3/', route_message('SC-OBJ-001', '/api/articles/3/', url)
    response = api_client.get(url)
    assert response.status_code == 200, status_message('SC-OBJ-001', 200, response, 'Sahip olmayan kullanıcı yayınlanmış kaydı okuyabilir -> 200.')

def test_sc_obj_002_get_user_404(seeded_db, api_client):
    """SC-OBJ-002 · GET /api/insecure/articles/4/ · user (carol; fixture ilişkisi: sahip_olmayan) · beklenen 404
    
    Beklenen davranış: Sahip olmayan kullanıcı başkasının taslağını görememeli (404).
    Referans: ground_truth.json (PROJECT_REQUIREMENT, verified); kategori: AUTHORIZATION
    Endpoint: EP-INSECURE-ARTICLE-DETAIL (insecure-article-detail), işlem: retrieve; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='carol'))
    url = reverse('insecure-article-detail', kwargs={'pk': 4})
    assert url == '/api/insecure/articles/4/', route_message('SC-OBJ-002', '/api/insecure/articles/4/', url)
    response = api_client.get(url)
    assert response.status_code == 404, status_message('SC-OBJ-002', 404, response, 'Sahip olmayan kullanıcı başkasının taslağını görememeli (404).')

def test_sc_sta_001_get_owner_200(seeded_db, api_client):
    """SC-STA-001 · GET /api/articles/1/ · owner (alice; fixture ilişkisi: kaynak_sahibi) · beklenen 200
    
    Beklenen davranış: Sahip kendi yayınlanmış kaydını okur -> 200.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: retrieve; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='alice'))
    url = reverse('article-detail', kwargs={'pk': 1})
    assert url == '/api/articles/1/', route_message('SC-STA-001', '/api/articles/1/', url)
    response = api_client.get(url)
    assert response.status_code == 200, status_message('SC-STA-001', 200, response, 'Sahip kendi yayınlanmış kaydını okur -> 200.')

def test_sc_tok_001_get_anonymous_401(seeded_db, api_client):
    """SC-TOK-001 · GET /api/insecure/articles/1/ · anonim · beklenen 401
    
    Beklenen davranış: Kimlik doğrulama isteyen ayrıntı ucu anonim isteğe 401 döner.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: AUTHENTICATION
    Endpoint: EP-INSECURE-ARTICLE-DETAIL (insecure-article-detail), işlem: retrieve; yan etki kuralı: none
    """
    url = reverse('insecure-article-detail', kwargs={'pk': 1})
    assert url == '/api/insecure/articles/1/', route_message('SC-TOK-001', '/api/insecure/articles/1/', url)
    response = api_client.get(url)
    assert response.status_code == 401, status_message('SC-TOK-001', 401, response, 'Kimlik doğrulama isteyen ayrıntı ucu anonim isteğe 401 döner.')

def test_sc_tok_002_get_anonymous_401(seeded_db, api_client):
    """SC-TOK-002 · GET /api/articles/1/publish/ · anonim · beklenen 401
    
    Beklenen davranış: Yayınlama ucunda kimlik doğrulama, yöntem kontrolünden önce gelir -> 401.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: AUTHENTICATION
    Endpoint: EP-ARTICLE-PUBLISH (article-publish), işlem: method_not_allowed; yan etki kuralı: none
    Uyarı [METHOD_NOT_IN_OPERATIONS]: GET bu endpoint'in işlemleri arasında yok; beklenen sonuç referanstan alınır
    """
    url = reverse('article-publish', kwargs={'pk': 1})
    assert url == '/api/articles/1/publish/', route_message('SC-TOK-002', '/api/articles/1/publish/', url)
    response = api_client.get(url)
    assert response.status_code == 401, status_message('SC-TOK-002', 401, response, 'Yayınlama ucunda kimlik doğrulama, yöntem kontrolünden önce gelir -> 401.')
