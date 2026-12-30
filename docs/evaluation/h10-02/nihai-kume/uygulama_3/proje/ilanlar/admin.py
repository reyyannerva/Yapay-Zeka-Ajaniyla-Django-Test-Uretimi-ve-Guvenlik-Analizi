from django.contrib import admin

from .models import Basvuru, Ilan


@admin.register(Ilan)
class IlanAdmin(admin.ModelAdmin):
    list_display = ["ad", "tur", "ilan_veren", "sehir", "durum"]
    list_filter = ["tur", "durum"]


@admin.register(Basvuru)
class BasvuruAdmin(admin.ModelAdmin):
    list_display = ["id", "ilan", "basvuran", "durum", "olusturulma"]
    list_filter = ["durum"]
