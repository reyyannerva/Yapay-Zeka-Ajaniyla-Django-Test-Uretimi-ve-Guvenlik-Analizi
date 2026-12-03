from django.urls import path

from ekipman import views

urlpatterns = [
    path("api/ekipmanlar/", views.EkipmanListe.as_view(), name="ekipman-liste"),
    path("api/ekipmanlar/<int:pk>/", views.EkipmanDetay.as_view(), name="ekipman-detay"),
    path("api/ekipmanlar/<int:pk>/odunc/", views.OduncAl.as_view(), name="ekipman-odunc"),
    path("api/bakim-raporu/", views.BakimRaporu.as_view(), name="bakim-raporu"),
]
