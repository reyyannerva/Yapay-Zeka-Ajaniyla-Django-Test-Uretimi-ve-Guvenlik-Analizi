import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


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
