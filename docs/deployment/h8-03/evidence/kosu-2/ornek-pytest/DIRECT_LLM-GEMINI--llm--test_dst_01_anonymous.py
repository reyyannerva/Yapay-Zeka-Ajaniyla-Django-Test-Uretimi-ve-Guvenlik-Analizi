# H8-03 / #60 örnek çıktı — kayıt #91, yöntem DIRECT_LLM-GEMINI, motor LLM
# doğrulama: VALID, düzeltme: 0, son yürütme: PASS
import pytest
from django.contrib.auth.models import User
from django.urls import reverse

pytestmark = pytest.mark.django_db

def test_dst_01_anonymous(seeded_db, api_client):
    url = reverse('talep-list')
    response = api_client.post(url, {}, format="json")
    assert response.status_code == 401
