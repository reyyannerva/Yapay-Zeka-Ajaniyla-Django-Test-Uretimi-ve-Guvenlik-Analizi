import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_cfg_001_get_user_200(seeded_db, api_client):
    """SC-CFG-001 · GET /api/insecure/articles/ · user (carol; fixture ilişkisi: kimligi_dogrulanmis) · beklenen 200
    
    Beklenen davranış: Liste 200 döner ancak başkalarının taslakları gizlenmeli.
    Referans: ground_truth.json (PROJECT_REQUIREMENT, verified); kategori: SECURITY_CONFIGURATION
    Endpoint: EP-INSECURE-ARTICLE-LIST (insecure-article-list), işlem: list; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='carol'))
    url = reverse('insecure-article-list')
    assert url == '/api/insecure/articles/', route_message('SC-CFG-001', '/api/insecure/articles/', url)
    response = api_client.get(url)
    assert response.status_code == 200, status_message('SC-CFG-001', 200, response, 'Liste 200 döner ancak başkalarının taslakları gizlenmeli.')
