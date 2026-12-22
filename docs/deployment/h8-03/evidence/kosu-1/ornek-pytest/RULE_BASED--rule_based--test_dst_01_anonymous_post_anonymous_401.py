# H8-03 / #60 örnek çıktı — kayıt #71, yöntem RULE_BASED, motor RULE_BASED
# doğrulama: VALID, düzeltme: 0, son yürütme: PASS
"""POST senaryoları için kural tabanlı üretilmiş Pytest testleri — H3-04 / Issue #30.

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

def test_dst_01_anonymous_post_anonymous_401(seeded_db, api_client):
    """DST-01-ANONYMOUS · POST /api/talepler/ · anonim · beklenen 401
    
    Beklenen davranış: Anonim 401; başlıksız istek 400.
    Referans: ground_truth.json (PROJECT_REFERENCE, project_reference); kategori: ACCESS_CONTROL
    Endpoint: EP-TALEP-LIST (talep-list), işlem: create; yan etki kuralı: count_unchanged
    """
    url = reverse('talep-list')
    assert url == '/api/talepler/', route_message('DST-01-ANONYMOUS', '/api/talepler/', url)
    before_count = model_count('talepler.Talep')
    response = api_client.post(url, format='json')
    assert response.status_code == 401, status_message('DST-01-ANONYMOUS', 401, response, 'Anonim 401; başlıksız istek 400.')
    after_count = model_count('talepler.Talep')
    assert after_count == before_count, side_effect_message('DST-01-ANONYMOUS', 'count_unchanged', before_count, after_count)

def test_dst_01_user_post_user_400(seeded_db, api_client):
    """DST-01-USER · POST /api/talepler/ · user (musteri_selin; fixture ilişkisi: kimligi_dogrulanmis) · beklenen 400
    
    Beklenen davranış: Anonim 401; başlıksız istek 400.
    Referans: ground_truth.json (PROJECT_REFERENCE, project_reference); kategori: ACCESS_CONTROL
    Endpoint: EP-TALEP-LIST (talep-list), işlem: create; yan etki kuralı: count_unchanged
    """
    api_client.force_authenticate(user=User.objects.get(username='musteri_selin'))
    url = reverse('talep-list')
    assert url == '/api/talepler/', route_message('DST-01-USER', '/api/talepler/', url)
    before_count = model_count('talepler.Talep')
    response = api_client.post(url, format='json')
    assert response.status_code == 400, status_message('DST-01-USER', 400, response, 'Anonim 401; başlıksız istek 400.')
    after_count = model_count('talepler.Talep')
    assert after_count == before_count, side_effect_message('DST-01-USER', 'count_unchanged', before_count, after_count)

def test_dst_06_admin_post_admin_200(seeded_db, api_client):
    """DST-06-ADMIN · POST /api/talepler/1/kapat/ · admin (destek_uzmani; fixture ilişkisi: yonetici) · beklenen 200
    
    Beklenen davranış: Müşteri 403; personel 200.
    Referans: ground_truth.json (PROJECT_REFERENCE, project_reference); kategori: ACCESS_CONTROL
    Endpoint: EP-TALEP-KAPAT (talep-kapat), işlem: custom_action; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='destek_uzmani'))
    url = reverse('talep-kapat', kwargs={'pk': 1})
    assert url == '/api/talepler/1/kapat/', route_message('DST-06-ADMIN', '/api/talepler/1/kapat/', url)
    response = api_client.post(url, format='json')
    assert response.status_code == 200, status_message('DST-06-ADMIN', 200, response, 'Müşteri 403; personel 200.')

def test_dst_06_user_post_user_403(seeded_db, api_client):
    """DST-06-USER · POST /api/talepler/1/kapat/ · user (musteri_tolga; fixture ilişkisi: sahip_olmayan) · beklenen 403
    
    Beklenen davranış: Müşteri 403; personel 200.
    Referans: ground_truth.json (PROJECT_REFERENCE, project_reference); kategori: ACCESS_CONTROL
    Endpoint: EP-TALEP-KAPAT (talep-kapat), işlem: custom_action; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='musteri_tolga'))
    url = reverse('talep-kapat', kwargs={'pk': 1})
    assert url == '/api/talepler/1/kapat/', route_message('DST-06-USER', '/api/talepler/1/kapat/', url)
    response = api_client.post(url, format='json')
    assert response.status_code == 403, status_message('DST-06-USER', 403, response, 'Müşteri 403; personel 200.')
