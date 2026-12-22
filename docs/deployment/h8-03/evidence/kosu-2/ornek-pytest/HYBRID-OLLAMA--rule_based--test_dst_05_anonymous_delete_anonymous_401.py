# H8-03 / #60 örnek çıktı — kayıt #88, yöntem HYBRID-OLLAMA, motor RULE_BASED
# doğrulama: VALID, düzeltme: 0, son yürütme: PASS
"""DELETE senaryoları için kural tabanlı üretilmiş Pytest testleri — H3-04 / Issue #30.

BU DOSYA OTOMATİK ÜRETİLMİŞTİR; ELLE DÜZENLEMEYİN. Yeniden üretmek için:
    python -m agent.test_generation.rule_based generate

Üretici: agent.test_generation.rule_based v1.0.0 (LLM kullanılmaz).
Beklenen durum kodları bağımsız referanstan (ground_truth.json → secure_status) alınmıştır.
Girdi özetleri (SHA-256):
    destek_api/talepler/fixtures/kullanicilar.json: 11dcc4c90f5837efdc8ba84b57bd59f9ecddd4c7be4cbc5b4807192e4f7396dd
    destek_api/talepler/fixtures/talepler.json: 4d32d60ae002bce2b42bf181c5508ae988dfbbd73293f4aa5d5d2948e2bd2675
    endpoint_summary(ast): 2399c21ea570ad9aaf626aa89a22b11603ee7f20c8f451ef9a321e7c49fa9308
    reference_requirements(project): 809208cd85bc404ed668f986d7c05c66816613d7c02037f72a0b8913b2153684"""
import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db

def test_dst_05_anonymous_delete_anonymous_401(seeded_db, api_client):
    """DST-05-ANONYMOUS · DELETE /api/talepler/2/ · anonim · beklenen 401
    
    Beklenen davranış: Anonim 401, başka müşteri 403, sahibi 204.
    Referans: ground_truth.json (PROJECT_REFERENCE, project_reference); kategori: ACCESS_CONTROL
    Endpoint: EP-TALEP-DETAIL (talep-detail), işlem: destroy; yan etki kuralı: resource_unchanged
    """
    url = reverse('talep-detail', kwargs={'pk': 2})
    assert url == '/api/talepler/2/', route_message('DST-05-ANONYMOUS', '/api/talepler/2/', url)
    before = snapshot('talepler.Talep', 2, ['baslik', 'aciklama', 'oncelik'])
    response = api_client.delete(url)
    assert response.status_code == 401, status_message('DST-05-ANONYMOUS', 401, response, 'Anonim 401, başka müşteri 403, sahibi 204.')
    after = snapshot('talepler.Talep', 2, ['baslik', 'aciklama', 'oncelik'])
    assert after == before, side_effect_message('DST-05-ANONYMOUS', 'resource_unchanged', before, after)

def test_dst_05_owner_delete_owner_204(seeded_db, api_client):
    """DST-05-OWNER · DELETE /api/talepler/2/ · owner (musteri_tolga; fixture ilişkisi: kaynak_sahibi) · beklenen 204
    
    Beklenen davranış: Anonim 401, başka müşteri 403, sahibi 204.
    Referans: ground_truth.json (PROJECT_REFERENCE, project_reference); kategori: ACCESS_CONTROL
    Endpoint: EP-TALEP-DETAIL (talep-detail), işlem: destroy; yan etki kuralı: resource_deleted
    """
    api_client.force_authenticate(user=User.objects.get(username='musteri_tolga'))
    url = reverse('talep-detail', kwargs={'pk': 2})
    assert url == '/api/talepler/2/', route_message('DST-05-OWNER', '/api/talepler/2/', url)
    before = snapshot('talepler.Talep', 2, ['baslik', 'aciklama', 'oncelik'])
    response = api_client.delete(url)
    assert response.status_code == 204, status_message('DST-05-OWNER', 204, response, 'Anonim 401, başka müşteri 403, sahibi 204.')
    after = snapshot('talepler.Talep', 2, ['baslik', 'aciklama', 'oncelik'])
    assert after is None, side_effect_message('DST-05-OWNER', 'resource_deleted', None, after)

def test_dst_05_user_delete_user_403(seeded_db, api_client):
    """DST-05-USER · DELETE /api/talepler/2/ · user (musteri_selin; fixture ilişkisi: sahip_olmayan) · beklenen 403
    
    Beklenen davranış: Anonim 401, başka müşteri 403, sahibi 204.
    Referans: ground_truth.json (PROJECT_REFERENCE, project_reference); kategori: ACCESS_CONTROL
    Endpoint: EP-TALEP-DETAIL (talep-detail), işlem: destroy; yan etki kuralı: resource_unchanged
    """
    api_client.force_authenticate(user=User.objects.get(username='musteri_selin'))
    url = reverse('talep-detail', kwargs={'pk': 2})
    assert url == '/api/talepler/2/', route_message('DST-05-USER', '/api/talepler/2/', url)
    before = snapshot('talepler.Talep', 2, ['baslik', 'aciklama', 'oncelik'])
    response = api_client.delete(url)
    assert response.status_code == 403, status_message('DST-05-USER', 403, response, 'Anonim 401, başka müşteri 403, sahibi 204.')
    after = snapshot('talepler.Talep', 2, ['baslik', 'aciklama', 'oncelik'])
    assert after == before, side_effect_message('DST-05-USER', 'resource_unchanged', before, after)
