from django.urls import path

from .views import ExtraView

app_name = "extra"
urlpatterns = [path("items/<slug:slug>/", ExtraView.as_view(), name="item")]
