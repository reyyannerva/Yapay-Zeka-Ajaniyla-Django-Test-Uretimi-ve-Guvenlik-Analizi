from django.conf import settings
from django.db import models


class Ekipman(models.Model):
    ad = models.CharField(max_length=120)
    seri_no = models.CharField(max_length=40, blank=True, default="")
    durum = models.CharField(max_length=20, default="depoda")
    sahip = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ekipmanlar")
