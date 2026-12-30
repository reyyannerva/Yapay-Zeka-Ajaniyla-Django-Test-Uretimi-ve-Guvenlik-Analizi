from django.conf import settings
from django.db import models
from django.utils import timezone


class Kategori(models.Model):
    ad = models.CharField(max_length=80)
    kod = models.CharField(max_length=10, unique=True)
    aylik_limit = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        ordering = ["id"]
        verbose_name = "kategori"
        verbose_name_plural = "kategoriler"

    def __str__(self):
        return f"{self.kod} - {self.ad}"


class Beyan(models.Model):
    class Durum(models.TextChoices):
        TASLAK = "TASLAK", "Taslak"
        GONDERILDI = "GONDERILDI", "Gönderildi"
        ONAYLANDI = "ONAYLANDI", "Onaylandı"
        REDDEDILDI = "REDDEDILDI", "Reddedildi"

    sahip = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="beyanlar"
    )
    kategori = models.ForeignKey(Kategori, on_delete=models.PROTECT, related_name="beyanlar")
    aciklama = models.CharField(max_length=200)
    tutar = models.DecimalField(max_digits=10, decimal_places=2)
    tarih = models.DateField()
    durum = models.CharField(max_length=12, choices=Durum.choices, default=Durum.TASLAK)
    onaylayan = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="onaylanan_beyanlar",
    )
    olusturulma = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-tarih", "-id"]
        verbose_name = "beyan"
        verbose_name_plural = "beyanlar"

    def __str__(self):
        return f"#{self.pk} {self.aciklama} ({self.tutar})"
