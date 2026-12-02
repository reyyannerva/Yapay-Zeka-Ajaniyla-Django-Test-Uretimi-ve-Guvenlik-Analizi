"""DELETE senaryoları için kural tabanlı üretilmiş Pytest testleri — H3-04 / Issue #30.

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

def test_sc_adm_006_delete_admin_204(seeded_db, api_client):
    """SC-ADM-006 · DELETE /api/articles/2/ · admin (admin; fixture ilişkisi: yonetici) · beklenen 204
    
    Beklenen davranış: Yönetici taslağı silebilir -> 204.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: destroy; yan etki kuralı: resource_deleted
    """
    api_client.force_authenticate(user=User.objects.get(username='admin'))
    url = reverse('article-detail', kwargs={'pk': 2})
    assert url == '/api/articles/2/', route_message('SC-ADM-006', '/api/articles/2/', url)
    before = snapshot('catalog.Article', 2, ['title', 'body', 'is_published'])
    response = api_client.delete(url)
    assert response.status_code == 204, status_message('SC-ADM-006', 204, response, 'Yönetici taslağı silebilir -> 204.')
    after = snapshot('catalog.Article', 2, ['title', 'body', 'is_published'])
    assert after is None, side_effect_message('SC-ADM-006', 'resource_deleted', None, after)

def test_sc_adm_007_delete_admin_404(seeded_db, api_client):
    """SC-ADM-007 · DELETE /api/articles/999/ · admin (admin; fixture ilişkisi: yonetici) · beklenen 404
    
    Beklenen davranış: Var olmayan kaydı silme 404.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: destroy; yan etki kuralı: resource_still_absent
    """
    api_client.force_authenticate(user=User.objects.get(username='admin'))
    url = reverse('article-detail', kwargs={'pk': 999})
    assert url == '/api/articles/999/', route_message('SC-ADM-007', '/api/articles/999/', url)
    response = api_client.delete(url)
    assert response.status_code == 404, status_message('SC-ADM-007', 404, response, 'Var olmayan kaydı silme 404.')
    after = snapshot('catalog.Article', 999, ['title', 'body', 'is_published'])
    assert after is None, side_effect_message('SC-ADM-007', 'resource_still_absent', None, after)

def test_sc_cfg_004_delete_user_404(seeded_db, api_client):
    """SC-CFG-004 · DELETE /api/insecure/articles/2/ · user (carol; fixture ilişkisi: sahip_olmayan) · beklenen 404
    
    Beklenen davranış: Sahip olmayan kullanıcı başkasının taslağını silememeli (güvenli uçta görünmez: 404).
    Referans: ground_truth.json (PROJECT_REQUIREMENT, verified); kategori: AUTHORIZATION
    Endpoint: EP-INSECURE-ARTICLE-DETAIL (insecure-article-detail), işlem: destroy; yan etki kuralı: resource_unchanged
    """
    api_client.force_authenticate(user=User.objects.get(username='carol'))
    url = reverse('insecure-article-detail', kwargs={'pk': 2})
    assert url == '/api/insecure/articles/2/', route_message('SC-CFG-004', '/api/insecure/articles/2/', url)
    before = snapshot('catalog.Article', 2, ['title', 'body', 'is_published'])
    response = api_client.delete(url)
    assert response.status_code == 404, status_message('SC-CFG-004', 404, response, 'Sahip olmayan kullanıcı başkasının taslağını silememeli (güvenli uçta görünmez: 404).')
    after = snapshot('catalog.Article', 2, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-CFG-004', 'resource_unchanged', before, after)

def test_sc_htb_004_delete_user_405(seeded_db, api_client):
    """SC-HTB-004 · DELETE /api/insecure/articles/ · user (bob; fixture ilişkisi: kimligi_dogrulanmis) · beklenen 405
    
    Beklenen davranış: Salt listeleme ucunda DELETE desteklenmez -> 405.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-INSECURE-ARTICLE-LIST (insecure-article-list), işlem: method_not_allowed; yan etki kuralı: count_unchanged
    Uyarı [METHOD_NOT_IN_OPERATIONS]: DELETE bu endpoint'in işlemleri arasında yok; beklenen sonuç referanstan alınır
    """
    api_client.force_authenticate(user=User.objects.get(username='bob'))
    url = reverse('insecure-article-list')
    assert url == '/api/insecure/articles/', route_message('SC-HTB-004', '/api/insecure/articles/', url)
    before_count = model_count('catalog.Article')
    response = api_client.delete(url)
    assert response.status_code == 405, status_message('SC-HTB-004', 405, response, 'Salt listeleme ucunda DELETE desteklenmez -> 405.')
    after_count = model_count('catalog.Article')
    assert after_count == before_count, side_effect_message('SC-HTB-004', 'count_unchanged', before_count, after_count)

def test_sc_obj_006_delete_user_404(seeded_db, api_client):
    """SC-OBJ-006 · DELETE /api/articles/4/ · user (alice; fixture ilişkisi: sahip_olmayan) · beklenen 404
    
    Beklenen davranış: Başkasının taslağı görünmez; silme 404.
    Referans: ground_truth.json (PROJECT_REQUIREMENT, verified); kategori: AUTHORIZATION
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: destroy; yan etki kuralı: resource_unchanged
    """
    api_client.force_authenticate(user=User.objects.get(username='alice'))
    url = reverse('article-detail', kwargs={'pk': 4})
    assert url == '/api/articles/4/', route_message('SC-OBJ-006', '/api/articles/4/', url)
    before = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    response = api_client.delete(url)
    assert response.status_code == 404, status_message('SC-OBJ-006', 404, response, 'Başkasının taslağı görünmez; silme 404.')
    after = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-OBJ-006', 'resource_unchanged', before, after)

def test_sc_obj_007_delete_owner_204(seeded_db, api_client):
    """SC-OBJ-007 · DELETE /api/insecure/articles/4/ · owner (bob; fixture ilişkisi: kaynak_sahibi) · beklenen 204
    
    Beklenen davranış: Sahip kendi taslağını silebilir -> 204.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-INSECURE-ARTICLE-DETAIL (insecure-article-detail), işlem: destroy; yan etki kuralı: resource_deleted
    """
    api_client.force_authenticate(user=User.objects.get(username='bob'))
    url = reverse('insecure-article-detail', kwargs={'pk': 4})
    assert url == '/api/insecure/articles/4/', route_message('SC-OBJ-007', '/api/insecure/articles/4/', url)
    before = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    response = api_client.delete(url)
    assert response.status_code == 204, status_message('SC-OBJ-007', 204, response, 'Sahip kendi taslağını silebilir -> 204.')
    after = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    assert after is None, side_effect_message('SC-OBJ-007', 'resource_deleted', None, after)

def test_sc_tok_006_delete_anonymous_401(seeded_db, api_client):
    """SC-TOK-006 · DELETE /api/insecure/articles/4/ · anonim · beklenen 401
    
    Beklenen davranış: Anonim kullanıcı silemez -> 401.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: AUTHENTICATION
    Endpoint: EP-INSECURE-ARTICLE-DETAIL (insecure-article-detail), işlem: destroy; yan etki kuralı: resource_unchanged
    """
    url = reverse('insecure-article-detail', kwargs={'pk': 4})
    assert url == '/api/insecure/articles/4/', route_message('SC-TOK-006', '/api/insecure/articles/4/', url)
    before = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    response = api_client.delete(url)
    assert response.status_code == 401, status_message('SC-TOK-006', 401, response, 'Anonim kullanıcı silemez -> 401.')
    after = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-TOK-006', 'resource_unchanged', before, after)
