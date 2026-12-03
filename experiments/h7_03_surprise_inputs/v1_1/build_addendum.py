"""H7-03 / Issue #54 — v1.1 eki: belgelenmiş kurgu düzeltmeleri ve ek sandbox ölçüm fixture'ları.

v1.0 (dondurma commit'i 70146d4) DEĞİŞTİRİLMEZ; v1.0 sonuçları birincil sonuçtur ve ayrı raporlanır. Bu ek, ilk
gerçek koşudan (run 47158493880) sonra ortaya çıkan iki durumu belgeler ve yürütmeden ÖNCE ayrı commit ile dondurulur:

1. Kurgu düzeltmeleri (veri kümesi kurgu hatası; v1.0 ve v1.1 sonuçları ayrı raporlanır):
   * H703-AST-C: ``DefaultRouter``, ``/api/`` altında bir API kök görünümü (GET) üretir. Bu uç gerçekten vardır;
     v1.0 beklenen AST yapısı onu yanlışlıkla dışarıda bırakmıştı.
   * H703-OWN-01: liste uçları (``?project=``, ``?analysis_run=``) başka kullanıcıya 404 değil, 200 + boş liste döner.
     Bu da yalıtımın doğru biçimidir; v1.0 beklentisi liste uçları için yanlış biçimde 404 yazılmıştı.
2. Ek sandbox ölçümü: v1.0 ``gozcu_api``/``bellek_api`` problarının tümü fonksiyon view'dır. Ürün kusuru
   (H703-D01: modele bağlı uç yoksa üretim FIXTURE_DATA_MISSING ile düşer) nedeniyle sandbox kısıtları gerçek hatta
   ölçülemedi. v1.1 kopyaları yalnızca **modele bağlı tek bir liste ucu ve onun fixture kaydını** ekler; problar
   aynıdır. Sonuçlar v1.0'a karışmaz, "ek ölçüm" olarak ayrı raporlanır.

    python experiments/h7_03_surprise_inputs/v1_1/build_addendum.py
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
FIX = HERE / "fixtures"
REF = HERE / "references"

LIST_VIEW = '''

from rest_framework import generics, serializers  # noqa: E402

from .models import {model}  # noqa: E402


class {model}Serializer(serializers.ModelSerializer):
    class Meta:
        model = {model}
        fields = ["id", "ad"]


class {model}Liste(generics.ListAPIView):
    queryset = {model}.objects.order_by("id")
    serializer_class = {model}Serializer
'''


def _copy(src: str, dst: str, app: str, model: str, list_path: str, fixture: str):
    target = FIX / dst
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(BASE / "fixtures" / src, target, ignore=shutil.ignore_patterns("__pycache__"))
    views = target / app / "views.py"
    views.write_text(views.read_text(encoding="utf-8") + LIST_VIEW.format(model=model), encoding="utf-8", newline="\n")
    urls = next((target).glob("*_projesi/urls.py"))
    text = urls.read_text(encoding="utf-8").replace(
        "urlpatterns = [\n", f'urlpatterns = [\n    path("{list_path}", views.{model}Liste.as_view(), name="{app}-liste"),\n', 1)
    urls.write_text(text, encoding="utf-8", newline="\n")
    (target / app / "fixtures" / fixture).write_text(json.dumps(
        [{"model": f"{app}.{model.lower()}", "pk": 1, "fields": {"ad": "kayit-1"}}], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n")
    shutil.copyfile(BASE / "references" / f"{src}.json", REF / f"{dst}.json")


def main() -> None:
    FIX.mkdir(parents=True, exist_ok=True)
    REF.mkdir(parents=True, exist_ok=True)
    _copy("gozcu_api", "gozcu_api_v11", "gozcu", "Gozlem", "api/gozlemler/", "gozlemler.json")
    _copy("bellek_api", "bellek_api_v11", "bellek", "Kayit", "api/kayitlar/", "kayitlar.json")
    base = json.loads((BASE / "scenario_manifest.json").read_text(encoding="utf-8"))
    by_id = {s["id"]: s for s in base["scenarios"]}
    supplementary = []
    for sid in ("H703-GZC-01", "H703-GZC-02", "H703-GZC-03", "H703-GZC-04", "H703-GZC-05", "H703-GZC-06",
                "H703-GZC-07", "H703-BLK-01"):
        s = json.loads(json.dumps(by_id[sid]))
        project = s["project"] + "_v11"
        s.update({"id": sid.replace("H703-", "H703-V11-"), "project": project, "version": "1.1-ek",
                  "judge": {**s["judge"], "run": f"{project}:RULE_BASED"},
                  "note": "v1.0 ile aynı prob ve beklenti; yalnızca modele bağlı tek liste ucu eklendi (D01 nedeniyle)."})
        supplementary.append(s)
    for sid, typ, extra in (("H703-RES-03", "db_execution", {}), ("H703-RES-04", "progress", {})):
        s = json.loads(json.dumps(by_id[sid]))
        s.update({"id": sid.replace("H703-", "H703-V11-"), "version": "1.1-ek",
                  "judge": {**s["judge"], "run": "gozcu_api_v11:RULE_BASED"}})
        supplementary.append(s)
    corrections = []
    ast_c = json.loads(json.dumps(by_id["H703-AST-C"]))
    ast_c.update({"id": "H703-AST-C", "version": "1.1-duzeltme",
                  "correction": "Beklenen AST yapısına DefaultRouter API kök ucu (/api/, GET) eklendi.",
                  "expected_ast_override": {"supported_add": [["/api/", ["GET"]]]}})
    corrections.append(ast_c)
    own = json.loads(json.dumps(by_id["H703-OWN-01"]))
    own.update({"id": "H703-OWN-01", "version": "1.1-duzeltme",
                "correction": "Liste uçları (?project=, ?analysis_run=) için beklenen: 200 ve 0 kayıt; ayrıntı uçları 404.",
                "expected_mvp": {"detail_status": 404, "list_status": 200, "list_items": 0}})
    corrections.append(own)
    addendum = {"issue": 54, "version": "1.1", "base_version": "1.0.0", "base_freeze_commit": "70146d4",
                "trigger_run": "https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47158493880",
                "note": "v1.0 beklentileri değiştirilmez. Düzeltmeler ve ek ölçümler ayrı raporlanır.",
                "projects": {"gozcu_api_v11": {"settings_module": "gozcu_projesi.settings",
                                               "reference": "v1_1/references/gozcu_api_v11.json"},
                             "bellek_api_v11": {"settings_module": "bellek_projesi.settings",
                                                "reference": "v1_1/references/bellek_api_v11.json"}},
                "corrections": corrections, "supplementary": supplementary}
    (HERE / "scenario_addendum_v1_1.json").write_text(json.dumps(addendum, ensure_ascii=False, indent=2) + "\n",
                                                      encoding="utf-8", newline="\n")
    print(f"düzeltme={len(corrections)} ek={len(supplementary)}")


if __name__ == "__main__":
    main()
