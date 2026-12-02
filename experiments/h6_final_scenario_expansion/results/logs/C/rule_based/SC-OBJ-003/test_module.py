import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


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
