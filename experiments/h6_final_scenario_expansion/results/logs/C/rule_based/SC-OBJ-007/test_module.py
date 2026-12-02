import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_obj_007_delete_owner_204(seeded_db, api_client):
    """SC-OBJ-007 · DELETE /api/insecure/articles/4/ · owner (bob; fixture ilişkisi: kaynak_sahibi) · beklenen 204
    
    Beklenen davranış: Sahip kendi taslağını silebilir -> 204.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-INSECURE-ARTICLE-DETAIL (insecure-article-detail), işlem: destroy; yan etki kuralı: resource_deleted
    """
    api_client.force_authenticate(user=User.objects.get(username='bob'))
    url = reverse('insecure-article-detail', kwargs={'pk': 4})
    assert url == '/api/insecure/articles/4/', route_message('SC-OBJ-007', '/api/insecure/articles/4/', url)
    before = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    response = api_client.delete(url)
    assert response.status_code == 204, status_message('SC-OBJ-007', 204, response, 'Sahip kendi taslağını silebilir -> 204.')
    after = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    assert after is None, side_effect_message('SC-OBJ-007', 'resource_deleted', None, after)
