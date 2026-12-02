from django.urls import include, path

urlpatterns = [
    path("api/v1/", include("shop.urls")),
    path("api/v1/extra/", include(("shop.api.urls", "extra"), namespace="extra")),
]
