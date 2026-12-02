import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_mas_004_put_owner_200(seeded_db, api_client):
    """SC-MAS-004 · PUT /api/articles/4/ · owner (bob; fixture ilişkisi: kaynak_sahibi) · beklenen 200
    
    Beklenen davranış: Tam güncellemede id değiştirilemez (yok sayılır) -> 200.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: INPUT_VALIDATION
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: update; yan etki kuralı: update_applied
    Uyarı [UNKNOWN_PAYLOAD_FIELD]: Gövdede endpoint özetinde yazılabilir olarak tanımlanmamış alan var; alan gönderilir ancak yan etki kontrolüne katılmaz
    """
    api_client.force_authenticate(user=User.objects.get(username='bob'))
    url = reverse('article-detail', kwargs={'pk': 4})
    assert url == '/api/articles/4/', route_message('SC-MAS-004', '/api/articles/4/', url)
    before = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    response = api_client.put(url, {'body': 'b', 'id': 1, 'title': 'Başlık'}, format='json')
    assert response.status_code == 200, status_message('SC-MAS-004', 200, response, 'Tam güncellemede id değiştirilemez (yok sayılır) -> 200.')
    after = snapshot('catalog.Article', 4, ['title', 'body', 'is_published'])
    observed = {key: after[key] for key in ['body', 'title']} if after else None
    assert observed == {'body': 'b', 'title': 'Başlık'}, side_effect_message('SC-MAS-004', 'update_applied', {'body': 'b', 'title': 'Başlık'}, observed)
