import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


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
