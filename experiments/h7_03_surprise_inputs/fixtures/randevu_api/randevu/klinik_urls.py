from django.urls import re_path

from . import views

urlpatterns = [
    re_path(r"^(?P<pk>[0-9]+)/$", views.klinik_detay, name="klinik-detay"),
]
