import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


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
