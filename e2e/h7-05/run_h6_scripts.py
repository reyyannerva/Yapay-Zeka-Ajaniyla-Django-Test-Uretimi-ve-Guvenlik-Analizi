"""H6-02 / H6-06 / H6-07 gerçek entegrasyon betiklerini CI'da DEĞİŞTİRMEDEN çalıştırır — H7-05 / Issue #56.

Amaç: H6 betik kanıtı yalnızca geliştirici makinesinde (yerel PostgreSQL + Redis) üretilmişti; CI'da hiç
çalışmıyordu (H7-05 "betik kanıt boşluğu"). Bu sarmalayıcı her betiği olduğu gibi çalıştırır (Groq çağrısı YOK),
sonuç JSON'unu kanıt dizinine kopyalar ve denetimleri değerlendirir.

Kasıtlı davranış değişikliği: H7-05 D01 düzeltmesiyle "fixture verisi olmayan proje" artık bütünüyle
``FIXTURE_DATA_MISSING`` ile düşmez; fixture gerektirmeyen (anonim) vakalar üretilir, diğerleri gerekçeli atlanır.
Tarihsel betiklerin iki denetimi (H6-06 E-12, H6-07 A-10) eski davranışı sabitler. Bu denetimler betikte
değiştirilmez; burada yalnızca YENİ davranışın beklenen biçimi doğrulanır. Diğer tüm denetimler PASS olmalıdır.

Ortam uyarlaması (H8-03 / #60): H6-02 betiği R-12'de (worker logunda sahte Gemini anahtarının maskelenmesi)
``gemini-1.5-flash`` modelini açıkça ister. H8-03'te sağlayıcıda artık bulunmayan bu model varsayılandan ve
dolayısıyla varsayılan izin listesinden çıkarıldı; betik değiştirilmeden çalışsın diye model, betiğin R-08'de
kullandığı yöntemle (yönetici izin listesine eklemiş gibi) yalnızca bu alt süreç için ``GEMINI_ALLOWED_MODELS``'a
eklenir. Denetimin sınadığı şey (canary anahtarın hiçbir çıktıya yazılmaması) değişmez.

Kullanım (depo kökünden): python e2e/h7-05/run_h6_scripts.py <kanıt_dizini>
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = ("h6-02", "h6-06", "h6-07")
#: Betik başına ek ortam (betikler değiştirilmez; bkz. modül açıklaması).
SCRIPT_ENV = {"h6-02": {"GEMINI_ALLOWED_MODELS": "gemini-3.1-flash-lite,gemini-1.5-flash"}}


def _e12(detail: dict) -> bool:
    got = detail.get("error_codes") or []
    return (len(got) == 3 and got[0] == "REFERENCE_MISSING(400)" and got[2] == "REFERENCE_INVALID"
            and got[1] != "FIXTURE_DATA_MISSING")


def _a10(detail: dict) -> bool:
    return (detail.get("error_code") != "FIXTURE_DATA_MISSING"
            and (detail.get("ast_stats") or {}).get("endpoints") == 3)


INTENDED_CHANGES = {
    ("h6-06", "E-12"): ("D01: fixture'sız proje FIXTURE_DATA_MISSING ile düşmez; diğer iki hata kodu aynı kalır", _e12),
    ("h6-07", "A-10"): ("D01: fixture'sız demo projesi FIXTURE_DATA_MISSING ile düşmez; AST yine 3 uç bulur", _a10),
}


def main(evidence: Path) -> int:
    evidence.mkdir(parents=True, exist_ok=True)
    summary: dict = {"scripts": {}, "llm_calls": 0}
    ok_all = True
    for name in SCRIPTS:
        script = REPO / "docs/integration" / name / "scripts/real_integration.py"
        out_json = REPO / "docs/integration" / name / "evidence/real_integration_results.json"
        before = out_json.read_bytes() if out_json.exists() else None
        log = evidence / f"{name}.log"
        with log.open("w", encoding="utf-8") as fh:
            proc = subprocess.run([sys.executable, str(script)], cwd=REPO, stdout=fh, stderr=subprocess.STDOUT,
                                  timeout=1500, env={**os.environ, **SCRIPT_ENV.get(name, {})})
        entry: dict = {"exit_code": proc.returncode, "checks": [], "unexpected_failures": [], "intended_changes": []}
        produced = out_json.exists() and out_json.read_bytes() != before
        if not produced:
            entry["error"] = "betik sonuç dosyası üretmedi"
            ok_all = False
        else:
            data = json.loads(out_json.read_text(encoding="utf-8"))
            shutil.copyfile(out_json, evidence / f"{name}_results.json")
            for r in data.get("results", []):
                entry["checks"].append({"id": r["id"], "status": r["status"]})
                if r["status"] == "PASS":
                    continue
                change = INTENDED_CHANGES.get((name, r["id"]))
                if change and change[1](r.get("detail") or {}):
                    entry["intended_changes"].append({"id": r["id"], "reason": change[0], "detail": r.get("detail")})
                else:
                    entry["unexpected_failures"].append({"id": r["id"], "title": r.get("title"),
                                                         "detail": r.get("detail")})
            if entry["unexpected_failures"] or not entry["checks"]:
                ok_all = False
        # Tarihsel kanıt dosyası CI çalışma alanında bile geri yüklenir (depoya yazılmaz, yalnızca temizlik).
        if before is not None:
            out_json.write_bytes(before)
        summary["scripts"][name] = entry
        passed = sum(c["status"] == "PASS" for c in entry["checks"])
        print(f"{name}: {passed}/{len(entry['checks'])} PASS, kasıtlı değişiklik "
              f"{[c['id'] for c in entry['intended_changes']]}, beklenmeyen {[c['id'] for c in entry['unexpected_failures']]}"
              f"{' — ' + entry['error'] if 'error' in entry else ''}")
    summary["ok"] = ok_all
    (evidence / "h6_scripts_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                                       encoding="utf-8")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
