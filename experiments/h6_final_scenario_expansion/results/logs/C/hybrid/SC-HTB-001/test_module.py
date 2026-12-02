import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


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
