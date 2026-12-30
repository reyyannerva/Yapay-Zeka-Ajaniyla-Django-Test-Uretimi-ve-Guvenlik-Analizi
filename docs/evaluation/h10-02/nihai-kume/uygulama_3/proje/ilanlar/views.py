from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotAuthenticated
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Basvuru, Ilan
from .permissions import IlanSahibiVeyaYonetici
from .serializers import BasvuruSerializer, IlanSerializer, KararSerializer


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticatedOrReadOnly])
def ilan_listesi(request):
    if request.method == "GET":
        ilanlar = Ilan.objects.select_related("ilan_veren")
        return Response(IlanSerializer(ilanlar, many=True).data)

    serializer = IlanSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    serializer.save(ilan_veren=request.user)
    return Response(serializer.data, status=status.HTTP_201_CREATED)


class IlanDetay(APIView):
    permission_classes = [IsAuthenticatedOrReadOnly, IlanSahibiVeyaYonetici]

    def get_object(self, pk):
        return get_object_or_404(Ilan.objects.select_related("ilan_veren"), pk=pk)

    def get(self, request, pk):
        return Response(IlanSerializer(self.get_object(pk)).data)

    def put(self, request, pk):
        ilan = self.get_object(pk)
        self.check_object_permissions(request, ilan)
        serializer = IlanSerializer(ilan, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def patch(self, request, pk):
        ilan = self.get_object(pk)
        serializer = IlanSerializer(ilan, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, pk):
        ilan = self.get_object(pk)
        self.check_object_permissions(request, ilan)
        ilan.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["GET", "POST"])
def ilan_basvurulari(request, ilan_id):
    ilan = get_object_or_404(Ilan, pk=ilan_id)
    kullanici = request.user

    if request.method == "GET":
        if kullanici.is_authenticated and not (
            kullanici.is_staff or ilan.ilan_veren_id == kullanici.id
        ):
            return Response(
                {"detail": "Başvuruları yalnızca ilan sahibi görebilir."},
                status=status.HTTP_403_FORBIDDEN,
            )
        basvurular = ilan.basvurular.select_related("basvuran")
        return Response(BasvuruSerializer(basvurular, many=True).data)

    if not kullanici.is_authenticated:
        raise NotAuthenticated()
    if ilan.ilan_veren_id == kullanici.id:
        return Response(
            {"detail": "Kendi ilanınıza başvuramazsınız."}, status=status.HTTP_403_FORBIDDEN
        )
    serializer = BasvuruSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    serializer.save(ilan=ilan, basvuran=kullanici)
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(["GET", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def basvuru_detay(request, pk):
    basvuru = get_object_or_404(Basvuru.objects.select_related("basvuran", "ilan"), pk=pk)

    if request.method == "GET":
        return Response(BasvuruSerializer(basvuru).data)

    if basvuru.basvuran_id != request.user.id:
        raise Http404
    if basvuru.durum != Basvuru.Durum.BEKLIYOR:
        return Response(
            {"detail": "Yalnızca bekleyen başvurular değiştirilebilir."},
            status=status.HTTP_409_CONFLICT,
        )

    if request.method == "PATCH":
        serializer = BasvuruSerializer(basvuru, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    basvuru.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


class BasvuruKarar(APIView):
    permission_classes = [IsAuthenticated]

    def put(self, request, pk):
        basvuru = get_object_or_404(Basvuru.objects.select_related("ilan"), pk=pk)
        serializer = KararSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            basvuru.durum = serializer.validated_data["durum"]
            basvuru.save(update_fields=["durum"])
            if basvuru.durum == Basvuru.Durum.KABUL and basvuru.ilan is not None:
                basvuru.ilan.durum = Ilan.Durum.SAHIPLENDIRILDI
                basvuru.ilan.save(update_fields=["durum"])
        return Response(BasvuruSerializer(basvuru).data)
