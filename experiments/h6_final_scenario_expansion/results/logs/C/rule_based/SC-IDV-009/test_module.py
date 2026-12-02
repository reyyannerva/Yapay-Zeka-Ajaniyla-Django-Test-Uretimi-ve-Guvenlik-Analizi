import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_idv_009_patch_owner_400(seeded_db, api_client):
    """SC-IDV-009 · PATCH /api/articles/4/ · owner (bob; fixture ilişkisi: kaynak_sahibi) · beklenen 400
    
    Beklenen davranış: Kısmi güncellemede geçersiz mantıksal değer -> 400.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: INPUT_VALIDATION
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: partial_update; yan etki kuralı: resource_unchanged
    """
    api_client.force_authenticate(user=User.objects.get(username='bob'))
    url = reverse('article-detail', kwargs={'pk': 4})
    assert url == '/api/articles/4/', route_message('SC-IDV-009', '/api/articles/4/', url)
    before = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    response = api_client.patch(url, {'is_published': 'belki'}, format='json')
    assert response.status_code == 400, status_message('SC-IDV-009', 400, response, 'Kısmi güncellemede geçersiz mantıksal değer -> 400.')
    after = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-IDV-009', 'resource_unchanged', before, after)
