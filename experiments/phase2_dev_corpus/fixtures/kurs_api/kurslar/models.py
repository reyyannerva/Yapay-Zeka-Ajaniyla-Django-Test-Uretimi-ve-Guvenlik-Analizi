from django.conf import settings
from django.db import models


class Kurs(models.Model):
    kod = models.CharField(max_length=6, unique=True)
    ad = models.CharField(max_length=80)
    kontenjan = models.PositiveSmallIntegerField()


class Kayit(models.Model):
    kurs = models.ForeignKey(Kurs, on_delete=models.CASCADE, related_name="kayitlar")
    ogrenci = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="kayitlar")
    aciklama = models.CharField(max_length=200, blank=True, default="")
