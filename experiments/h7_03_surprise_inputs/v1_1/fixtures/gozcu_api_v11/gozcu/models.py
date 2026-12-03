from django.db import models


class Gozlem(models.Model):
    ad = models.CharField(max_length=40, blank=True, default="")
