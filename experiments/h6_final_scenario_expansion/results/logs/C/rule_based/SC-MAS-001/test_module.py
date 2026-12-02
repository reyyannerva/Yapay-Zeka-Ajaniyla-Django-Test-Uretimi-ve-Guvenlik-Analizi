import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_mas_001_post_user_201(seeded_db, api_client):
    """SC-MAS-001 · POST /api/articles/ · user (carol; fixture ilişkisi: kimligi_dogrulanmis) · beklenen 201
    
    Beklenen davranış: Salt okunur owner alanı yok sayılır; kayıt istekte bulunan adına oluşur -> 201.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: INPUT_VALIDATION
    Endpoint: EP-ARTICLE-LIST (article-list), işlem: create; yan etki kuralı: count_plus_one
    Uyarı [UNKNOWN_PAYLOAD_FIELD]: Gövdede endpoint özetinde yazılabilir olarak tanımlanmamış alan var; alan gönderilir ancak yan etki kontrolüne katılmaz
    """
    api_client.force_authenticate(user=User.objects.get(username='carol'))
    url = reverse('article-list')
    assert url == '/api/articles/', route_message('SC-MAS-001', '/api/articles/', url)
    before_count = model_count('catalog.Article')
    response = api_client.post(url, {'owner': 'alice', 'title': 'Sahiplik denemesi'}, format='json')
    assert response.status_code == 201, status_message('SC-MAS-001', 201, response, 'Salt okunur owner alanı yok sayılır; kayıt istekte bulunan adına oluşur -> 201.')
    after_count = model_count('catalog.Article')
    assert after_count == before_count + 1, side_effect_message('SC-MAS-001', 'count_plus_one', before_count + 1, after_count)
