from rest_framework import serializers

from siparisler.models import Siparis


class SiparisSerializer(serializers.ModelSerializer):
    class Meta:
        model = Siparis
        fields = ["id", "urun", "adet", "durum"]
        read_only_fields = ["id", "durum"]

    def validate_adet(self, value):
        if value < 1 or value > 100:
            raise serializers.ValidationError("Adet 1 ile 100 arasında olmalıdır.")
        return value
