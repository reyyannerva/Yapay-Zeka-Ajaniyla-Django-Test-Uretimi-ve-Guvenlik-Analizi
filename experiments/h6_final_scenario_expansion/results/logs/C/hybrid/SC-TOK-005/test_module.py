import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_tok_005_patch_anonymous_401(seeded_db, api_client):
    """SC-TOK-005 · PATCH /api/articles/4/ · anonim · beklenen 401
    
    Beklenen davranış: Anonim istek taslağın varlığını öğrenmeden 401 alır.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: AUTHENTICATION
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: partial_update; yan etki kuralı: resource_unchanged
    """
    url = reverse('article-detail', kwargs={'pk': 4})
    assert url == '/api/articles/4/', route_message('SC-TOK-005', '/api/articles/4/', url)
    before = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    response = api_client.patch(url, {'title': 'Başlık'}, format='json')
    assert response.status_code == 401, status_message('SC-TOK-005', 401, response, 'Anonim istek taslağın varlığını öğrenmeden 401 alır.')
    after = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    assert after == before, side_effect_message('SC-TOK-005', 'resource_unchanged', before, after)
