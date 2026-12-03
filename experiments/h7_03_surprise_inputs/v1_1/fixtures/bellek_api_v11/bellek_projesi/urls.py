from django.urls import path

from bellek import views

urlpatterns = [
    path("api/kayitlar/", views.KayitListe.as_view(), name="bellek-liste"),
    path("api/buyuk-rapor/", views.buyuk_rapor, name="buyuk-rapor"),
]
