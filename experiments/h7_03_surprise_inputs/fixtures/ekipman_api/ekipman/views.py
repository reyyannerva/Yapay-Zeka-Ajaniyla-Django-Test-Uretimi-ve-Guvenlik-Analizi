from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Ekipman
from .permissions import SahipVeyaPersonel
from .serializers import EkipmanSerializer


class EkipmanListe(generics.ListCreateAPIView):
    queryset = Ekipman.objects.order_by("id")
    serializer_class = EkipmanSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        serializer.save(sahip=self.request.user)


class EkipmanDetay(generics.RetrieveUpdateDestroyAPIView):
    queryset = Ekipman.objects.all()
    serializer_class = EkipmanSerializer
    permission_classes = [IsAuthenticated, SahipVeyaPersonel]


class OduncAl(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        ekipman = get_object_or_404(Ekipman, pk=pk)
        ekipman.durum = "oduncte"
        ekipman.save(update_fields=["durum"])
        return Response({"id": ekipman.id, "durum": ekipman.durum})


class BakimRaporu(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"toplam": Ekipman.objects.count(),
                         "oduncte": Ekipman.objects.filter(durum="oduncte").count()})
