from django.urls import include, path
from rest_framework.routers import DefaultRouter

from siparisler.views import SiparisViewSet

router = DefaultRouter()
router.register("siparisler", SiparisViewSet, basename="siparis")

urlpatterns = [path("api/", include(router.urls))]
