"""PATCH senaryoları için kural tabanlı üretilmiş Pytest testleri — H3-04 / Issue #30.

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

def test_sc_adm_005_patch_admin_200(seeded_db, api_client):
    """SC-ADM-005 · PATCH /api/insecure/articles/3/ · admin (admin; fixture ilişkisi: yonetici) · beklenen 200
    
    Beklenen davranış: Yönetici kısmi güncelleyebilir -> 200.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-INSECURE-ARTICLE-DETAIL (insecure-article-detail), işlem: partial_update; yan etki kuralı: partial_update_applied
    """
    api_client.force_authenticate(user=User.objects.get(username='admin'))
    url = reverse('insecure-article-detail', kwargs={'pk': 3})
    assert url == '/api/insecure/articles/3/', route_message('SC-ADM-005', '/api/insecure/articles/3/', url)
    before = snapshot('catalog.Article', 3, ['title', 'body', 'is_published'])
    response = api_client.patch(url, {'title': 'Başlık'}, format='json')
    assert response.status_code == 200, status_message('SC-ADM-005', 200, response, 'Yönetici kısmi güncelleyebilir -> 200.')
    after = snapshot('catalog.Article', 3, ['title', 'body', 'is_published'])
    expected_after = {**before, **{'title': 'Başlık'}}
    assert after == expected_after, side_effect_message('SC-ADM-005', 'partial_update_applied', expected_after, after)

def test_sc_idv_008_patch_owner_400(seeded_db, api_client):
    """SC-IDV-008 · PATCH /api/articles/2/ · owner (alice; fixture ilişkisi: kaynak_sahibi) · beklenen 400
    
    Beklenen davranış: Yalnızca boşluktan oluşan title kısmi güncellemede de reddedilir -> 400.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: INPUT_VALIDATION
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: partial_update; yan etki kuralı: resource_unchanged
    """
    api_client.force_authenticate(user=User.objects.get(username='alice'))
    url = reverse('article-detail', kwargs={'pk': 2})
    assert url == '/api/articles/2/', route_message('SC-IDV-008', '/api/articles/2/', url)
    before = snapshot('catalog.Article', 2, ['title', 'body', 'is_published'])
    response = api_client.patch(url, {'title': '   '}, format='json')
    assert response.status_code == 400, status_message('SC-IDV-008', 400, response, 'Yalnızca boşluktan oluşan title kısmi güncellemede de reddedilir -> 400.')
    after = snapshot('catalog.Article', 2, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-IDV-008', 'resource_unchanged', before, after)

def test_sc_idv_009_patch_owner_400(seeded_db, api_client):
    """SC-IDV-009 · PATCH /api/articles/4/ · owner (bob; fixture ilişkisi: kaynak_sahibi) · beklenen 400
    
    Beklenen davranış: Kısmi güncellemede geçersiz mantıksal değer -> 400.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: INPUT_VALIDATION
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: partial_update; yan etki kuralı: resource_unchanged
    """
    api_client.force_authenticate(user=User.objects.get(username='bob'))
    url = reverse('article-detail', kwargs={'pk': 4})
    assert url == '/api/articles/4/', route_message('SC-IDV-009', '/api/articles/4/', url)
    before = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    response = api_client.patch(url, {'is_published': 'belki'}, format='json')
    assert response.status_code == 400, status_message('SC-IDV-009', 400, response, 'Kısmi güncellemede geçersiz mantıksal değer -> 400.')
    after = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-IDV-009', 'resource_unchanged', before, after)

def test_sc_idv_010_patch_user_403(seeded_db, api_client):
    """SC-IDV-010 · PATCH /api/insecure/articles/3/ · user (alice; fixture ilişkisi: sahip_olmayan) · beklenen 403
    
    Beklenen davranış: Sahip olmayan kullanıcı başkasının kaydına doğrulama katmanına ulaşmadan 403 almalı.
    Referans: ground_truth.json (PROJECT_REQUIREMENT, verified); kategori: AUTHORIZATION
    Endpoint: EP-INSECURE-ARTICLE-DETAIL (insecure-article-detail), işlem: partial_update; yan etki kuralı: resource_unchanged
    """
    api_client.force_authenticate(user=User.objects.get(username='alice'))
    url = reverse('insecure-article-detail', kwargs={'pk': 3})
    assert url == '/api/insecure/articles/3/', route_message('SC-IDV-010', '/api/insecure/articles/3/', url)
    before = snapshot('catalog.Article', 3, ['title', 'body', 'is_published'])
    response = api_client.patch(url, {'title': ''}, format='json')
    assert response.status_code == 403, status_message('SC-IDV-010', 403, response, 'Sahip olmayan kullanıcı başkasının kaydına doğrulama katmanına ulaşmadan 403 almalı.')
    after = snapshot('catalog.Article', 3, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-IDV-010', 'resource_unchanged', before, after)

def test_sc_mas_005_patch_owner_200(seeded_db, api_client):
    """SC-MAS-005 · PATCH /api/articles/2/ · owner (alice; fixture ilişkisi: kaynak_sahibi) · beklenen 200
    
    Beklenen davranış: Yalnızca salt okunur alan içeren kısmi güncelleme etkisizdir -> 200.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: INPUT_VALIDATION
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: partial_update; yan etki kuralı: partial_update_applied
    Uyarı [UNKNOWN_PAYLOAD_FIELD]: Gövdede endpoint özetinde yazılabilir olarak tanımlanmamış alan var; alan gönderilir ancak yan etki kontrolüne katılmaz
    """
    api_client.force_authenticate(user=User.objects.get(username='alice'))
    url = reverse('article-detail', kwargs={'pk': 2})
    assert url == '/api/articles/2/', route_message('SC-MAS-005', '/api/articles/2/', url)
    response = api_client.patch(url, {'created_at': '2000-01-01T00:00:00Z', 'owner': 'carol'}, format='json')
    assert response.status_code == 200, status_message('SC-MAS-005', 200, response, 'Yalnızca salt okunur alan içeren kısmi güncelleme etkisizdir -> 200.')

def test_sc_mas_006_patch_user_403(seeded_db, api_client):
    """SC-MAS-006 · PATCH /api/insecure/articles/3/ · user (carol; fixture ilişkisi: sahip_olmayan) · beklenen 403
    
    Beklenen davranış: Sahip olmayan kullanıcı sahiplik alanı göndererek başkasının kaydını değiştiremez (403).
    Referans: ground_truth.json (PROJECT_REQUIREMENT, verified); kategori: AUTHORIZATION
    Endpoint: EP-INSECURE-ARTICLE-DETAIL (insecure-article-detail), işlem: partial_update; yan etki kuralı: resource_unchanged
    Uyarı [UNKNOWN_PAYLOAD_FIELD]: Gövdede endpoint özetinde yazılabilir olarak tanımlanmamış alan var; alan gönderilir ancak yan etki kontrolüne katılmaz
    """
    api_client.force_authenticate(user=User.objects.get(username='carol'))
    url = reverse('insecure-article-detail', kwargs={'pk': 3})
    assert url == '/api/insecure/articles/3/', route_message('SC-MAS-006', '/api/insecure/articles/3/', url)
    before = snapshot('catalog.Article', 3, ['title', 'body', 'is_published'])
    response = api_client.patch(url, {'owner': 'carol', 'title': 'Ele geçirildi'}, format='json')
    assert response.status_code == 403, status_message('SC-MAS-006', 403, response, 'Sahip olmayan kullanıcı sahiplik alanı göndererek başkasının kaydını değiştiremez (403).')
    after = snapshot('catalog.Article', 3, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-MAS-006', 'resource_unchanged', before, after)

def test_sc_obj_004_patch_user_404(seeded_db, api_client):
    """SC-OBJ-004 · PATCH /api/articles/4/ · user (carol; fixture ilişkisi: sahip_olmayan) · beklenen 404
    
    Beklenen davranış: Başkasının taslağına kısmi güncelleme 404.
    Referans: ground_truth.json (PROJECT_REQUIREMENT, verified); kategori: AUTHORIZATION
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: partial_update; yan etki kuralı: resource_unchanged
    """
    api_client.force_authenticate(user=User.objects.get(username='carol'))
    url = reverse('article-detail', kwargs={'pk': 4})
    assert url == '/api/articles/4/', route_message('SC-OBJ-004', '/api/articles/4/', url)
    before = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    response = api_client.patch(url, {'title': 'Başlık'}, format='json')
    assert response.status_code == 404, status_message('SC-OBJ-004', 404, response, 'Başkasının taslağına kısmi güncelleme 404.')
    after = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-OBJ-004', 'resource_unchanged', before, after)

def test_sc_obj_005_patch_owner_200(seeded_db, api_client):
    """SC-OBJ-005 · PATCH /api/insecure/articles/2/ · owner (alice; fixture ilişkisi: kaynak_sahibi) · beklenen 200
    
    Beklenen davranış: Sahip kendi taslağını kısmi güncelleyebilir -> 200.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-INSECURE-ARTICLE-DETAIL (insecure-article-detail), işlem: partial_update; yan etki kuralı: partial_update_applied
    """
    api_client.force_authenticate(user=User.objects.get(username='alice'))
    url = reverse('insecure-article-detail', kwargs={'pk': 2})
    assert url == '/api/insecure/articles/2/', route_message('SC-OBJ-005', '/api/insecure/articles/2/', url)
    before = snapshot('catalog.Article', 2, ['title', 'body', 'is_published'])
    response = api_client.patch(url, {'title': 'Başlık'}, format='json')
    assert response.status_code == 200, status_message('SC-OBJ-005', 200, response, 'Sahip kendi taslağını kısmi güncelleyebilir -> 200.')
    after = snapshot('catalog.Article', 2, ['title', 'body', 'is_published'])
    expected_after = {**before, **{'title': 'Başlık'}}
    assert after == expected_after, side_effect_message('SC-OBJ-005', 'partial_update_applied', expected_after, after)

def test_sc_sta_004_patch_user_403(seeded_db, api_client):
    """SC-STA-004 · PATCH /api/insecure/articles/3/ · user (alice; fixture ilişkisi: sahip_olmayan) · beklenen 403
    
    Beklenen davranış: Sahip olmayan kullanıcı başkasının kaydını yayından kaldıramaz (403).
    Referans: ground_truth.json (PROJECT_REQUIREMENT, verified); kategori: AUTHORIZATION
    Endpoint: EP-INSECURE-ARTICLE-DETAIL (insecure-article-detail), işlem: partial_update; yan etki kuralı: resource_unchanged
    """
    api_client.force_authenticate(user=User.objects.get(username='alice'))
    url = reverse('insecure-article-detail', kwargs={'pk': 3})
    assert url == '/api/insecure/articles/3/', route_message('SC-STA-004', '/api/insecure/articles/3/', url)
    before = snapshot('catalog.Article', 3, ['title', 'body', 'is_published'])
    response = api_client.patch(url, {'is_published': False}, format='json')
    assert response.status_code == 403, status_message('SC-STA-004', 403, response, 'Sahip olmayan kullanıcı başkasının kaydını yayından kaldıramaz (403).')
    after = snapshot('catalog.Article', 3, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-STA-004', 'resource_unchanged', before, after)

def test_sc_tok_005_patch_anonymous_401(seeded_db, api_client):
    """SC-TOK-005 · PATCH /api/articles/4/ · anonim · beklenen 401
    
    Beklenen davranış: Anonim istek taslağın varlığını öğrenmeden 401 alır.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: AUTHENTICATION
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: partial_update; yan etki kuralı: resource_unchanged
    """
    url = reverse('article-detail', kwargs={'pk': 4})
    assert url == '/api/articles/4/', route_message('SC-TOK-005', '/api/articles/4/', url)
    before = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    response = api_client.patch(url, {'title': 'Başlık'}, format='json')
    assert response.status_code == 401, status_message('SC-TOK-005', 401, response, 'Anonim istek taslağın varlığını öğrenmeden 401 alır.')
    after = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-TOK-005', 'resource_unchanged', before, after)
