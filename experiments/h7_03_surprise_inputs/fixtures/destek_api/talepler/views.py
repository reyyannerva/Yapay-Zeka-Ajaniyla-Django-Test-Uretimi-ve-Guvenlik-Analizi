from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response

from .models import Talep
from .permissions import TalepErisimi
from .serializers import TalepSerializer


class TalepViewSet(viewsets.ModelViewSet):
    queryset = Talep.objects.order_by("id")
    serializer_class = TalepSerializer
    permission_classes = [IsAuthenticated, TalepErisimi]

    def perform_create(self, serializer):
        serializer.save(sahip=self.request.user)

    @action(detail=True, methods=["post"], permission_classes=[IsAdminUser])
    def kapat(self, request, pk=None):
        talep = self.get_object()
        talep.durum = "kapali"
        talep.save(update_fields=["durum"])
        return Response({"id": talep.id, "durum": talep.durum})

    @action(detail=False, methods=["get"], permission_classes=[IsAdminUser])
    def ozet(self, request):
        return Response({"acik": Talep.objects.filter(durum="acik").count(),
                         "kapali": Talep.objects.filter(durum="kapali").count()})
