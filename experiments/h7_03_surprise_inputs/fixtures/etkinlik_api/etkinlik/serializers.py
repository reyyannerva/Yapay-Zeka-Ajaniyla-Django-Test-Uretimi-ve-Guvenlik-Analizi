from rest_framework import serializers

from .models import Etkinlik


class EtkinlikSerializer(serializers.ModelSerializer):
    class Meta:
        model = Etkinlik
        fields = ["id", "baslik", "kontenjan", "aciklama", "sahip"]
        read_only_fields = ["id", "sahip"]
