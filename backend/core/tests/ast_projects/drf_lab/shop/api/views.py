from rest_framework.response import Response
from rest_framework.views import APIView

from ..models import Product


class ExtraView(APIView):
    def patch(self, request, slug):
        Product.objects.get(slug=slug)
        return Response({})
