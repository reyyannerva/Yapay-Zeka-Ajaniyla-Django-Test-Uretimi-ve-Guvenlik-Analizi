from django.urls import path

from .views import leaf as leaf_view

urlpatterns = [path("leaf/<uuid:item_id>/", leaf_view, name="leaf")]
