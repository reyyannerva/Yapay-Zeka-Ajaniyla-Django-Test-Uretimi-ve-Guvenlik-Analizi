from django.urls import path

from . import views

urlpatterns = [
    path("etkinlikler/", views.EtkinlikListesi.as_view(), name="etkinlik-listesi"),
    path("etkinlikler/<slug:slug>/", views.EtkinlikDetay.as_view(), name="etkinlik-detay"),
    path(
        "etkinlikler/<slug:slug>/katilimlar/",
        views.KatilimListesi.as_view(),
        name="katilim-listesi",
    ),
    path(
        "etkinlikler/<slug:slug>/katilimlar/<int:pk>/",
        views.KatilimDetay.as_view(),
        name="katilim-detay",
    ),
    path("mekanlar/", views.MekanListesi.as_view(), name="mekan-listesi"),
]
