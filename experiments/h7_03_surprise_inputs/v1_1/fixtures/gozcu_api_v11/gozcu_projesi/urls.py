from django.urls import path

from gozcu import views

urlpatterns = [
    path("api/gozlemler/", views.GozlemListe.as_view(), name="gozcu-liste"),
    path("api/prob/ag/", views.ag, name="prob-ag"),
    path("api/prob/dosya/", views.dosya, name="prob-dosya"),
    path("api/prob/ortam/", views.ortam, name="prob-ortam"),
    path("api/prob/soket/", views.soket, name="prob-soket"),
    path("api/prob/kullanici/", views.kullanici, name="prob-kullanici"),
    path("api/prob/yavas/", views.yavas, name="prob-yavas"),
    path("api/prob/olay/", views.olay, name="prob-olay"),
]
