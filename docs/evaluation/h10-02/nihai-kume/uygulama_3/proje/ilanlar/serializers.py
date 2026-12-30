from rest_framework import serializers

from .models import Basvuru, Ilan


class IlanSerializer(serializers.ModelSerializer):
    ilan_veren = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = Ilan
        fields = [
            "id",
            "ilan_veren",
            "ad",
            "tur",
            "yas_ay",
            "aciklama",
            "sehir",
            "durum",
            "olusturulma",
        ]
        read_only_fields = ["durum", "olusturulma"]


class BasvuruSerializer(serializers.ModelSerializer):
    ilan = serializers.PrimaryKeyRelatedField(read_only=True)
    basvuran = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = Basvuru
        fields = ["id", "ilan", "basvuran", "gerekce", "telefon", "durum", "olusturulma"]
        read_only_fields = ["durum", "olusturulma"]

    def to_internal_value(self, data):
        if hasattr(data, "get") and isinstance(data.get("telefon"), str):
            data = data.copy()
            data["telefon"] = data["telefon"].replace(" ", "")
        return super().to_internal_value(data)


class KararSerializer(serializers.Serializer):
    durum = serializers.ChoiceField(choices=[Basvuru.Durum.KABUL, Basvuru.Durum.RED])
