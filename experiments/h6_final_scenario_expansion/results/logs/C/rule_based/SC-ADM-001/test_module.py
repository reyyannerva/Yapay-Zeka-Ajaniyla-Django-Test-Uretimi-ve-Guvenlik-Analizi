import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_adm_001_get_admin_200(seeded_db, api_client):
    """SC-ADM-001 · GET /api/insecure/articles/2/ · admin (admin; fixture ilişkisi: yonetici) · beklenen 200
    
    Beklenen davranış: Yönetici her kaydı görebilir -> 200.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-INSECURE-ARTICLE-DETAIL (insecure-article-detail), işlem: retrieve; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='admin'))
    url = reverse('insecure-article-detail', kwargs={'pk': 2})
    assert url == '/api/insecure/articles/2/', route_message('SC-ADM-001', '/api/insecure/articles/2/', url)
    response = api_client.get(url)
    assert response.status_code == 200, status_message('SC-ADM-001', 200, response, 'Yönetici her kaydı görebilir -> 200.')
