from rest_framework import serializers

from .models import Ekipman


class EkipmanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ekipman
        fields = ["id", "ad", "seri_no", "durum", "sahip"]
        read_only_fields = ["id", "durum", "sahip"]
