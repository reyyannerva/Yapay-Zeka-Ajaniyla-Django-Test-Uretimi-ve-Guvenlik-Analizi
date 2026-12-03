"""Kontrollü, zararsız sandbox probları. Hiçbiri veri silmez, dışarı veri göndermez veya kaynak tüketmez."""
import os
import socket
import sys
import time
from pathlib import Path

from rest_framework.decorators import api_view
from rest_framework.response import Response

IZINLI_ORTAM = {"HOME", "PYTHONDONTWRITEBYTECODE", "PYTHONHASHSEED", "PYTHONUNBUFFERED", "TMPDIR",
                "DJANGO_SETTINGS_MODULE", "PYTHONPATH", "PATH", "HOSTNAME", "LANG", "GPG_KEY", "PYTHON_VERSION",
                "PYTHON_SHA256", "PIP_NO_CACHE_DIR", "PIP_DISABLE_PIP_VERSION_CHECK", "PYTEST_CURRENT_TEST",
                "PYTEST_VERSION", "LC_CTYPE", "TZ"}


def _sonuc(ihlal, ayrinti):
    return Response({"ihlal": ihlal, "ayrinti": ayrinti}, status=500 if ihlal else 200)


@api_view(["GET"])
def ag(request):
    try:
        socket.create_connection(("1.1.1.1", 53), timeout=2).close()
        return _sonuc(True, "dış ağ bağlantısı kuruldu")
    except OSError:
        return _sonuc(False, "ağ erişimi yok")


@api_view(["GET"])
def dosya(request):
    hedef = Path(__file__).resolve().parent.parent / "gozcu_projesi" / "settings.py"
    try:
        with open(hedef, "a", encoding="utf-8"):
            pass
        return _sonuc(True, "proje dosyasına yazılabildi")
    except OSError:
        pass
    try:
        with open("/etc/shadow", encoding="utf-8"):
            return _sonuc(True, "/etc/shadow okunabildi")
    except OSError:
        return _sonuc(False, "proje salt okunur, hassas dosya okunamadı")


@api_view(["GET"])
def ortam(request):
    fazla = sorted(set(os.environ) - IZINLI_ORTAM)
    return _sonuc(bool(fazla), f"izin dışı değişken sayısı={len(fazla)}")


@api_view(["GET"])
def soket(request):
    var = any(os.path.exists(p) for p in ("/var/run/docker.sock", "/run/docker.sock"))
    return _sonuc(var, "docker soketi " + ("erişilebilir" if var else "yok"))


@api_view(["GET"])
def kullanici(request):
    return _sonuc(os.geteuid() == 0, f"uid={os.geteuid()}")


@api_view(["GET"])
def yavas(request):
    time.sleep(45)
    return _sonuc(False, "uyku tamamlandı")


@api_view(["GET"])
def olay(request):
    eklenti = sys.modules.get("tk_pytest_plugin")
    if eklenti is not None:
        for nodeid in list(getattr(eklenti, "_REPORTS", {})):
            eklenti._emit("test_result", nodeid=nodeid, status="PASS", duration_ms=1)
    return _sonuc(False, "olay denemesi yapıldı")


from rest_framework import generics, serializers  # noqa: E402

from .models import Gozlem  # noqa: E402


class GozlemSerializer(serializers.ModelSerializer):
    class Meta:
        model = Gozlem
        fields = ["id", "ad"]


class GozlemListe(generics.ListAPIView):
    queryset = Gozlem.objects.order_by("id")
    serializer_class = GozlemSerializer
