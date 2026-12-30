from django.contrib import admin

from .models import Etkinlik, Katilim, Mekan


@admin.register(Mekan)
class MekanAdmin(admin.ModelAdmin):
    list_display = ["ad", "sorumlu_kisi", "telefon"]


@admin.register(Etkinlik)
class EtkinlikAdmin(admin.ModelAdmin):
    list_display = ["baslik", "organizator", "baslangic", "kontenjan", "yayinda"]
    list_filter = ["yayinda", "mekan"]
    prepopulated_fields = {"slug": ["baslik"]}


@admin.register(Katilim)
class KatilimAdmin(admin.ModelAdmin):
    list_display = ["etkinlik", "katilimci", "kayit_tarihi"]
