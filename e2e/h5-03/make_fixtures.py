"""E2E arşiv fixture'ları — H5-03 / #41.

Geçerli bir Django/DRF proje arşivi (ornek_api.zip — H6-07'den beri gerçek sample_app) ile geçersiz örnekleri üretir. Arşivdeki kod
yalnızca backend'in statik arşiv doğrulamasından geçirilir; hiçbir aşamada çalıştırılmaz.

    python make_fixtures.py --out /tmp/h5-03-fixtures
"""
import argparse
import io
import zipfile
from pathlib import Path

FILES = {
    "ornek_api/manage.py": (
        "#!/usr/bin/env python\nimport os\nimport sys\n\n"
        "if __name__ == '__main__':\n"
        "    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ornek_api.settings')\n"
        "    from django.core.management import execute_from_command_line\n"
        "    execute_from_command_line(sys.argv)\n"
    ),
    "ornek_api/ornek_api/__init__.py": "",
    "ornek_api/ornek_api/settings.py": (
        "SECRET_KEY = 'yalnizca-ornek'\nDEBUG = False\nALLOWED_HOSTS = ['localhost']\n"
        "INSTALLED_APPS = [\n    'django.contrib.auth',\n    'django.contrib.contenttypes',\n"
        "    'rest_framework',\n    'siparis',\n]\nROOT_URLCONF = 'ornek_api.urls'\n"
    ),
    "ornek_api/ornek_api/urls.py": (
        "from django.urls import path\nfrom siparis.views import SiparisListe\n\n"
        "urlpatterns = [path('api/siparisler/', SiparisListe.as_view())]\n"
    ),
    "ornek_api/siparis/__init__.py": "",
    "ornek_api/siparis/views.py": (
        "from rest_framework.permissions import IsAuthenticated\nfrom rest_framework.response import Response\n"
        "from rest_framework.views import APIView\n\n\nclass SiparisListe(APIView):\n"
        "    permission_classes = [IsAuthenticated]\n\n    def get(self, request):\n        return Response([])\n"
    ),
}


#: H6-07 / #76: analiz aşaması artık gerçek statik AST analizi yaptığından E2E arşivi, test verisi (fixture) ve
#: ORM modeli olan gerçek kontrollü DRF hedefidir (H3-01 sample_app). Kod yine yalnızca okunur, çalıştırılmaz.
SAMPLE_APP = Path(__file__).resolve().parents[2] / "benchmarks" / "drf_fixtures" / "sample_app"
_SKIP_PARTS = {"__pycache__", "tests", ".pytest_cache"}


def valid_zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(SAMPLE_APP.rglob("*")):
            rel = p.relative_to(SAMPLE_APP)
            if p.is_file() and not (_SKIP_PARTS & set(rel.parts)) and p.suffix in (".py", ".json", ".txt", ".ini"):
                zf.writestr("ornek_api/" + rel.as_posix(), p.read_bytes())
    return buf.getvalue()


def legacy_minimal_zip() -> bytes:
    """H5-03'ün ilk küçük örneği (yalnızca arşiv doğrulaması gösterimi için; üretim girdisi değildir)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in FILES.items():
            zf.writestr(name, content)
    return buf.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    out = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    (out / "ornek_api.zip").write_bytes(valid_zip())
    (out / "bozuk.zip").write_bytes(b"PK\x03\x04 bu bir zip degil")  # .zip uzantılı bozuk içerik
    (out / "gecerli_referans.json").write_text(
        # H6-06 / #50: referans, yüklenen projenin (sample_app) gerçek ucunu hedefler; değerler H3-03 bağımsız
        # referansından (SC-LST-001/002) alınmıştır. Analiz bu referansla gerçek AST üzerinden üretim yapar.
        '[{"requirement_code":"ACC-MAKALE-1","category":"ACCESS_RULE","title":"Makale listesi herkese açık",'
        '"expected_result":"Anonim ve kullanıcı listeyi görür (200).","specification":{"schema_version":1,'
        '"endpoint":"/api/articles/","method":"GET","expected_status_by_role":{"anonim":200,"kullanici":200}}},'
        '{"requirement_code":"ROL-KULLANICI","category":"ROLE","title":"Standart kullanıcı rolü",'
        '"specification":{"schema_version":1,"role":"kullanici"}}]',
        encoding="utf-8",
    )
    (out / "gecersiz_referans.json").write_text(
        '{"requirement_code":"ACC-HATALI","category":"ACCESS_RULE","title":"Geçersiz metot",'
        '"expected_result":"-","specification":{"schema_version":1,"endpoint":"/api/x/","method":"TRACE",'
        '"expected_status_by_role":{"anonim":401}}}',
        encoding="utf-8",
    )
    print(f"fixture'lar yazıldı: {out}")


if __name__ == "__main__":
    main()
