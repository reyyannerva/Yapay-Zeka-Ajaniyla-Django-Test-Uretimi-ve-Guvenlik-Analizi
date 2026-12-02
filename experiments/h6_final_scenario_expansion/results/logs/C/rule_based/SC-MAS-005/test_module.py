import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_mas_005_patch_owner_200(seeded_db, api_client):
    """SC-MAS-005 · PATCH /api/articles/2/ · owner (alice; fixture ilişkisi: kaynak_sahibi) · beklenen 200
    
    Beklenen davranış: Yalnızca salt okunur alan içeren kısmi güncelleme etkisizdir -> 200.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: INPUT_VALIDATION
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: partial_update; yan etki kuralı: partial_update_applied
    Uyarı [UNKNOWN_PAYLOAD_FIELD]: Gövdede endpoint özetinde yazılabilir olarak tanımlanmamış alan var; alan gönderilir ancak yan etki kontrolüne katılmaz
    """
    api_client.force_authenticate(user=User.objects.get(username='alice'))
    url = reverse('article-detail', kwargs={'pk': 2})
    assert url == '/api/articles/2/', route_message('SC-MAS-005', '/api/articles/2/', url)
    response = api_client.patch(url, {'created_at': '2000-01-01T00:00:00Z', 'owner': 'carol'}, format='json')
    assert response.status_code == 200, status_message('SC-MAS-005', 200, response, 'Yalnızca salt okunur alan içeren kısmi güncelleme etkisizdir -> 200.')
