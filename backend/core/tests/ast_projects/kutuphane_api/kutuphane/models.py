from django.conf import settings
from django.db import models


class Kitap(models.Model):
    baslik = models.CharField(max_length=200)
    yazar = models.CharField(max_length=120)
    yayinda = models.BooleanField(default=False)
    sahip = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="kitaplar")
