import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_sta_003_post_user_404(seeded_db, api_client):
    """SC-STA-003 · POST /api/articles/999/publish/ · user (bob; fixture ilişkisi: belirlenemez) · beklenen 404
    
    Beklenen davranış: Var olmayan kaydı yayınlama 404.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-ARTICLE-PUBLISH (article-publish), işlem: custom_action; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='bob'))
    url = reverse('article-publish', kwargs={'pk': 999})
    assert url == '/api/articles/999/publish/', route_message('SC-STA-003', '/api/articles/999/publish/', url)
    response = api_client.post(url, format='json')
    assert response.status_code == 404, status_message('SC-STA-003', 404, response, 'Var olmayan kaydı yayınlama 404.')
