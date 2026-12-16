from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import SAFE_METHODS, AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from kurslar.models import Kurs
from kurslar.serializers import KayitSerializer, KursSerializer


class KursListe(generics.ListCreateAPIView):
    queryset = Kurs.objects.all()
    serializer_class = KursSerializer

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [AllowAny()]
        return [IsAdminUser()]


class KursDetay(generics.RetrieveUpdateDestroyAPIView):
    queryset = Kurs.objects.all()
    serializer_class = KursSerializer
    lookup_field = "kod"

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [AllowAny()]
        if self.request.method == "DELETE":
            return [IsAuthenticated()]
        return [IsAdminUser()]


class KursKayit(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, kod):
        kurs = get_object_or_404(Kurs, kod=kod)
        if kurs.kayitlar.count() >= kurs.kontenjan:
            return Response({"detail": "Kontenjan dolu."}, status=status.HTTP_400_BAD_REQUEST)
        serializer = KayitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(kurs=kurs, ogrenci=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


def saglik(request):
    return JsonResponse({"durum": "ok"})
