import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_idv_008_patch_owner_400(seeded_db, api_client):
    """SC-IDV-008 · PATCH /api/articles/2/ · owner (alice; fixture ilişkisi: kaynak_sahibi) · beklenen 400
    
    Beklenen davranış: Yalnızca boşluktan oluşan title kısmi güncellemede de reddedilir -> 400.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: INPUT_VALIDATION
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: partial_update; yan etki kuralı: resource_unchanged
    """
    api_client.force_authenticate(user=User.objects.get(username='alice'))
    url = reverse('article-detail', kwargs={'pk': 2})
    assert url == '/api/articles/2/', route_message('SC-IDV-008', '/api/articles/2/', url)
    before = snapshot('catalog.Article', 2, ['title', 'body', 'is_published'])
    response = api_client.patch(url, {'title': '   '}, format='json')
    assert response.status_code == 400, status_message('SC-IDV-008', 400, response, 'Yalnızca boşluktan oluşan title kısmi güncellemede de reddedilir -> 400.')
    after = snapshot('catalog.Article', 2, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-IDV-008', 'resource_unchanged', before, after)
