import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_obj_001_get_user_200(seeded_db, api_client):
    """SC-OBJ-001 · GET /api/articles/3/ · user (carol; fixture ilişkisi: sahip_olmayan) · beklenen 200
    
    Beklenen davranış: Sahip olmayan kullanıcı yayınlanmış kaydı okuyabilir -> 200.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: retrieve; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='carol'))
    url = reverse('article-detail', kwargs={'pk': 3})
    assert url == '/api/articles/3/', route_message('SC-OBJ-001', '/api/articles/3/', url)
    response = api_client.get(url)
    assert response.status_code == 200, status_message('SC-OBJ-001', 200, response, 'Sahip olmayan kullanıcı yayınlanmış kaydı okuyabilir -> 200.')
