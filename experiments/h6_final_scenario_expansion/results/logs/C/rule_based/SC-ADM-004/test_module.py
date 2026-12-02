import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_adm_004_put_admin_200(seeded_db, api_client):
    """SC-ADM-004 · PUT /api/articles/4/ · admin (admin; fixture ilişkisi: yonetici) · beklenen 200
    
    Beklenen davranış: Yönetici taslağı tam güncelleyebilir -> 200.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: update; yan etki kuralı: update_applied
    """
    api_client.force_authenticate(user=User.objects.get(username='admin'))
    url = reverse('article-detail', kwargs={'pk': 4})
    assert url == '/api/articles/4/', route_message('SC-ADM-004', '/api/articles/4/', url)
    before = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    response = api_client.put(url, {'body': 'b', 'title': 'Yönetici düzeltmesi'}, format='json')
    assert response.status_code == 200, status_message('SC-ADM-004', 200, response, 'Yönetici taslağı tam güncelleyebilir -> 200.')
    after = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    observed = {key: after[key] for key in ['body', 'title']} if after else None
    assert observed == {'body': 'b', 'title': 'Yönetici düzeltmesi'}, side_effect_message('SC-ADM-004', 'update_applied', {'body': 'b', 'title': 'Yönetici düzeltmesi'}, observed)
