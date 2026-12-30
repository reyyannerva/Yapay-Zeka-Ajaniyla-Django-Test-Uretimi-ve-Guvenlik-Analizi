from rest_framework import serializers

from .models import Etkinlik, Katilim, Mekan


class MekanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Mekan
        fields = ["id", "ad", "adres", "sorumlu_kisi", "telefon"]


class EtkinlikSerializer(serializers.ModelSerializer):
    organizator = serializers.SlugRelatedField(read_only=True, slug_field="username")
    kontenjan = serializers.IntegerField(min_value=1)
    katilimci_sayisi = serializers.IntegerField(source="katilimlar.count", read_only=True)

    class Meta:
        model = Etkinlik
        fields = [
            "id",
            "baslik",
            "slug",
            "aciklama",
            "mekan",
            "baslangic",
            "bitis",
            "kontenjan",
            "yayinda",
            "organizator",
            "katilimci_sayisi",
        ]


class KatilimSerializer(serializers.ModelSerializer):
    etkinlik = serializers.SlugRelatedField(read_only=True, slug_field="slug")
    katilimci = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = Katilim
        fields = ["id", "etkinlik", "katilimci", "mesaj", "kayit_tarihi"]
        read_only_fields = ["kayit_tarihi"]
