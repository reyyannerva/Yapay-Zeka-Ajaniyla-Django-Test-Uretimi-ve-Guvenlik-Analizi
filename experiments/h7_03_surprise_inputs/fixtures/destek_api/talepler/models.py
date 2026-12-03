from django.conf import settings
from django.db import models


class Talep(models.Model):
    baslik = models.CharField(max_length=160)
    aciklama = models.TextField(blank=True, default="")
    oncelik = models.CharField(max_length=10, default="normal")
    durum = models.CharField(max_length=10, default="acik")
    sahip = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="talepler")
