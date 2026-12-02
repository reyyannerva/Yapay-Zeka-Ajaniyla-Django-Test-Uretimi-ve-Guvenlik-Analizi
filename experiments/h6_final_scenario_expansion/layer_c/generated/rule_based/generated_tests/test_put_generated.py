"""PUT senaryoları için kural tabanlı üretilmiş Pytest testleri — H3-04 / Issue #30.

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

def test_sc_adm_004_put_admin_200(seeded_db, api_client):
    """SC-ADM-004 · PUT /api/articles/4/ · admin (admin; fixture ilişkisi: yonetici) · beklenen 200
    
    Beklenen davranış: Yönetici taslağı tam güncelleyebilir -> 200.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: update; yan etki kuralı: update_applied
    """
    api_client.force_authenticate(user=User.objects.get(username='admin'))
    url = reverse('article-detail', kwargs={'pk': 4})
    assert url == '/api/articles/4/', route_message('SC-ADM-004', '/api/articles/4/', url)
    before = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    response = api_client.put(url, {'body': 'b', 'title': 'Yönetici düzeltmesi'}, format='json')
    assert response.status_code == 200, status_message('SC-ADM-004', 200, response, 'Yönetici taslağı tam güncelleyebilir -> 200.')
    after = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    observed = {key: after[key] for key in ['body', 'title']} if after else None
    assert observed == {'body': 'b', 'title': 'Yönetici düzeltmesi'}, side_effect_message('SC-ADM-004', 'update_applied', {'body': 'b', 'title': 'Yönetici düzeltmesi'}, observed)

def test_sc_htb_003_put_owner_405(seeded_db, api_client):
    """SC-HTB-003 · PUT /api/articles/1/publish/ · owner (alice; fixture ilişkisi: kaynak_sahibi) · beklenen 405
    
    Beklenen davranış: Yayınlama ucunda PUT desteklenmez -> 405.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-ARTICLE-PUBLISH (article-publish), işlem: method_not_allowed; yan etki kuralı: resource_unchanged
    Uyarı [METHOD_NOT_IN_OPERATIONS]: PUT bu endpoint'in işlemleri arasında yok; beklenen sonuç referanstan alınır
    """
    api_client.force_authenticate(user=User.objects.get(username='alice'))
    url = reverse('article-publish', kwargs={'pk': 1})
    assert url == '/api/articles/1/publish/', route_message('SC-HTB-003', '/api/articles/1/publish/', url)
    before = snapshot('catalog.Article', 1, [])
    response = api_client.put(url, format='json')
    assert response.status_code == 405, status_message('SC-HTB-003', 405, response, 'Yayınlama ucunda PUT desteklenmez -> 405.')
    after = snapshot('catalog.Article', 1, [])
    assert after == before, side_effect_message('SC-HTB-003', 'resource_unchanged', before, after)

def test_sc_idv_005_put_owner_400(seeded_db, api_client):
    """SC-IDV-005 · PUT /api/articles/1/ · owner (alice; fixture ilişkisi: kaynak_sahibi) · beklenen 400
    
    Beklenen davranış: Sahip boş title ile tam güncelleme yapamaz -> 400.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: INPUT_VALIDATION
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: update; yan etki kuralı: resource_unchanged
    """
    api_client.force_authenticate(user=User.objects.get(username='alice'))
    url = reverse('article-detail', kwargs={'pk': 1})
    assert url == '/api/articles/1/', route_message('SC-IDV-005', '/api/articles/1/', url)
    before = snapshot('catalog.Article', 1, ['title', 'body', 'is_published'])
    response = api_client.put(url, {'body': 'x', 'title': ''}, format='json')
    assert response.status_code == 400, status_message('SC-IDV-005', 400, response, 'Sahip boş title ile tam güncelleme yapamaz -> 400.')
    after = snapshot('catalog.Article', 1, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-IDV-005', 'resource_unchanged', before, after)

def test_sc_idv_006_put_owner_400(seeded_db, api_client):
    """SC-IDV-006 · PUT /api/articles/3/ · owner (bob; fixture ilişkisi: kaynak_sahibi) · beklenen 400
    
    Beklenen davranış: Geçersiz mantıksal değer içeren tam güncelleme -> 400.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: INPUT_VALIDATION
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: update; yan etki kuralı: resource_unchanged
    """
    api_client.force_authenticate(user=User.objects.get(username='bob'))
    url = reverse('article-detail', kwargs={'pk': 3})
    assert url == '/api/articles/3/', route_message('SC-IDV-006', '/api/articles/3/', url)
    before = snapshot('catalog.Article', 3, ['title', 'body', 'is_published'])
    response = api_client.put(url, {'body': 'x', 'is_published': 'evet', 'title': 'Yeni'}, format='json')
    assert response.status_code == 400, status_message('SC-IDV-006', 400, response, 'Geçersiz mantıksal değer içeren tam güncelleme -> 400.')
    after = snapshot('catalog.Article', 3, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-IDV-006', 'resource_unchanged', before, after)

def test_sc_idv_007_put_admin_400(seeded_db, api_client):
    """SC-IDV-007 · PUT /api/articles/2/ · admin (admin; fixture ilişkisi: yonetici) · beklenen 400
    
    Beklenen davranış: Yönetici bile 200 karakter sınırını aşan title yazamaz -> 400.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: INPUT_VALIDATION
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: update; yan etki kuralı: resource_unchanged
    """
    api_client.force_authenticate(user=User.objects.get(username='admin'))
    url = reverse('article-detail', kwargs={'pk': 2})
    assert url == '/api/articles/2/', route_message('SC-IDV-007', '/api/articles/2/', url)
    before = snapshot('catalog.Article', 2, ['title', 'body', 'is_published'])
    response = api_client.put(url, {'body': 'x', 'title': 'BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB'}, format='json')
    assert response.status_code == 400, status_message('SC-IDV-007', 400, response, 'Yönetici bile 200 karakter sınırını aşan title yazamaz -> 400.')
    after = snapshot('catalog.Article', 2, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-IDV-007', 'resource_unchanged', before, after)

def test_sc_mas_003_put_owner_200(seeded_db, api_client):
    """SC-MAS-003 · PUT /api/articles/1/ · owner (alice; fixture ilişkisi: kaynak_sahibi) · beklenen 200
    
    Beklenen davranış: Tam güncellemede owner devri yok sayılır -> 200.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: INPUT_VALIDATION
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: update; yan etki kuralı: update_applied
    Uyarı [UNKNOWN_PAYLOAD_FIELD]: Gövdede endpoint özetinde yazılabilir olarak tanımlanmamış alan var; alan gönderilir ancak yan etki kontrolüne katılmaz
    """
    api_client.force_authenticate(user=User.objects.get(username='alice'))
    url = reverse('article-detail', kwargs={'pk': 1})
    assert url == '/api/articles/1/', route_message('SC-MAS-003', '/api/articles/1/', url)
    before = snapshot('catalog.Article', 1, ['title', 'body', 'is_published'])
    response = api_client.put(url, {'body': 'b', 'owner': 'bob', 'title': 'Başlık'}, format='json')
    assert response.status_code == 200, status_message('SC-MAS-003', 200, response, 'Tam güncellemede owner devri yok sayılır -> 200.')
    after = snapshot('catalog.Article', 1, ['title', 'body', 'is_published'])
    observed = {key: after[key] for key in ['body', 'title']} if after else None
    assert observed == {'body': 'b', 'title': 'Başlık'}, side_effect_message('SC-MAS-003', 'update_applied', {'body': 'b', 'title': 'Başlık'}, observed)

def test_sc_mas_004_put_owner_200(seeded_db, api_client):
    """SC-MAS-004 · PUT /api/articles/4/ · owner (bob; fixture ilişkisi: kaynak_sahibi) · beklenen 200
    
    Beklenen davranış: Tam güncellemede id değiştirilemez (yok sayılır) -> 200.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: INPUT_VALIDATION
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: update; yan etki kuralı: update_applied
    Uyarı [UNKNOWN_PAYLOAD_FIELD]: Gövdede endpoint özetinde yazılabilir olarak tanımlanmamış alan var; alan gönderilir ancak yan etki kontrolüne katılmaz
    """
    api_client.force_authenticate(user=User.objects.get(username='bob'))
    url = reverse('article-detail', kwargs={'pk': 4})
    assert url == '/api/articles/4/', route_message('SC-MAS-004', '/api/articles/4/', url)
    before = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    response = api_client.put(url, {'body': 'b', 'id': 1, 'title': 'Başlık'}, format='json')
    assert response.status_code == 200, status_message('SC-MAS-004', 200, response, 'Tam güncellemede id değiştirilemez (yok sayılır) -> 200.')
    after = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    observed = {key: after[key] for key in ['body', 'title']} if after else None
    assert observed == {'body': 'b', 'title': 'Başlık'}, side_effect_message('SC-MAS-004', 'update_applied', {'body': 'b', 'title': 'Başlık'}, observed)

def test_sc_obj_003_put_user_404(seeded_db, api_client):
    """SC-OBJ-003 · PUT /api/articles/2/ · user (bob; fixture ilişkisi: sahip_olmayan) · beklenen 404
    
    Beklenen davranış: Başkasının taslağı görünmez; güncelleme 404.
    Referans: ground_truth.json (PROJECT_REQUIREMENT, verified); kategori: AUTHORIZATION
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: update; yan etki kuralı: resource_unchanged
    """
    api_client.force_authenticate(user=User.objects.get(username='bob'))
    url = reverse('article-detail', kwargs={'pk': 2})
    assert url == '/api/articles/2/', route_message('SC-OBJ-003', '/api/articles/2/', url)
    before = snapshot('catalog.Article', 2, ['title', 'body', 'is_published'])
    response = api_client.put(url, {'body': 'b', 'title': 'Başlık'}, format='json')
    assert response.status_code == 404, status_message('SC-OBJ-003', 404, response, 'Başkasının taslağı görünmez; güncelleme 404.')
    after = snapshot('catalog.Article', 2, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-OBJ-003', 'resource_unchanged', before, after)

def test_sc_tok_004_put_anonymous_401(seeded_db, api_client):
    """SC-TOK-004 · PUT /api/insecure/articles/3/ · anonim · beklenen 401
    
    Beklenen davranış: Anonim kullanıcı güncelleyemez -> 401.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: AUTHENTICATION
    Endpoint: EP-INSECURE-ARTICLE-DETAIL (insecure-article-detail), işlem: update; yan etki kuralı: resource_unchanged
    """
    url = reverse('insecure-article-detail', kwargs={'pk': 3})
    assert url == '/api/insecure/articles/3/', route_message('SC-TOK-004', '/api/insecure/articles/3/', url)
    before = snapshot('catalog.Article', 3, ['title', 'body', 'is_published'])
    response = api_client.put(url, {'body': 'b', 'title': 'Başlık'}, format='json')
    assert response.status_code == 401, status_message('SC-TOK-004', 401, response, 'Anonim kullanıcı güncelleyemez -> 401.')
    after = snapshot('catalog.Article', 3, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-TOK-004', 'resource_unchanged', before, after)
