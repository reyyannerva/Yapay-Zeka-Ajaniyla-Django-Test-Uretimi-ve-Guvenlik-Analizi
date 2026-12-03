from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views import View
from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.views import APIView

from .izinler import SahibiVeyaOkuma, katilimci_izinleri
from .models import Etkinlik, Katilim
from .serializers import EtkinlikSerializer


class EtkinlikListe(generics.ListCreateAPIView):
    queryset = Etkinlik.objects.order_by("id")
    serializer_class = EtkinlikSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def perform_create(self, serializer):
        serializer.save(sahip=self.request.user)


class EtkinlikDetay(generics.RetrieveUpdateDestroyAPIView):
    queryset = Etkinlik.objects.all()
    serializer_class = EtkinlikSerializer
    permission_classes = [IsAuthenticatedOrReadOnly, SahibiVeyaOkuma]


class KayitOl(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, pk):
        etkinlik = get_object_or_404(Etkinlik, pk=pk)
        katilim = Katilim.objects.create(etkinlik=etkinlik, ad=str(request.data.get("ad", "")))
        return Response({"id": katilim.id, "etkinlik": etkinlik.id}, status=201)


class KatilimciListe(APIView):
    permission_classes = katilimci_izinleri()

    def get(self, request, pk):
        etkinlik = get_object_or_404(Etkinlik, pk=pk)
        return Response([{"id": k.id, "ad": k.ad} for k in etkinlik.katilimlar.order_by("id")])


class SaglikView(View):
    def get(self, request):
        return JsonResponse({"durum": "calisiyor"})


def statik_sayfa(request, sayfa):
    return JsonResponse({"sayfa": sayfa})
