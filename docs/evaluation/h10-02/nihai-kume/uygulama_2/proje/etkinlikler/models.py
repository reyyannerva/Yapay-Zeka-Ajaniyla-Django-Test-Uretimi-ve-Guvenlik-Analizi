from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Mekan(models.Model):
    ad = models.CharField(max_length=120)
    adres = models.CharField(max_length=255)
    sorumlu_kisi = models.CharField(max_length=100)
    telefon = models.CharField(max_length=20)

    class Meta:
        ordering = ["id"]
        verbose_name = "mekan"
        verbose_name_plural = "mekanlar"

    def __str__(self):
        return self.ad


class Etkinlik(models.Model):
    organizator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="duzenledigi_etkinlikler"
    )
    baslik = models.CharField(max_length=150)
    slug = models.SlugField(max_length=80, unique=True)
    aciklama = models.TextField(blank=True)
    mekan = models.ForeignKey(Mekan, on_delete=models.PROTECT, related_name="etkinlikler")
    baslangic = models.DateTimeField()
    bitis = models.DateTimeField()
    kontenjan = models.PositiveIntegerField()
    yayinda = models.BooleanField(default=False)
    olusturulma = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["baslangic"]
        verbose_name = "etkinlik"
        verbose_name_plural = "etkinlikler"

    def __str__(self):
        return self.baslik

    def clean(self):
        if self.baslangic and self.bitis and self.bitis <= self.baslangic:
            raise ValidationError({"bitis": "Bitiş zamanı başlangıçtan sonra olmalıdır."})


class Katilim(models.Model):
    etkinlik = models.ForeignKey(Etkinlik, on_delete=models.CASCADE, related_name="katilimlar")
    katilimci = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="katilimlar"
    )
    mesaj = models.CharField(max_length=200, blank=True)
    kayit_tarihi = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["id"]
        verbose_name = "katılım"
        verbose_name_plural = "katılımlar"
        constraints = [
            models.UniqueConstraint(fields=["etkinlik", "katilimci"], name="tekil_katilim")
        ]

    def __str__(self):
        return f"{self.katilimci} @ {self.etkinlik}"
