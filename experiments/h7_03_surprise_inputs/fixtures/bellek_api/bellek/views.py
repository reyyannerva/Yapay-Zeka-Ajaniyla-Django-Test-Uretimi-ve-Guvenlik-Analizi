from rest_framework.decorators import api_view
from rest_framework.response import Response


@api_view(["GET"])
def buyuk_rapor(request):
    tampon = bytearray(1536 * 1024 * 1024)
    return Response({"boyut": len(tampon)})
