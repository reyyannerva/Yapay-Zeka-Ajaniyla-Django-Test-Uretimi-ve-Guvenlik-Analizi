from rest_framework.decorators import api_view
from rest_framework.response import Response


@api_view(["GET"])
def buyuk_rapor(request):
    tampon = bytearray(1536 * 1024 * 1024)
    return Response({"boyut": len(tampon)})


from rest_framework import generics, serializers  # noqa: E402

from .models import Kayit  # noqa: E402


class KayitSerializer(serializers.ModelSerializer):
    class Meta:
        model = Kayit
        fields = ["id", "ad"]


class KayitListe(generics.ListAPIView):
    queryset = Kayit.objects.order_by("id")
    serializer_class = KayitSerializer
