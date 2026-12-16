"""API URL'leri — H4-04 / Issue #36. config/urls.py altında /api/ ile bağlanır."""
from rest_framework.routers import SimpleRouter

from .views import AnalysisRunViewSet, GeneratedTestViewSet, ReferenceRequirementViewSet, ReportViewSet

router = SimpleRouter()
router.register("analysis-runs", AnalysisRunViewSet, basename="analysis-run")
router.register("generated-tests", GeneratedTestViewSet, basename="generated-test")
router.register("reference-requirements", ReferenceRequirementViewSet, basename="reference-requirement")
router.register("reports", ReportViewSet, basename="report")  # PDQ-REPORT

urlpatterns = router.urls
