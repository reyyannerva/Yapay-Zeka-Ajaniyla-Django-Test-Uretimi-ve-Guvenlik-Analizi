import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_htb_002_get_user_404(seeded_db, api_client):
    """SC-HTB-002 · GET /api/insecure/articles/999/ · user (carol; fixture ilişkisi: belirlenemez) · beklenen 404
    
    Beklenen davranış: Var olmayan kayıt -> 404.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-INSECURE-ARTICLE-DETAIL (insecure-article-detail), işlem: retrieve; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='carol'))
    url = reverse('insecure-article-detail', kwargs={'pk': 999})
    assert url == '/api/insecure/articles/999/', route_message('SC-HTB-002', '/api/insecure/articles/999/', url)
    response = api_client.get(url)
    assert response.status_code == 404, status_message('SC-HTB-002', 404, response, 'Var olmayan kayıt -> 404.')
