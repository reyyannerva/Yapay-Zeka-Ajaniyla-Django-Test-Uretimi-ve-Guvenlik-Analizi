import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_cfg_003_post_user_405(seeded_db, api_client):
    """SC-CFG-003 · POST /api/insecure/articles/ · user (alice; fixture ilişkisi: kimligi_dogrulanmis) · beklenen 405
    
    Beklenen davranış: Salt listeleme ucunda POST desteklenmez -> 405.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-INSECURE-ARTICLE-LIST (insecure-article-list), işlem: method_not_allowed; yan etki kuralı: count_unchanged
    Uyarı [UNKNOWN_PAYLOAD_FIELD]: Gövdede endpoint özetinde yazılabilir olarak tanımlanmamış alan var; alan gönderilir ancak yan etki kontrolüne katılmaz
    Uyarı [METHOD_NOT_IN_OPERATIONS]: POST bu endpoint'in işlemleri arasında yok; beklenen sonuç referanstan alınır
    """
    api_client.force_authenticate(user=User.objects.get(username='alice'))
    url = reverse('insecure-article-list')
    assert url == '/api/insecure/articles/', route_message('SC-CFG-003', '/api/insecure/articles/', url)
    before_count = model_count('catalog.Article')
    response = api_client.post(url, {'title': 'Başlık'}, format='json')
    assert response.status_code == 405, status_message('SC-CFG-003', 405, response, 'Salt listeleme ucunda POST desteklenmez -> 405.')
    after_count = model_count('catalog.Article')
    assert after_count == before_count, side_effect_message('SC-CFG-003', 'count_unchanged', before_count, after_count)
