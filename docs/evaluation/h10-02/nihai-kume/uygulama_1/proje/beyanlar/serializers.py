from decimal import Decimal

from rest_framework import serializers

from .models import Beyan, Kategori


class KategoriSerializer(serializers.ModelSerializer):
    aylik_limit = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=Decimal("0.01")
    )

    class Meta:
        model = Kategori
        fields = ["id", "ad", "kod", "aylik_limit"]


class BeyanSerializer(serializers.ModelSerializer):
    sahip = serializers.SlugRelatedField(read_only=True, slug_field="username")
    onaylayan = serializers.SlugRelatedField(read_only=True, slug_field="username")
    tutar = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))

    class Meta:
        model = Beyan
        fields = [
            "id",
            "sahip",
            "kategori",
            "aciklama",
            "tutar",
            "tarih",
            "durum",
            "onaylayan",
            "olusturulma",
        ]
        read_only_fields = ["durum", "olusturulma"]
