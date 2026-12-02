import pytest
from django.contrib.auth.models import User
from django.urls import reverse

pytestmark = pytest.mark.django_db

def test_sc_tok_005(seeded_db, api_client):
    url = reverse("article-detail", kwargs={"pk": 4})
    payload = {"title": "Başlık"}
    response = api_client.patch(url, payload, format="json")
    assert response.status_code == 401
