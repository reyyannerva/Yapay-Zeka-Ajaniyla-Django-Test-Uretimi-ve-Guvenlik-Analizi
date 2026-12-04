from django.conf import settings
from django.db import models


class Not(models.Model):
    baslik = models.CharField(max_length=80)
    slug = models.SlugField()
    sahip = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
