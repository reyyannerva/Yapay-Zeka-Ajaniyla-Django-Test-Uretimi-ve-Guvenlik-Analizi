from django.urls import path

from . import views

urlpatterns = [
    path("ilanlar/", views.ilan_listesi, name="ilan-listesi"),
    path("ilanlar/<int:pk>/", views.IlanDetay.as_view(), name="ilan-detay"),
    path("ilanlar/<int:ilan_id>/basvurular/", views.ilan_basvurulari, name="ilan-basvurulari"),
    path("basvurular/<int:pk>/", views.basvuru_detay, name="basvuru-detay"),
    path("basvurular/<int:pk>/karar/", views.BasvuruKarar.as_view(), name="basvuru-karar"),
]
