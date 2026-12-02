"""LLM ile üretilmiş test — H3-05 / Issue #31. ELLE DÜZENLEMEYİN.
Senaryo: SC-MAS-003 · Model: groq/openai/gpt-oss-120b · Prompt: pytest_v1
Beklenen durum kodu bağımsız referanstan (ground_truth.secure_status) alınmıştır.
"""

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
