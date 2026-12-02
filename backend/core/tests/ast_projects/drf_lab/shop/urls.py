from django.urls import path, re_path
from rest_framework.routers import DefaultRouter

from . import views
from .views import StatsView as Stats

router = DefaultRouter()
router.register(r"products", views.ProductViewSet, basename="product")
router.register("catalog", views.CatalogViewSet)
router.register(r"coupons", views.CouponViewSet, basename="coupon")
router.register(r"dynamic", views.DynamicViewSet, basename="dynamic")

product_detail = views.ProductViewSet.as_view({"get": "retrieve", "delete": "destroy"})

urlpatterns = [
    path("stats/", Stats.as_view(), name="stats"),
    path("products-new/", views.ProductCreateView.as_view(), name="product-new"),
    path("products-edit/<int:pk>/", views.ProductUpdateView.as_view(), name="product-edit"),
    path("products-remove/<int:pk>/", views.ProductDestroyView.as_view(), name="product-remove"),
    path("products-view/<int:pk>/", views.ProductRetrieveView.as_view(), name="product-view"),
    path("admin-report/", views.AdminReportView.as_view(), name="admin-report"),
    path("limited/", views.LimitedListCreate.as_view(), name="limited"),
    path("ping/", views.ping, name="ping"),
    path("health/", views.health, name="health"),
    re_path(r"^bulk/(?P<batch_id>[0-9]+)/$", views.bulk, name="bulk"),
    path("manual/<int:pk>/", product_detail, name="manual-detail"),
]
urlpatterns += router.urls
