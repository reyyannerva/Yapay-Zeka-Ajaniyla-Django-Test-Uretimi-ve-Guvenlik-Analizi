from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone

telefon_dogrulayici = RegexValidator(
    regex=r"^05\d{9}$", message="Telefon 05 ile başlayan 11 haneli bir numara olmalıdır."
)


class Ilan(models.Model):
    class Tur(models.TextChoices):
        KEDI = "kedi", "Kedi"
        KOPEK = "kopek", "Köpek"
        TAVSAN = "tavsan", "Tavşan"
        KUS = "kus", "Kuş"

    class Durum(models.TextChoices):
        ACIK = "ACIK", "Açık"
        SAHIPLENDIRILDI = "SAHIPLENDIRILDI", "Sahiplendirildi"

    ilan_veren = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ilanlar"
    )
    ad = models.CharField(max_length=60)
    tur = models.CharField(max_length=10, choices=Tur.choices)
    yas_ay = models.PositiveSmallIntegerField()
    aciklama = models.TextField()
    sehir = models.CharField(max_length=60)
    durum = models.CharField(max_length=16, choices=Durum.choices, default=Durum.ACIK)
    olusturulma = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-olusturulma", "-id"]
        verbose_name = "ilan"
        verbose_name_plural = "ilanlar"

    def __str__(self):
        return f"{self.ad} ({self.get_tur_display()})"


class Basvuru(models.Model):
    class Durum(models.TextChoices):
        BEKLIYOR = "BEKLIYOR", "Bekliyor"
        KABUL = "KABUL", "Kabul edildi"
        RED = "RED", "Reddedildi"

    ilan = models.ForeignKey(
        Ilan, on_delete=models.SET_NULL, null=True, related_name="basvurular"
    )
    basvuran = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="basvurular"
    )
    gerekce = models.TextField()
    telefon = models.CharField(max_length=11, validators=[telefon_dogrulayici])
    durum = models.CharField(max_length=10, choices=Durum.choices, default=Durum.BEKLIYOR)
    olusturulma = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["id"]
        verbose_name = "başvuru"
        verbose_name_plural = "başvurular"

    def __str__(self):
        return f"Başvuru #{self.pk}"
