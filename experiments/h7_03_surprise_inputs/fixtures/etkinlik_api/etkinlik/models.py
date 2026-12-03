from django.conf import settings
from django.db import models


class Etkinlik(models.Model):
    baslik = models.CharField(max_length=160, blank=True, default="")
    kontenjan = models.PositiveIntegerField(default=0)
    aciklama = models.TextField(blank=True, default="")
    sahip = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="etkinlikler")


class Katilim(models.Model):
    etkinlik = models.ForeignKey(Etkinlik, on_delete=models.CASCADE, related_name="katilimlar")
    ad = models.CharField(max_length=80, blank=True, default="")
