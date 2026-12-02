import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_tok_006_delete_anonymous_401(seeded_db, api_client):
    """SC-TOK-006 · DELETE /api/insecure/articles/4/ · anonim · beklenen 401
    
    Beklenen davranış: Anonim kullanıcı silemez -> 401.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: AUTHENTICATION
    Endpoint: EP-INSECURE-ARTICLE-DETAIL (insecure-article-detail), işlem: destroy; yan etki kuralı: resource_unchanged
    """
    url = reverse('insecure-article-detail', kwargs={'pk': 4})
    assert url == '/api/insecure/articles/4/', route_message('SC-TOK-006', '/api/insecure/articles/4/', url)
    before = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    response = api_client.delete(url)
    assert response.status_code == 401, status_message('SC-TOK-006', 401, response, 'Anonim kullanıcı silemez -> 401.')
    after = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-TOK-006', 'resource_unchanged', before, after)
