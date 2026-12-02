import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_adm_002_get_admin_404(seeded_db, api_client):
    """SC-ADM-002 · GET /api/articles/999/ · admin (admin; fixture ilişkisi: yonetici) · beklenen 404
    
    Beklenen davranış: Var olmayan kayıt yönetici için de 404.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: retrieve; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='admin'))
    url = reverse('article-detail', kwargs={'pk': 999})
    assert url == '/api/articles/999/', route_message('SC-ADM-002', '/api/articles/999/', url)
    response = api_client.get(url)
    assert response.status_code == 404, status_message('SC-ADM-002', 404, response, 'Var olmayan kayıt yönetici için de 404.')
