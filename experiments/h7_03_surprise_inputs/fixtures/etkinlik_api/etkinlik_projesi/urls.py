from django.urls import include, path

from etkinlik import views

v1 = [
    path("etkinlikler/", include("etkinlik.urls")),
]

urlpatterns = [
    path("api/v1/", include(v1)),
    path("saglik/", views.SaglikView.as_view(), name="saglik"),
]
urlpatterns += [path(f"{sayfa}/", views.statik_sayfa, {"sayfa": sayfa}) for sayfa in ("hakkinda", "iletisim")]
