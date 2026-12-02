import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_sta_002_post_owner_200(seeded_db, api_client):
    """SC-STA-002 · POST /api/articles/1/publish/ · owner (alice; fixture ilişkisi: kaynak_sahibi) · beklenen 200
    
    Beklenen davranış: Zaten yayınlanmış kaydı yeniden yayınlamak idempotenttir -> 200.
    Referans: ground_truth.json (PROJECT_REQUIREMENT, verified); kategori: AUTHORIZATION
    Endpoint: EP-ARTICLE-PUBLISH (article-publish), işlem: custom_action; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='alice'))
    url = reverse('article-publish', kwargs={'pk': 1})
    assert url == '/api/articles/1/publish/', route_message('SC-STA-002', '/api/articles/1/publish/', url)
    response = api_client.post(url, format='json')
    assert response.status_code == 200, status_message('SC-STA-002', 200, response, 'Zaten yayınlanmış kaydı yeniden yayınlamak idempotenttir -> 200.')
