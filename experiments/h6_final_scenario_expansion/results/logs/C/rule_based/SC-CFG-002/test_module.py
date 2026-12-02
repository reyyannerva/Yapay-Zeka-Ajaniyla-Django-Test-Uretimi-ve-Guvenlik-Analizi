import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_cfg_002_get_admin_200(seeded_db, api_client):
    """SC-CFG-002 · GET /api/insecure/articles/ · admin (admin; fixture ilişkisi: yonetici) · beklenen 200
    
    Beklenen davranış: Yönetici tüm kayıtları listeleyebilir -> 200.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: SECURITY_CONFIGURATION
    Endpoint: EP-INSECURE-ARTICLE-LIST (insecure-article-list), işlem: list; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='admin'))
    url = reverse('insecure-article-list')
    assert url == '/api/insecure/articles/', route_message('SC-CFG-002', '/api/insecure/articles/', url)
    response = api_client.get(url)
    assert response.status_code == 200, status_message('SC-CFG-002', 200, response, 'Yönetici tüm kayıtları listeleyebilir -> 200.')
