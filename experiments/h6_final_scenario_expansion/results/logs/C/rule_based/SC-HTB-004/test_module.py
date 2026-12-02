import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_htb_004_delete_user_405(seeded_db, api_client):
    """SC-HTB-004 · DELETE /api/insecure/articles/ · user (bob; fixture ilişkisi: kimligi_dogrulanmis) · beklenen 405
    
    Beklenen davranış: Salt listeleme ucunda DELETE desteklenmez -> 405.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-INSECURE-ARTICLE-LIST (insecure-article-list), işlem: method_not_allowed; yan etki kuralı: count_unchanged
    Uyarı [METHOD_NOT_IN_OPERATIONS]: DELETE bu endpoint'in işlemleri arasında yok; beklenen sonuç referanstan alınır
    """
    api_client.force_authenticate(user=User.objects.get(username='bob'))
    url = reverse('insecure-article-list')
    assert url == '/api/insecure/articles/', route_message('SC-HTB-004', '/api/insecure/articles/', url)
    before_count = model_count('catalog.Article')
    response = api_client.delete(url)
    assert response.status_code == 405, status_message('SC-HTB-004', 405, response, 'Salt listeleme ucunda DELETE desteklenmez -> 405.')
    after_count = model_count('catalog.Article')
    assert after_count == before_count, side_effect_message('SC-HTB-004', 'count_unchanged', before_count, after_count)
