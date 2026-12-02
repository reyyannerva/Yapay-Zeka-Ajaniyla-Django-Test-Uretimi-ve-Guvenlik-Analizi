"""POST senaryoları için kural tabanlı üretilmiş Pytest testleri — H3-04 / Issue #30.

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

def test_sc_adm_003_post_admin_200(seeded_db, api_client):
    """SC-ADM-003 · POST /api/articles/4/publish/ · admin (admin; fixture ilişkisi: yonetici) · beklenen 200
    
    Beklenen davranış: Yönetici başkasının taslağını yayınlayabilir -> 200.
    Referans: ground_truth.json (PROJECT_REQUIREMENT, verified); kategori: AUTHORIZATION
    Endpoint: EP-ARTICLE-PUBLISH (article-publish), işlem: custom_action; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='admin'))
    url = reverse('article-publish', kwargs={'pk': 4})
    assert url == '/api/articles/4/publish/', route_message('SC-ADM-003', '/api/articles/4/publish/', url)
    response = api_client.post(url, format='json')
    assert response.status_code == 200, status_message('SC-ADM-003', 200, response, 'Yönetici başkasının taslağını yayınlayabilir -> 200.')

def test_sc_cfg_003_post_user_405(seeded_db, api_client):
    """SC-CFG-003 · POST /api/insecure/articles/ · user (alice; fixture ilişkisi: kimligi_dogrulanmis) · beklenen 405
    
    Beklenen davranış: Salt listeleme ucunda POST desteklenmez -> 405.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-INSECURE-ARTICLE-LIST (insecure-article-list), işlem: method_not_allowed; yan etki kuralı: count_unchanged
    Uyarı [UNKNOWN_PAYLOAD_FIELD]: Gövdede endpoint özetinde yazılabilir olarak tanımlanmamış alan var; alan gönderilir ancak yan etki kontrolüne katılmaz
    Uyarı [METHOD_NOT_IN_OPERATIONS]: POST bu endpoint'in işlemleri arasında yok; beklenen sonuç referanstan alınır
    """
    api_client.force_authenticate(user=User.objects.get(username='alice'))
    url = reverse('insecure-article-list')
    assert url == '/api/insecure/articles/', route_message('SC-CFG-003', '/api/insecure/articles/', url)
    before_count = model_count('catalog.Article')
    response = api_client.post(url, {'title': 'Başlık'}, format='json')
    assert response.status_code == 405, status_message('SC-CFG-003', 405, response, 'Salt listeleme ucunda POST desteklenmez -> 405.')
    after_count = model_count('catalog.Article')
    assert after_count == before_count, side_effect_message('SC-CFG-003', 'count_unchanged', before_count, after_count)

def test_sc_idv_001_post_user_400(seeded_db, api_client):
    """SC-IDV-001 · POST /api/articles/ · user (carol; fixture ilişkisi: kimligi_dogrulanmis) · beklenen 400
    
    Beklenen davranış: title null olamaz -> 400.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: INPUT_VALIDATION
    Endpoint: EP-ARTICLE-LIST (article-list), işlem: create; yan etki kuralı: count_unchanged
    """
    api_client.force_authenticate(user=User.objects.get(username='carol'))
    url = reverse('article-list')
    assert url == '/api/articles/', route_message('SC-IDV-001', '/api/articles/', url)
    before_count = model_count('catalog.Article')
    response = api_client.post(url, {'body': 'x', 'title': None}, format='json')
    assert response.status_code == 400, status_message('SC-IDV-001', 400, response, 'title null olamaz -> 400.')
    after_count = model_count('catalog.Article')
    assert after_count == before_count, side_effect_message('SC-IDV-001', 'count_unchanged', before_count, after_count)

def test_sc_idv_002_post_user_400(seeded_db, api_client):
    """SC-IDV-002 · POST /api/articles/ · user (carol; fixture ilişkisi: kimligi_dogrulanmis) · beklenen 400
    
    Beklenen davranış: title metin olmalı (liste) -> 400.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: INPUT_VALIDATION
    Endpoint: EP-ARTICLE-LIST (article-list), işlem: create; yan etki kuralı: count_unchanged
    """
    api_client.force_authenticate(user=User.objects.get(username='carol'))
    url = reverse('article-list')
    assert url == '/api/articles/', route_message('SC-IDV-002', '/api/articles/', url)
    before_count = model_count('catalog.Article')
    response = api_client.post(url, {'body': 'x', 'title': ['liste']}, format='json')
    assert response.status_code == 400, status_message('SC-IDV-002', 400, response, 'title metin olmalı (liste) -> 400.')
    after_count = model_count('catalog.Article')
    assert after_count == before_count, side_effect_message('SC-IDV-002', 'count_unchanged', before_count, after_count)

def test_sc_idv_003_post_user_400(seeded_db, api_client):
    """SC-IDV-003 · POST /api/articles/ · user (carol; fixture ilişkisi: kimligi_dogrulanmis) · beklenen 400
    
    Beklenen davranış: is_published geçerli bir mantıksal değer değil -> 400.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: INPUT_VALIDATION
    Endpoint: EP-ARTICLE-LIST (article-list), işlem: create; yan etki kuralı: count_unchanged
    """
    api_client.force_authenticate(user=User.objects.get(username='carol'))
    url = reverse('article-list')
    assert url == '/api/articles/', route_message('SC-IDV-003', '/api/articles/', url)
    before_count = model_count('catalog.Article')
    response = api_client.post(url, {'is_published': 'belki', 'title': 'Geçerli'}, format='json')
    assert response.status_code == 400, status_message('SC-IDV-003', 400, response, 'is_published geçerli bir mantıksal değer değil -> 400.')
    after_count = model_count('catalog.Article')
    assert after_count == before_count, side_effect_message('SC-IDV-003', 'count_unchanged', before_count, after_count)

def test_sc_idv_004_post_user_400(seeded_db, api_client):
    """SC-IDV-004 · POST /api/articles/ · user (carol; fixture ilişkisi: kimligi_dogrulanmis) · beklenen 400
    
    Beklenen davranış: Boş gövde: zorunlu title eksik -> 400.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: INPUT_VALIDATION
    Endpoint: EP-ARTICLE-LIST (article-list), işlem: create; yan etki kuralı: count_unchanged
    """
    api_client.force_authenticate(user=User.objects.get(username='carol'))
    url = reverse('article-list')
    assert url == '/api/articles/', route_message('SC-IDV-004', '/api/articles/', url)
    before_count = model_count('catalog.Article')
    response = api_client.post(url, {}, format='json')
    assert response.status_code == 400, status_message('SC-IDV-004', 400, response, 'Boş gövde: zorunlu title eksik -> 400.')
    after_count = model_count('catalog.Article')
    assert after_count == before_count, side_effect_message('SC-IDV-004', 'count_unchanged', before_count, after_count)

def test_sc_mas_001_post_user_201(seeded_db, api_client):
    """SC-MAS-001 · POST /api/articles/ · user (carol; fixture ilişkisi: kimligi_dogrulanmis) · beklenen 201
    
    Beklenen davranış: Salt okunur owner alanı yok sayılır; kayıt istekte bulunan adına oluşur -> 201.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: INPUT_VALIDATION
    Endpoint: EP-ARTICLE-LIST (article-list), işlem: create; yan etki kuralı: count_plus_one
    Uyarı [UNKNOWN_PAYLOAD_FIELD]: Gövdede endpoint özetinde yazılabilir olarak tanımlanmamış alan var; alan gönderilir ancak yan etki kontrolüne katılmaz
    """
    api_client.force_authenticate(user=User.objects.get(username='carol'))
    url = reverse('article-list')
    assert url == '/api/articles/', route_message('SC-MAS-001', '/api/articles/', url)
    before_count = model_count('catalog.Article')
    response = api_client.post(url, {'owner': 'alice', 'title': 'Sahiplik denemesi'}, format='json')
    assert response.status_code == 201, status_message('SC-MAS-001', 201, response, 'Salt okunur owner alanı yok sayılır; kayıt istekte bulunan adına oluşur -> 201.')
    after_count = model_count('catalog.Article')
    assert after_count == before_count + 1, side_effect_message('SC-MAS-001', 'count_plus_one', before_count + 1, after_count)

def test_sc_mas_002_post_admin_201(seeded_db, api_client):
    """SC-MAS-002 · POST /api/articles/ · admin (admin; fixture ilişkisi: yonetici) · beklenen 201
    
    Beklenen davranış: Salt okunur id/created_at yok sayılır -> 201.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: INPUT_VALIDATION
    Endpoint: EP-ARTICLE-LIST (article-list), işlem: create; yan etki kuralı: count_plus_one
    Uyarı [UNKNOWN_PAYLOAD_FIELD]: Gövdede endpoint özetinde yazılabilir olarak tanımlanmamış alan var; alan gönderilir ancak yan etki kontrolüne katılmaz
    """
    api_client.force_authenticate(user=User.objects.get(username='admin'))
    url = reverse('article-list')
    assert url == '/api/articles/', route_message('SC-MAS-002', '/api/articles/', url)
    before_count = model_count('catalog.Article')
    response = api_client.post(url, {'created_at': '2000-01-01T00:00:00Z', 'id': 999, 'title': 'Kimlik denemesi'}, format='json')
    assert response.status_code == 201, status_message('SC-MAS-002', 201, response, 'Salt okunur id/created_at yok sayılır -> 201.')
    after_count = model_count('catalog.Article')
    assert after_count == before_count + 1, side_effect_message('SC-MAS-002', 'count_plus_one', before_count + 1, after_count)

def test_sc_sta_002_post_owner_200(seeded_db, api_client):
    """SC-STA-002 · POST /api/articles/1/publish/ · owner (alice; fixture ilişkisi: kaynak_sahibi) · beklenen 200
    
    Beklenen davranış: Zaten yayınlanmış kaydı yeniden yayınlamak idempotenttir -> 200.
    Referans: ground_truth.json (PROJECT_REQUIREMENT, verified); kategori: AUTHORIZATION
    Endpoint: EP-ARTICLE-PUBLISH (article-publish), işlem: custom_action; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='alice'))
    url = reverse('article-publish', kwargs={'pk': 1})
    assert url == '/api/articles/1/publish/', route_message('SC-STA-002', '/api/articles/1/publish/', url)
    response = api_client.post(url, format='json')
    assert response.status_code == 200, status_message('SC-STA-002', 200, response, 'Zaten yayınlanmış kaydı yeniden yayınlamak idempotenttir -> 200.')

def test_sc_sta_003_post_user_404(seeded_db, api_client):
    """SC-STA-003 · POST /api/articles/999/publish/ · user (bob; fixture ilişkisi: belirlenemez) · beklenen 404
    
    Beklenen davranış: Var olmayan kaydı yayınlama 404.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-ARTICLE-PUBLISH (article-publish), işlem: custom_action; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='bob'))
    url = reverse('article-publish', kwargs={'pk': 999})
    assert url == '/api/articles/999/publish/', route_message('SC-STA-003', '/api/articles/999/publish/', url)
    response = api_client.post(url, format='json')
    assert response.status_code == 404, status_message('SC-STA-003', 404, response, 'Var olmayan kaydı yayınlama 404.')

def test_sc_tok_003_post_anonymous_401(seeded_db, api_client):
    """SC-TOK-003 · POST /api/insecure/articles/1/ · anonim · beklenen 401
    
    Beklenen davranış: Anonim istek, desteklenmeyen yöntemde bile önce 401 alır.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: AUTHENTICATION
    Endpoint: EP-INSECURE-ARTICLE-DETAIL (insecure-article-detail), işlem: method_not_allowed; yan etki kuralı: resource_unchanged
    Uyarı [METHOD_NOT_IN_OPERATIONS]: POST bu endpoint'in işlemleri arasında yok; beklenen sonuç referanstan alınır
    """
    url = reverse('insecure-article-detail', kwargs={'pk': 1})
    assert url == '/api/insecure/articles/1/', route_message('SC-TOK-003', '/api/insecure/articles/1/', url)
    before = snapshot('catalog.Article', 1, ['title', 'body', 'is_published'])
    response = api_client.post(url, format='json')
    assert response.status_code == 401, status_message('SC-TOK-003', 401, response, 'Anonim istek, desteklenmeyen yöntemde bile önce 401 alır.')
    after = snapshot('catalog.Article', 1, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-TOK-003', 'resource_unchanged', before, after)
