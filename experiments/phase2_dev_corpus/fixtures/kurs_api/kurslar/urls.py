from django.urls import path

from kurslar import views

urlpatterns = [
    path("kurslar/", views.KursListe.as_view(), name="liste"),
    path("kurslar/<slug:kod>/", views.KursDetay.as_view(), name="detay"),
    path("kurslar/<slug:kod>/kayit/", views.KursKayit.as_view(), name="kayit"),
    path("saglik/", views.saglik, name="saglik"),
]
