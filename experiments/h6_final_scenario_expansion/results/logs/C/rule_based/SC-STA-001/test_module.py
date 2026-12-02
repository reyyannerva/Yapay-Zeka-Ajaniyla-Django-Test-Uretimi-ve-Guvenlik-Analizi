import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_sta_001_get_owner_200(seeded_db, api_client):
    """SC-STA-001 · GET /api/articles/1/ · owner (alice; fixture ilişkisi: kaynak_sahibi) · beklenen 200
    
    Beklenen davranış: Sahip kendi yayınlanmış kaydını okur -> 200.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: retrieve; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='alice'))
    url = reverse('article-detail', kwargs={'pk': 1})
    assert url == '/api/articles/1/', route_message('SC-STA-001', '/api/articles/1/', url)
    response = api_client.get(url)
    assert response.status_code == 200, status_message('SC-STA-001', 200, response, 'Sahip kendi yayınlanmış kaydını okur -> 200.')
