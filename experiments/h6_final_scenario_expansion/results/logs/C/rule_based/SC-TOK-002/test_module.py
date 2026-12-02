import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_tok_002_get_anonymous_401(seeded_db, api_client):
    """SC-TOK-002 · GET /api/articles/1/publish/ · anonim · beklenen 401
    
    Beklenen davranış: Yayınlama ucunda kimlik doğrulama, yöntem kontrolünden önce gelir -> 401.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: AUTHENTICATION
    Endpoint: EP-ARTICLE-PUBLISH (article-publish), işlem: method_not_allowed; yan etki kuralı: none
    Uyarı [METHOD_NOT_IN_OPERATIONS]: GET bu endpoint'in işlemleri arasında yok; beklenen sonuç referanstan alınır
    """
    url = reverse('article-publish', kwargs={'pk': 1})
    assert url == '/api/articles/1/publish/', route_message('SC-TOK-002', '/api/articles/1/publish/', url)
    response = api_client.get(url)
    assert response.status_code == 401, status_message('SC-TOK-002', 401, response, 'Yayınlama ucunda kimlik doğrulama, yöntem kontrolünden önce gelir -> 401.')
