from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from notlar.models import Not


class NotListe(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response([n.slug for n in Not.objects.filter(sahip=request.user)])


class NotDetay(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, slug):
        return Response({"slug": slug})


class NotYilOzeti(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, yil, slug):
        return Response({"yil": yil, "slug": slug})
