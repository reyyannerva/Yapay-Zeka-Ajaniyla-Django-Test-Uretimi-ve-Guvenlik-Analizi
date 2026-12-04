from django.urls import include, path

urlpatterns = [
    path("api/", include(("notlar.urls", "notlar"), namespace="notlar")),
]
