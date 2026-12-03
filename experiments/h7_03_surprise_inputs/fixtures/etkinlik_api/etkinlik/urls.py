from django.urls import path

from . import views

urlpatterns = [
    path("", views.EtkinlikListe.as_view(), name="etkinlik-liste"),
    path("<int:pk>/", views.EtkinlikDetay.as_view(), name="etkinlik-detay"),
    path("<int:pk>/kayit/", views.KayitOl.as_view(), name="etkinlik-kayit"),
    path("<int:pk>/katilimcilar/", views.KatilimciListe.as_view(), name="etkinlik-katilimcilar"),
]
