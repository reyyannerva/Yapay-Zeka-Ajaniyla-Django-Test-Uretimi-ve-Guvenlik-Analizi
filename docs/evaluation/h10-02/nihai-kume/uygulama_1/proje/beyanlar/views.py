from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Beyan, Kategori
from .permissions import BeyanSahibi, YoneticiVeyaSaltOkuma
from .serializers import BeyanSerializer, KategoriSerializer


class KategoriViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    queryset = Kategori.objects.all()
    serializer_class = KategoriSerializer
    permission_classes = [YoneticiVeyaSaltOkuma]


class BeyanViewSet(viewsets.ModelViewSet):
    serializer_class = BeyanSerializer
    permission_classes = [IsAuthenticated, BeyanSahibi]
    lookup_value_regex = r"\d+"

    def get_queryset(self):
        beyanlar = Beyan.objects.select_related("sahip", "kategori", "onaylayan")
        if self.request.user.is_staff:
            return beyanlar
        return beyanlar.filter(sahip=self.request.user)

    def perform_create(self, serializer):
        if serializer.validated_data["tarih"] > timezone.localdate():
            raise ValidationError({"tarih": ["Harcama tarihi bugünden ileri olamaz."]})
        serializer.save(sahip=self.request.user)

    def update(self, request, *args, **kwargs):
        beyan = self.get_object()
        if beyan.durum != Beyan.Durum.TASLAK:
            return Response(
                {"detail": "Yalnızca taslak durumundaki beyanlar düzenlenebilir."},
                status=status.HTTP_409_CONFLICT,
            )
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        beyan = get_object_or_404(Beyan, pk=kwargs["pk"])
        if beyan.durum != Beyan.Durum.TASLAK:
            return Response(
                {"detail": "Yalnızca taslak durumundaki beyanlar silinebilir."},
                status=status.HTTP_409_CONFLICT,
            )
        beyan.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    def gonder(self, request, pk=None):
        guncellenen = Beyan.objects.filter(pk=pk, durum=Beyan.Durum.TASLAK).update(
            durum=Beyan.Durum.GONDERILDI
        )
        if not guncellenen:
            if Beyan.objects.filter(pk=pk).exists():
                return Response(
                    {"detail": "Yalnızca taslak durumundaki beyanlar gönderilebilir."},
                    status=status.HTTP_409_CONFLICT,
                )
            raise NotFound()
        beyan = Beyan.objects.select_related("sahip", "kategori", "onaylayan").get(pk=pk)
        return Response(self.get_serializer(beyan).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def onayla(self, request, pk=None):
        beyan = get_object_or_404(Beyan.objects.select_related("sahip", "kategori"), pk=pk)
        if beyan.sahip_id == request.user.id:
            return Response(
                {"detail": "Kendi beyanınızı onaylayamazsınız."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if beyan.durum != Beyan.Durum.GONDERILDI:
            return Response(
                {"detail": "Yalnızca gönderilmiş beyanlar onaylanabilir."},
                status=status.HTTP_409_CONFLICT,
            )
        beyan.durum = Beyan.Durum.ONAYLANDI
        beyan.onaylayan = request.user
        beyan.save(update_fields=["durum", "onaylayan"])
        return Response(self.get_serializer(beyan).data)

    @action(detail=False, methods=["get"])
    def ozet(self, request):
        satirlar = (
            Beyan.objects.exclude(durum=Beyan.Durum.REDDEDILDI)
            .values("kategori__kod", "kategori__ad")
            .annotate(adet=Count("id"), toplam=Sum("tutar"))
            .order_by("kategori__kod")
        )
        return Response(
            [
                {
                    "kategori": satir["kategori__kod"],
                    "ad": satir["kategori__ad"],
                    "adet": satir["adet"],
                    "toplam": f"{satir['toplam']:.2f}",
                }
                for satir in satirlar
            ]
        )
