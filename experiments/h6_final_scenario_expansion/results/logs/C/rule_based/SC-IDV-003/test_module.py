import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_idv_003_post_user_400(seeded_db, api_client):
    """SC-IDV-003 · POST /api/articles/ · user (carol; fixture ilişkisi: kimligi_dogrulanmis) · beklenen 400
    
    Beklenen davranış: is_published geçerli bir mantıksal değer değil -> 400.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: INPUT_VALIDATION
    Endpoint: EP-ARTICLE-LIST (article-list), işlem: create; yan etki kuralı: count_unchanged
    """
    api_client.force_authenticate(user=User.objects.get(username='carol'))
    url = reverse('article-list')
    assert url == '/api/articles/', route_message('SC-IDV-003', '/api/articles/', url)
    before_count = model_count('catalog.Article')
    response = api_client.post(url, {'is_published': 'belki', 'title': 'Geçerli'}, format='json')
    assert response.status_code == 400, status_message('SC-IDV-003', 400, response, 'is_published geçerli bir mantıksal değer değil -> 400.')
    after_count = model_count('catalog.Article')
    assert after_count == before_count, side_effect_message('SC-IDV-003', 'count_unchanged', before_count, after_count)
