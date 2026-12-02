import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_idv_006_put_owner_400(seeded_db, api_client):
    """SC-IDV-006 · PUT /api/articles/3/ · owner (bob; fixture ilişkisi: kaynak_sahibi) · beklenen 400
    
    Beklenen davranış: Geçersiz mantıksal değer içeren tam güncelleme -> 400.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: INPUT_VALIDATION
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: update; yan etki kuralı: resource_unchanged
    """
    api_client.force_authenticate(user=User.objects.get(username='bob'))
    url = reverse('article-detail', kwargs={'pk': 3})
    assert url == '/api/articles/3/', route_message('SC-IDV-006', '/api/articles/3/', url)
    before = snapshot('catalog.Article', 3, ['title', 'body', 'is_published'])
    response = api_client.put(url, {'body': 'x', 'is_published': 'evet', 'title': 'Yeni'}, format='json')
    assert response.status_code == 400, status_message('SC-IDV-006', 400, response, 'Geçersiz mantıksal değer içeren tam güncelleme -> 400.')
    after = snapshot('catalog.Article', 3, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-IDV-006', 'resource_unchanged', before, after)
