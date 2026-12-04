import re

from rest_framework import serializers

from kurslar.models import Kayit, Kurs


class KursSerializer(serializers.ModelSerializer):
    class Meta:
        model = Kurs
        fields = ["kod", "ad", "kontenjan"]

    def validate_kod(self, value):
        if not re.fullmatch(r"[A-Z]{3}[0-9]{3}", value):
            raise serializers.ValidationError("Kod üç büyük harf ve üç rakamdan oluşmalıdır.")
        return value

    def validate_kontenjan(self, value):
        if not 1 <= value <= 200:
            raise serializers.ValidationError("Kontenjan 1 ile 200 arasında olmalıdır.")
        return value


class KayitSerializer(serializers.ModelSerializer):
    class Meta:
        model = Kayit
        fields = ["aciklama"]
