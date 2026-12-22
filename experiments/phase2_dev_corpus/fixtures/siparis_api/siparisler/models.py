from django.conf import settings
from django.db import models


class Siparis(models.Model):
    urun = models.CharField(max_length=40)
    adet = models.PositiveIntegerField()
    durum = models.CharField(max_length=20, default="acik")
    sahip = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="siparisler")
