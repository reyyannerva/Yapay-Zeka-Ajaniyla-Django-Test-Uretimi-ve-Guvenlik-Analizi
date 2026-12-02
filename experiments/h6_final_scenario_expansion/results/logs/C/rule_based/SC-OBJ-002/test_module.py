import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_obj_002_get_user_404(seeded_db, api_client):
    """SC-OBJ-002 · GET /api/insecure/articles/4/ · user (carol; fixture ilişkisi: sahip_olmayan) · beklenen 404
    
    Beklenen davranış: Sahip olmayan kullanıcı başkasının taslağını görememeli (404).
    Referans: ground_truth.json (PROJECT_REQUIREMENT, verified); kategori: AUTHORIZATION
    Endpoint: EP-INSECURE-ARTICLE-DETAIL (insecure-article-detail), işlem: retrieve; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='carol'))
    url = reverse('insecure-article-detail', kwargs={'pk': 4})
    assert url == '/api/insecure/articles/4/', route_message('SC-OBJ-002', '/api/insecure/articles/4/', url)
    response = api_client.get(url)
    assert response.status_code == 404, status_message('SC-OBJ-002', 404, response, 'Sahip olmayan kullanıcı başkasının taslağını görememeli (404).')
