from rest_framework import serializers

from .models import Talep


class TalepSerializer(serializers.ModelSerializer):
    class Meta:
        model = Talep
        fields = ["id", "baslik", "aciklama", "oncelik", "durum", "sahip"]
        read_only_fields = ["id", "durum", "sahip"]
