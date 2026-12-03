from django.urls import include, path
from rest_framework.routers import DefaultRouter

from talepler.views import TalepViewSet

router = DefaultRouter()
router.register("talepler", TalepViewSet, basename="talep")

urlpatterns = [
    path("api/", include(router.urls)),
]
