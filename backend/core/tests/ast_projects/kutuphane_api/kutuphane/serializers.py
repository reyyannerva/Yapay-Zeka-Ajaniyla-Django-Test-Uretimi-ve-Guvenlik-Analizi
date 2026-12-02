from rest_framework import serializers

from .models import Kitap


class KitapSerializer(serializers.ModelSerializer):
    class Meta:
        model = Kitap
        fields = ["id", "baslik", "yazar", "yayinda", "sahip"]
        read_only_fields = ["id", "sahip"]
