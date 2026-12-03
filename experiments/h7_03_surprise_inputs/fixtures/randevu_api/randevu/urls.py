from django.urls import include, path

from . import views

urlpatterns = [
    path("randevular/", views.randevu_liste, name="randevu-liste"),
    path("randevular/<int:pk>/", views.randevu_detay, name="randevu-detay"),
    path("klinikler/", include("randevu.klinik_urls")),
    path("durum/", views.durum, name="durum"),
]
