from django.urls import path

from bellek import views

urlpatterns = [
    path("api/buyuk-rapor/", views.buyuk_rapor, name="buyuk-rapor"),
]
