from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import IstatistikView, KitapViewSet

router = DefaultRouter()
router.register("kitaplar", KitapViewSet, basename="kitap")

urlpatterns = [
    path("istatistik/", IstatistikView.as_view(), name="istatistik"),
] + router.urls
