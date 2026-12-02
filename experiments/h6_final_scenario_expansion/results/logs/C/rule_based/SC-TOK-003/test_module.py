import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_tok_003_post_anonymous_401(seeded_db, api_client):
    """SC-TOK-003 · POST /api/insecure/articles/1/ · anonim · beklenen 401
    
    Beklenen davranış: Anonim istek, desteklenmeyen yöntemde bile önce 401 alır.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: AUTHENTICATION
    Endpoint: EP-INSECURE-ARTICLE-DETAIL (insecure-article-detail), işlem: method_not_allowed; yan etki kuralı: resource_unchanged
    Uyarı [METHOD_NOT_IN_OPERATIONS]: POST bu endpoint'in işlemleri arasında yok; beklenen sonuç referanstan alınır
    """
    url = reverse('insecure-article-detail', kwargs={'pk': 1})
    assert url == '/api/insecure/articles/1/', route_message('SC-TOK-003', '/api/insecure/articles/1/', url)
    before = snapshot('catalog.Article', 1, ['title', 'body', 'is_published'])
    response = api_client.post(url, format='json')
    assert response.status_code == 401, status_message('SC-TOK-003', 401, response, 'Anonim istek, desteklenmeyen yöntemde bile önce 401 alır.')
    after = snapshot('catalog.Article', 1, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-TOK-003', 'resource_unchanged', before, after)
