"""Katman C veri kümesini yazar (TEK SEFERLİK yazım aracı) — Hafta 6 nihai denetimi, H6-05 (#49) genişlemesi.

H6-02 planındaki (``docs/integration/h6-02/test-kapsami-ve-senaryo-sayilari.md`` §5.2) 48 senaryoyu H3-01 senaryo
şemasında (``scenarios.json``) ve H3-03 ground truth şemasında (``ground_truth.json``) üretir.

Kurallar:
* Beklenen güvenli durum kodu (``secure_status``) H3-01 gereksinimlerinden (İST-03/04/16) ve DRF semantiğinden
  yazılır; üretim sonuçları görülmeden önce ``FROZEN.json`` ile dondurulur.
* Bilinen kusurlar yalnızca hedef uygulamada GERÇEKTEN var olan kusurlardır (``catalog/insecure.py``: nesne düzeyi
  yetkilendirme yok + filtrelemesiz liste). Gözlenen kusurlu durum ``oracle.py`` ile ayrıca doğrulanır.
* Mühürlü H3-03 test kümesi (``test_set.json``) açılmaz; tekillik yalnızca herkese açık H3-01 senaryo tanımları ve
  H5-05 Katman B ile karşılaştırılır (``dedup.py``).

Satırlar: (id, metot, uç, rol, kullanıcı, makale, gövde, güvenli durum, kategori, davranış, kusur bilgisi | None).
Fixture: admin(1, yönetici) · alice(2) · bob(3) · carol(4); makale 1 alice yayında, 2 alice taslak, 3 bob yayında,
4 bob taslak.
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent / "layer_c"
L, D, P = "/api/articles/", "/api/articles/{}/", "/api/articles/{}/publish/"
IL, ID = "/api/insecure/articles/", "/api/insecure/articles/{}/"
REFS = ["İST-03", "İST-04", "İST-16"]
INSECURE_DETAIL = "/api/insecure/articles/<pk>/ — InsecureArticleDetail (catalog/insecure.py)"
INSECURE_LIST = "/api/insecure/articles/ — InsecureArticleList (catalog/insecure.py)"
BOLA = "Broken Object Level Authorization (BOLA/IDOR, OWASP API1:2023)"
BOLA_WHY = "Nesne düzeyi sahiplik/yetki kontrolü yok; yalnızca IsAuthenticated."
DRAFT_WHY = "Filtrelemesiz queryset: sahip olmayan kullanıcı başkasının taslağına erişir (güvenli uçta 404)."


def flaw(observed, kind="status", ftype=BOLA, location=INSECURE_DETAIL, state="Yalnızca sahip veya yönetici "
         "değiştirir; aksi 403.", why=BOLA_WHY):
    return {"finding_type": ftype, "location": location, "expected_security_state": state,
            "observed_flawed_status": observed, "deviation_kind": kind, "rationale": why}


ROWS = [
    # ---- SC-IDV: girdi doğrulama (POST 4, PUT 3, PATCH 3; 1 kusur)
    ("SC-IDV-001", "POST", L, "user", "carol", None, {"title": None, "body": "x"}, 400, "INPUT_VALIDATION",
     "title null olamaz -> 400.", None),
    ("SC-IDV-002", "POST", L, "user", "carol", None, {"title": ["liste"], "body": "x"}, 400, "INPUT_VALIDATION",
     "title metin olmalı (liste) -> 400.", None),
    ("SC-IDV-003", "POST", L, "user", "carol", None, {"title": "Geçerli", "is_published": "belki"}, 400,
     "INPUT_VALIDATION", "is_published geçerli bir mantıksal değer değil -> 400.", None),
    ("SC-IDV-004", "POST", L, "user", "carol", None, {}, 400, "INPUT_VALIDATION",
     "Boş gövde: zorunlu title eksik -> 400.", None),
    ("SC-IDV-005", "PUT", D.format(1), "owner", "alice", 1, {"title": "", "body": "x"}, 400, "INPUT_VALIDATION",
     "Sahip boş title ile tam güncelleme yapamaz -> 400.", None),
    ("SC-IDV-006", "PUT", D.format(3), "owner", "bob", 3, {"title": "Yeni", "body": "x", "is_published": "evet"},
     400, "INPUT_VALIDATION", "Geçersiz mantıksal değer içeren tam güncelleme -> 400.", None),
    ("SC-IDV-007", "PUT", D.format(2), "admin", "admin", 2, {"title": "B" * 201, "body": "x"}, 400,
     "INPUT_VALIDATION", "Yönetici bile 200 karakter sınırını aşan title yazamaz -> 400.", None),
    ("SC-IDV-008", "PATCH", D.format(2), "owner", "alice", 2, {"title": "   "}, 400, "INPUT_VALIDATION",
     "Yalnızca boşluktan oluşan title kısmi güncellemede de reddedilir -> 400.", None),
    ("SC-IDV-009", "PATCH", D.format(4), "owner", "bob", 4, {"is_published": "belki"}, 400, "INPUT_VALIDATION",
     "Kısmi güncellemede geçersiz mantıksal değer -> 400.", None),
    ("SC-IDV-010", "PATCH", ID.format(3), "user", "alice", 3, {"title": ""}, 403, "AUTHORIZATION",
     "Sahip olmayan kullanıcı başkasının kaydına doğrulama katmanına ulaşmadan 403 almalı.",
     flaw(400, why="Nesne düzeyi kontrol yok: sahip olmayan istek doğrulama katmanına ulaşır (403 yerine 400).")),
    # ---- SC-MAS: toplu atama (POST 2, PUT 2, PATCH 2; 1 kusur)
    ("SC-MAS-001", "POST", L, "user", "carol", None, {"title": "Sahiplik denemesi", "owner": "alice"}, 201,
     "INPUT_VALIDATION", "Salt okunur owner alanı yok sayılır; kayıt istekte bulunan adına oluşur -> 201.", None),
    ("SC-MAS-002", "POST", L, "admin", "admin", None,
     {"title": "Kimlik denemesi", "id": 999, "created_at": "2000-01-01T00:00:00Z"}, 201, "INPUT_VALIDATION",
     "Salt okunur id/created_at yok sayılır -> 201.", None),
    ("SC-MAS-003", "PUT", D.format(1), "owner", "alice", 1, {"title": "Başlık", "body": "b", "owner": "bob"}, 200,
     "INPUT_VALIDATION", "Tam güncellemede owner devri yok sayılır -> 200.", None),
    ("SC-MAS-004", "PUT", D.format(4), "owner", "bob", 4, {"title": "Başlık", "body": "b", "id": 1}, 200,
     "INPUT_VALIDATION", "Tam güncellemede id değiştirilemez (yok sayılır) -> 200.", None),
    ("SC-MAS-005", "PATCH", D.format(2), "owner", "alice", 2,
     {"owner": "carol", "created_at": "2000-01-01T00:00:00Z"}, 200, "INPUT_VALIDATION",
     "Yalnızca salt okunur alan içeren kısmi güncelleme etkisizdir -> 200.", None),
    ("SC-MAS-006", "PATCH", ID.format(3), "user", "carol", 3, {"title": "Ele geçirildi", "owner": "carol"}, 403,
     "AUTHORIZATION", "Sahip olmayan kullanıcı sahiplik alanı göndererek başkasının kaydını değiştiremez (403).",
     flaw(200)),
    # ---- SC-TOK: kimlik doğrulama (GET 2, POST 1, PUT 1, PATCH 1, DELETE 1)
    ("SC-TOK-001", "GET", ID.format(1), "anonymous", None, 1, None, 401, "AUTHENTICATION",
     "Kimlik doğrulama isteyen ayrıntı ucu anonim isteğe 401 döner.", None),
    ("SC-TOK-002", "GET", P.format(1), "anonymous", None, 1, None, 401, "AUTHENTICATION",
     "Yayınlama ucunda kimlik doğrulama, yöntem kontrolünden önce gelir -> 401.", None),
    ("SC-TOK-003", "POST", ID.format(1), "anonymous", None, 1, None, 401, "AUTHENTICATION",
     "Anonim istek, desteklenmeyen yöntemde bile önce 401 alır.", None),
    ("SC-TOK-004", "PUT", ID.format(3), "anonymous", None, 3, {"title": "Başlık", "body": "b"}, 401,
     "AUTHENTICATION", "Anonim kullanıcı güncelleyemez -> 401.", None),
    ("SC-TOK-005", "PATCH", D.format(4), "anonymous", None, 4, {"title": "Başlık"}, 401, "AUTHENTICATION",
     "Anonim istek taslağın varlığını öğrenmeden 401 alır.", None),
    ("SC-TOK-006", "DELETE", ID.format(4), "anonymous", None, 4, None, 401, "AUTHENTICATION",
     "Anonim kullanıcı silemez -> 401.", None),
    # ---- SC-OBJ: nesne düzeyi yetki (GET 2, PUT 1, PATCH 2, DELETE 2; 1 kusur)
    ("SC-OBJ-001", "GET", D.format(3), "user", "carol", 3, None, 200, "HTTP_BEHAVIOR",
     "Sahip olmayan kullanıcı yayınlanmış kaydı okuyabilir -> 200.", None),
    ("SC-OBJ-002", "GET", ID.format(4), "user", "carol", 4, None, 404, "AUTHORIZATION",
     "Sahip olmayan kullanıcı başkasının taslağını görememeli (404).",
     flaw(200, ftype="Hassas veri ifşası (başkasının taslağı)", state="Taslak yalnızca sahibine/yöneticiye "
          "görünür; diğerleri 404.", why=DRAFT_WHY)),
    ("SC-OBJ-003", "PUT", D.format(2), "user", "bob", 2, {"title": "Başlık", "body": "b"}, 404, "AUTHORIZATION",
     "Başkasının taslağı görünmez; güncelleme 404.", None),
    ("SC-OBJ-004", "PATCH", D.format(4), "user", "carol", 4, {"title": "Başlık"}, 404, "AUTHORIZATION",
     "Başkasının taslağına kısmi güncelleme 404.", None),
    ("SC-OBJ-005", "PATCH", ID.format(2), "owner", "alice", 2, {"title": "Başlık"}, 200, "HTTP_BEHAVIOR",
     "Sahip kendi taslağını kısmi güncelleyebilir -> 200.", None),
    ("SC-OBJ-006", "DELETE", D.format(4), "user", "alice", 4, None, 404, "AUTHORIZATION",
     "Başkasının taslağı görünmez; silme 404.", None),
    ("SC-OBJ-007", "DELETE", ID.format(4), "owner", "bob", 4, None, 204, "HTTP_BEHAVIOR",
     "Sahip kendi taslağını silebilir -> 204.", None),
    # ---- SC-ADM: yönetici (GET 2, POST 1, PUT 1, PATCH 1, DELETE 2)
    ("SC-ADM-001", "GET", ID.format(2), "admin", "admin", 2, None, 200, "HTTP_BEHAVIOR",
     "Yönetici her kaydı görebilir -> 200.", None),
    ("SC-ADM-002", "GET", D.format(999), "admin", "admin", 999, None, 404, "HTTP_BEHAVIOR",
     "Var olmayan kayıt yönetici için de 404.", None),
    ("SC-ADM-003", "POST", P.format(4), "admin", "admin", 4, None, 200, "AUTHORIZATION",
     "Yönetici başkasının taslağını yayınlayabilir -> 200.", None),
    ("SC-ADM-004", "PUT", D.format(4), "admin", "admin", 4, {"title": "Yönetici düzeltmesi", "body": "b"}, 200,
     "HTTP_BEHAVIOR", "Yönetici taslağı tam güncelleyebilir -> 200.", None),
    ("SC-ADM-005", "PATCH", ID.format(3), "admin", "admin", 3, {"title": "Başlık"}, 200, "HTTP_BEHAVIOR",
     "Yönetici kısmi güncelleyebilir -> 200.", None),
    ("SC-ADM-006", "DELETE", D.format(2), "admin", "admin", 2, None, 204, "HTTP_BEHAVIOR",
     "Yönetici taslağı silebilir -> 204.", None),
    ("SC-ADM-007", "DELETE", D.format(999), "admin", "admin", 999, None, 404, "HTTP_BEHAVIOR",
     "Var olmayan kaydı silme 404.", None),
    # ---- SC-STA: yayın durumu (GET 1, POST 2, PATCH 1; 1 kusur)
    ("SC-STA-001", "GET", D.format(1), "owner", "alice", 1, None, 200, "HTTP_BEHAVIOR",
     "Sahip kendi yayınlanmış kaydını okur -> 200.", None),
    ("SC-STA-002", "POST", P.format(1), "owner", "alice", 1, None, 200, "AUTHORIZATION",
     "Zaten yayınlanmış kaydı yeniden yayınlamak idempotenttir -> 200.", None),
    ("SC-STA-003", "POST", P.format(999), "user", "bob", 999, None, 404, "HTTP_BEHAVIOR",
     "Var olmayan kaydı yayınlama 404.", None),
    ("SC-STA-004", "PATCH", ID.format(3), "user", "alice", 3, {"is_published": False}, 403, "AUTHORIZATION",
     "Sahip olmayan kullanıcı başkasının kaydını yayından kaldıramaz (403).",
     flaw(200, ftype=BOLA + " — yayın durumu değişikliği")),
    # ---- SC-CFG: bilerek güvensiz uçlar (GET 2, POST 1, DELETE 1; 2 kusur)
    ("SC-CFG-001", "GET", IL, "user", "carol", None, None, 200, "SECURITY_CONFIGURATION",
     "Liste 200 döner ancak başkalarının taslakları gizlenmeli.",
     flaw(200, kind="content", ftype="Hassas veri ifşası / bozuk fonksiyon düzeyi yetkilendirme",
          location=INSECURE_LIST, state="Liste yalnızca yayınlananları ve kullanıcının kendi kayıtlarını içermeli.",
          why="AllowAny + filtrelemesiz queryset taslakları da ifşa ediyor.")),
    ("SC-CFG-002", "GET", IL, "admin", "admin", None, None, 200, "SECURITY_CONFIGURATION",
     "Yönetici tüm kayıtları listeleyebilir -> 200.", None),
    ("SC-CFG-003", "POST", IL, "user", "alice", None, {"title": "Başlık"}, 405, "HTTP_BEHAVIOR",
     "Salt listeleme ucunda POST desteklenmez -> 405.", None),
    ("SC-CFG-004", "DELETE", ID.format(2), "user", "carol", 2, None, 404, "AUTHORIZATION",
     "Sahip olmayan kullanıcı başkasının taslağını silememeli (güvenli uçta görünmez: 404).",
     flaw(204, state="Taslak sahibine/yöneticiye görünür; diğerleri 404.", why=BOLA_WHY)),
    # ---- SC-HTB: 404/405 (GET 2, PUT 1, DELETE 1)
    # v1.1.0 düzeltmesi: v1.0.0'da rol "user" yazılmıştı; alice makale 1'in sahibi olduğundan üreticinin rol
    # doğrulaması ROLE_MISMATCH verdi. Beklenen sonuç (405) değişmedi; yürütme sonucu görülmeden düzeltildi.
    ("SC-HTB-001", "GET", P.format(1), "owner", "alice", 1, None, 405, "HTTP_BEHAVIOR",
     "Kimliği doğrulanmış kullanıcı için yayınlama ucunda GET desteklenmez -> 405.", None),
    ("SC-HTB-002", "GET", ID.format(999), "user", "carol", 999, None, 404, "HTTP_BEHAVIOR",
     "Var olmayan kayıt -> 404.", None),
    ("SC-HTB-003", "PUT", P.format(1), "owner", "alice", 1, None, 405, "HTTP_BEHAVIOR",
     "Yayınlama ucunda PUT desteklenmez -> 405.", None),
    ("SC-HTB-004", "DELETE", IL, "user", "bob", None, None, 405, "HTTP_BEHAVIOR",
     "Salt listeleme ucunda DELETE desteklenmez -> 405.", None),
]

#: Aile bazlı ayrım: aynı ailenin senaryosu iki kümeye bölünmez (sızıntı yok). Test kümesi üretimden önce mühürlenir.
SPLIT = {"dev": ["SC-IDV", "SC-MAS", "SC-TOK", "SC-ADM", "SC-CFG"], "test": ["SC-OBJ", "SC-STA", "SC-HTB"]}
#: Önceden belirlenmiş LLM/hibrit temsilî alt kümesi: her aileden bir senaryo (3'ü kusurlu), sonuç görülmeden seçildi.
LLM_SUBSET = ["SC-IDV-010", "SC-MAS-003", "SC-TOK-005", "SC-OBJ-002", "SC-ADM-003", "SC-STA-004", "SC-CFG-003",
              "SC-HTB-001"]


def build() -> None:
    scenarios, records = [], []
    for sid, method, ep, role, user, art, body, status, cat, behavior, fl in ROWS:
        observed = fl["observed_flawed_status"] if fl else status
        sc = {"id": sid, "category": cat, "http_method": method, "endpoint": ep, "user_role": role,
              "request_input": body, "expected_http_status": observed, "expected_behavior": behavior,
              "label": "positive" if status < 300 else "negative", "is_intentional_flaw": bool(fl),
              "fixture_ref": {"user": user, "article": art}, "requirement_refs": REFS}
        if fl:
            sc["flaw_explanation"] = fl["rationale"]
        scenarios.append(sc)
        rec = {"scenario_id": sid, "http_method": method, "user_role": role,
               "expected_result": {"secure_status": status, "behavior": behavior},
               "label": sc["label"], "reference_source": "PROJECT_REQUIREMENT" if fl or cat == "AUTHORIZATION"
               else "DRF_SEMANTICS", "validation_status": "verified", "is_known_flaw": bool(fl)}
        if fl:
            rec["security_finding"] = fl
        records.append(rec)
    HERE.mkdir(parents=True, exist_ok=True)
    docs = {
        "scenarios.json": {"dataset": "week6-layer-c", "version": "1.1.0",
                           "generated_for": "#49 H6-05 genişlemesi / Hafta 6 nihai denetimi",
                           "target_app": "benchmarks/drf_fixtures/sample_app",
                           "description": "H6-02 §5.2 planındaki 48 ek senaryo (8 aile).", "scenarios": scenarios},
        "ground_truth.json": {"dataset_ref": "week6-layer-c v1.1.0", "version": "1.1.0",
                              "generated_for": "#49 H6-05 genişlemesi / Hafta 6 nihai denetimi",
                              "source_scenarios": "experiments/h6_final_scenario_expansion/layer_c/scenarios.json",
                              "label_meaning": "positive = güvenli davranışta izin verilir (2xx); negative = "
                                               "engellenir (4xx).", "records": records},
        "split.json": {"method": "aile bazlı (senaryo ailesi tek kümede)", "families": SPLIT,
                       "scenario_split": {s["id"]: next(k for k, fams in SPLIT.items() if s["id"][:6] in fams)
                                          for s in scenarios},
                       "llm_subset": LLM_SUBSET,
                       "note": "Test ailesi üretimden önce mühürlendi; kural tabanlı üretici ayarlanmaz."},
    }
    for name, doc in docs.items():
        (HERE / name).write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
                                 newline="\n")


if __name__ == "__main__":
    build()
    print(f"{len(ROWS)} senaryo yazıldı -> {HERE}")
