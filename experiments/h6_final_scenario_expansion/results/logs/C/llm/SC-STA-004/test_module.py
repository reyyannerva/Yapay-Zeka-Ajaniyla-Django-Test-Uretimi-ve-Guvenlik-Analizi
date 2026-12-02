import pytest
from django.contrib.auth.models import User
from django.urls import reverse

pytestmark = pytest.mark.django_db

def test_sc_sta_004(seeded_db, api_client):
    user = User.objects.get(username="alice")
    api_client.force_authenticate(user=user)
    url = reverse("insecure-article-detail", kwargs={"pk": 3})
    payload = {"is_published": False}
    response = api_client.patch(url, payload, format="json")
    assert response.status_code == 403
