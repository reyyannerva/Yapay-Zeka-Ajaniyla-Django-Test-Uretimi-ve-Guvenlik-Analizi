import pytest
from django.contrib.auth.models import User
from django.urls import reverse
from h304_support import model_count, route_message, side_effect_message, snapshot, status_message
pytestmark = pytest.mark.django_db


def test_sc_adm_007_delete_admin_404(seeded_db, api_client):
    """SC-ADM-007 · DELETE /api/articles/999/ · admin (admin; fixture ilişkisi: yonetici) · beklenen 404
    
    Beklenen davranış: Var olmayan kaydı silme 404.
    Referans: ground_truth.json (DRF_SEMANTICS, verified); kategori: HTTP_BEHAVIOR
    Endpoint: EP-ARTICLE-DETAIL (article-detail), işlem: destroy; yan etki kuralı: resource_still_absent
    """
    api_client.force_authenticate(user=User.objects.get(username='admin'))
    url = reverse('article-detail', kwargs={'pk': 999})
    assert url == '/api/articles/999/', route_message('SC-ADM-007', '/api/articles/999/', url)
    response = api_client.delete(url)
    assert response.status_code == 404, status_message('SC-ADM-007', 404, response, 'Var olmayan kaydı silme 404.')
    after = snapshot('catalog.Article', 999, ['title', 'body', 'is_published'])
    assert after is None, side_effect_message('SC-ADM-007', 'resource_still_absent', None, after)
