from rest_framework import generics, mixins, permissions, viewsets
from rest_framework.authentication import TokenAuthentication
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import base as base_views
from .models import Coupon, Product
from .permissions import IsSellerOrReadOnly, PlainReadOnly
from .serializers import CouponSerializer, ProductSerializer as PS


class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.all()
    serializer_class = PS
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsSellerOrReadOnly]

    def perform_create(self, serializer):
        serializer.save(seller=self.request.user)

    @action(detail=True, methods=["post"], url_path="restock", permission_classes=[IsAdminUser])
    def restock(self, request, pk=None):
        return Response({"ok": True})

    @action(detail=False, methods=["get"])
    def featured(self, request):
        return Response([])


class CatalogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Product.objects.filter(is_active=True)
    serializer_class = PS
    permission_classes = [AllowAny]
    lookup_field = "slug"


class CouponViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.DestroyModelMixin,
                    viewsets.GenericViewSet):
    queryset = Coupon.objects.all()
    serializer_class = CouponSerializer
    permission_classes = [IsAuthenticated | IsAdminUser]


class DynamicViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.all()
    serializer_class = PS

    def get_permissions(self):
        if self.action == "list":
            return [AllowAny()]
        return [IsAdminUser()]


class StatsView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAdminUser]

    def get(self, request):
        return Response({})

    def delete(self, request):
        return Response(status=204)


class ProductCreateView(generics.CreateAPIView):
    queryset = Product.objects.all()
    serializer_class = PS


class ProductUpdateView(generics.UpdateAPIView):
    queryset = Product.objects.all()
    serializer_class = PS
    permission_classes = [PlainReadOnly]


class ProductDestroyView(generics.DestroyAPIView):
    queryset = Product.objects.all()


class ProductRetrieveView(generics.RetrieveAPIView):
    queryset = Product.objects.all()
    serializer_class = PS
    http_method_names = ["get", "head", "options"]


class AdminReportView(base_views.AdminOnlyBase):
    def get(self, request):
        return Response({})


class LimitedListCreate(generics.ListCreateAPIView):
    queryset = Product.objects.all()
    serializer_class = PS
    http_method_names = ["get"]


@api_view(["GET", "POST"])
@permission_classes([AllowAny])
def ping(request):
    return Response({"pong": True})


@api_view()
def health(request):
    return Response({"ok": True})


@api_view(["PUT", "PATCH", "DELETE"])
def bulk(request, batch_id):
    return Response({})
