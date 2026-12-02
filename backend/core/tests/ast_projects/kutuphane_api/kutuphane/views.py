from rest_framework import viewsets
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from .izinler import SahibiVeyaSaltOkunur
from .models import Kitap
from .serializers import KitapSerializer


class KitapViewSet(viewsets.ModelViewSet):
    queryset = Kitap.objects.all()
    serializer_class = KitapSerializer
    permission_classes = [SahibiVeyaSaltOkunur]

    def perform_create(self, serializer):
        serializer.save(sahip=self.request.user)


class IstatistikView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        return Response({"kitap_sayisi": Kitap.objects.count()})
