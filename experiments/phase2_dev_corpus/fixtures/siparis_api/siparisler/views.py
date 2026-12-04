from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from siparisler.models import Siparis
from siparisler.serializers import SiparisSerializer


class SiparisViewSet(viewsets.ModelViewSet):
    serializer_class = SiparisSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Siparis.objects.filter(sahip=self.request.user)

    def perform_create(self, serializer):
        serializer.save(sahip=self.request.user)

    @action(detail=True, methods=["post"])
    def iptal(self, request, pk=None):
        siparis = self.get_object()
        siparis.durum = "iptal"
        siparis.save(update_fields=["durum"])
        return Response({"durum": siparis.durum})

    @action(detail=False, methods=["get"])
    def rapor(self, request):
        return Response({"toplam": Siparis.objects.count()})
