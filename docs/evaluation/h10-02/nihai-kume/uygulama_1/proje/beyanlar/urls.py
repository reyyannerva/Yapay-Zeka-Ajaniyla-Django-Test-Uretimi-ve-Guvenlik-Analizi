from rest_framework.routers import SimpleRouter

from .views import BeyanViewSet, KategoriViewSet

router = SimpleRouter()
router.register("kategoriler", KategoriViewSet, basename="kategori")
router.register("beyanlar", BeyanViewSet, basename="beyan")

urlpatterns = router.urls
