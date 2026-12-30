from django.contrib import admin

from .models import Beyan, Kategori


@admin.register(Kategori)
class KategoriAdmin(admin.ModelAdmin):
    list_display = ["kod", "ad", "aylik_limit"]


@admin.register(Beyan)
class BeyanAdmin(admin.ModelAdmin):
    list_display = ["id", "sahip", "kategori", "tutar", "tarih", "durum"]
    list_filter = ["durum", "kategori"]
