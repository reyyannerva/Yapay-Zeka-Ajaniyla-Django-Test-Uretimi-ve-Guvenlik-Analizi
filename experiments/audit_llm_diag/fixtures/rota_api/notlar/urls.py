from django.urls import path

from notlar import views

urlpatterns = [
    path("notlar/", views.NotListe.as_view(), name="liste"),
    path("notlar/<slug:slug>/", views.NotDetay.as_view(), name="detay"),
    path("notlar/<int:yil>/<slug:slug>/ozet/", views.NotYilOzeti.as_view(), name="yil-ozeti"),
]
