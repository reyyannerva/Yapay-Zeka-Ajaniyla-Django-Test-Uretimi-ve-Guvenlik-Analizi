import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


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
