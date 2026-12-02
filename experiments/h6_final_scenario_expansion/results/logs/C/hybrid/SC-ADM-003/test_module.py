import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_adm_003_post_admin_200(seeded_db, api_client):
    """SC-ADM-003 · POST /api/articles/4/publish/ · admin (admin; fixture ilişkisi: yonetici) · beklenen 200
    
    Beklenen davranış: Yönetici başkasının taslağını yayınlayabilir -> 200.
    Referans: ground_truth.json (PROJECT_REQUIREMENT, verified); kategori: AUTHORIZATION
    Endpoint: EP-ARTICLE-PUBLISH (article-publish), işlem: custom_action; yan etki kuralı: none
    """
    api_client.force_authenticate(user=User.objects.get(username='admin'))
    url = reverse('article-publish', kwargs={'pk': 4})
    assert url == '/api/articles/4/publish/', route_message('SC-ADM-003', '/api/articles/4/publish/', url)
    response = api_client.post(url, format='json')
    assert response.status_code == 200, status_message('SC-ADM-003', 200, response, 'Yönetici başkasının taslağını yayınlayabilir -> 200.')
