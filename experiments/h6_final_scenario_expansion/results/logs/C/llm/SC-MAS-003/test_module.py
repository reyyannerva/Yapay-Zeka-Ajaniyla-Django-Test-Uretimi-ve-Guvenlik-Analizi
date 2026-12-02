import pytest
from django.contrib.auth.models import User
from django.urls import reverse

pytestmark = pytest.mark.django_db

def test_sc_mas_003(seeded_db, api_client):
    user = User.objects.get(username="alice")
    api_client.force_authenticate(user=user)

    url = reverse("article-detail", kwargs={"pk": 1})
    payload = {"title": "Başlık", "body": "b", "owner": "bob"}

    response = api_client.put(url, payload, format="json")
    assert response.status_code == 200
