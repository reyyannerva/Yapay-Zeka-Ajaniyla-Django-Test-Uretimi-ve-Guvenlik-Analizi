from django.conf import settings
from django.db import models


class Klinik(models.Model):
    ad = models.CharField(max_length=120)
    sehir = models.CharField(max_length=60, blank=True, default="")


class Randevu(models.Model):
    hasta = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="randevular")
    klinik = models.ForeignKey(Klinik, on_delete=models.CASCADE, related_name="randevular")
    tarih = models.CharField(max_length=32, blank=True, default="")
    notlar = models.TextField(blank=True, default="")
    onaylandi = models.BooleanField(default=False)
