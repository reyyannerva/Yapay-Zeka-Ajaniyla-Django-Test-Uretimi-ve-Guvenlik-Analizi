from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

from core.api import health

urlpatterns = [
    path("admin/", admin.site.urls),
    # H8-01 / Issue #58 — container healthcheck'leri (kimlik doğrulamasız; yanıtta yalnızca ok/unavailable)
    path("api/health/live/", health.live, name="health-live"),
    path("api/health/ready/", health.ready, name="health-ready"),
    path("api/auth/", include("core.auth.urls")),  # H4-02 / Issue #34
    path("api/", include("core.projects.urls")),  # H4-03 / Issue #35
    path("api/", include("core.api.urls")),  # H4-04 / Issue #36 (analysis-runs, reference-requirements)
    # H4-05 / Issue #37 — OpenAPI 3 şeması, Swagger UI ve ReDoc (erişim: API_DOCS_PUBLIC)
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]

# H6-02 / #46: /api/ altında eşleşmeyen yollar ve DRF dışı beklenmeyen hatalar için standart JSON gövde.
handler404 = "core.api.errors.json_not_found"
handler500 = "core.api.errors.json_server_error"
