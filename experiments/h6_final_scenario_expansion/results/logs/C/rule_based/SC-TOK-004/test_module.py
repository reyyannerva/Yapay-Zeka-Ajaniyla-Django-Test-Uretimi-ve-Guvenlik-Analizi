import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_tok_004_put_anonymous_401(seeded_db, api_client):
    """SC-TOK-004 · PUT /api/insecure/articles/3/ · anonim · beklenen 401
    
    Beklenen davranış: Anonim kullanıcı güncelleyemez -> 401.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: AUTHENTICATION
    Endpoint: EP-INSECURE-ARTICLE-DETAIL (insecure-article-detail), işlem: update; yan etki kuralı: resource_unchanged
    """
    url = reverse('insecure-article-detail', kwargs={'pk': 3})
    assert url == '/api/insecure/articles/3/', route_message('SC-TOK-004', '/api/insecure/articles/3/', url)
    before = snapshot('catalog.Article', 3, ['title', 'body', 'is_published'])
    response = api_client.put(url, {'body': 'b', 'title': 'Başlık'}, format='json')
    assert response.status_code == 401, status_message('SC-TOK-004', 401, response, 'Anonim kullanıcı güncelleyemez -> 401.')
    after = snapshot('catalog.Article', 3, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-TOK-004', 'resource_unchanged', before, after)
