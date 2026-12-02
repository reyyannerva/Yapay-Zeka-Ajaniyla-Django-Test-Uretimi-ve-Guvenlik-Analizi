import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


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
