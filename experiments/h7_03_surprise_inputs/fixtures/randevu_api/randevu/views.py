from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .models import Klinik, Randevu


def _ozet(randevu):
    return {"id": randevu.id, "klinik": randevu.klinik_id, "tarih": randevu.tarih, "notlar": randevu.notlar,
            "onaylandi": randevu.onaylandi}


@api_view(["GET", "POST"])
@permission_classes([AllowAny])
def randevu_liste(request):
    if request.method == "GET":
        return Response([_ozet(r) for r in Randevu.objects.order_by("id")])
    if not request.user.is_authenticated:
        return Response({"detail": "Kimlik doğrulama bilgileri verilmedi."}, status=401)
    klinik_id = request.data.get("klinik")
    if not klinik_id:
        return Response({"klinik": ["Bu alan zorunludur."]}, status=400)
    klinik = get_object_or_404(Klinik, pk=klinik_id)
    randevu = Randevu.objects.create(hasta=request.user, klinik=klinik, tarih=str(request.data.get("tarih", "")))
    return Response(_ozet(randevu), status=201)


@api_view(["GET", "PUT", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def randevu_detay(request, pk):
    randevu = get_object_or_404(Randevu, pk=pk)
    if randevu.hasta_id != request.user.id and not request.user.is_staff:
        return Response({"detail": "Bu randevu üzerinde yetkiniz yok."}, status=403)
    if request.method == "GET":
        return Response(_ozet(randevu))
    if request.method == "DELETE":
        randevu.delete()
        return Response(status=204)
    for alan in ("tarih", "notlar"):
        if alan in request.data:
            setattr(randevu, alan, str(request.data[alan]))
    randevu.save()
    return Response(_ozet(randevu))


@api_view(["GET"])
@permission_classes([AllowAny])
def klinik_detay(request, pk):
    klinik = get_object_or_404(Klinik, pk=pk)
    return Response({"id": klinik.id, "ad": klinik.ad, "sehir": klinik.sehir})


def durum(request):
    return JsonResponse({"durum": "calisiyor"})
