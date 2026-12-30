from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from .models import Etkinlik, Katilim, Mekan
from .permissions import OrganizatorVeyaYonetici
from .serializers import EtkinlikSerializer, KatilimSerializer, MekanSerializer


class EtkinlikListesi(generics.ListCreateAPIView):
    serializer_class = EtkinlikSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        return Etkinlik.objects.filter(yayinda=True).select_related("organizator", "mekan")

    def perform_create(self, serializer):
        serializer.save(organizator=self.request.user)


class EtkinlikDetay(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = EtkinlikSerializer
    permission_classes = [IsAuthenticatedOrReadOnly, OrganizatorVeyaYonetici]
    lookup_field = "slug"

    def get_queryset(self):
        etkinlikler = Etkinlik.objects.select_related("organizator", "mekan")
        if self.request.user.is_authenticated:
            return etkinlikler
        return etkinlikler.filter(yayinda=True)


class KatilimListesi(generics.ListCreateAPIView):
    serializer_class = KatilimSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated()]
        return []

    def get_etkinlik(self):
        if not hasattr(self, "_etkinlik"):
            etkinlik = get_object_or_404(
                Etkinlik.objects.select_related("organizator"), slug=self.kwargs["slug"]
            )
            kullanici = self.request.user
            if not etkinlik.yayinda and not (
                kullanici.is_staff or etkinlik.organizator_id == kullanici.id
            ):
                raise NotFound()
            self._etkinlik = etkinlik
        return self._etkinlik

    def get_queryset(self):
        etkinlik = self.get_etkinlik()
        katilimlar = etkinlik.katilimlar.select_related("katilimci", "etkinlik")
        kullanici = self.request.user
        if kullanici.is_authenticated and not (
            kullanici.is_staff or etkinlik.organizator_id == kullanici.id
        ):
            katilimlar = katilimlar.filter(katilimci=kullanici)
        return katilimlar

    def create(self, request, *args, **kwargs):
        etkinlik = self.get_etkinlik()
        if not etkinlik.yayinda:
            return Response(
                {"detail": "Yayımda olmayan etkinliğe kayıt yapılamaz."},
                status=status.HTTP_409_CONFLICT,
            )
        if etkinlik.katilimlar.filter(katilimci=request.user).exists():
            return Response(
                {"detail": "Bu etkinliğe zaten kayıtlısınız."}, status=status.HTTP_409_CONFLICT
            )
        if etkinlik.katilimlar.count() >= etkinlik.kontenjan:
            return Response({"detail": "Etkinliğin kontenjanı dolu."}, status=status.HTTP_409_CONFLICT)
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(etkinlik=self.get_etkinlik(), katilimci=self.request.user)


class KatilimDetay(generics.DestroyAPIView):
    serializer_class = KatilimSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Katilim.objects.filter(etkinlik__slug=self.kwargs["slug"]).select_related(
            "etkinlik", "katilimci"
        )


class MekanListesi(generics.ListCreateAPIView):
    queryset = Mekan.objects.all()
    serializer_class = MekanSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
