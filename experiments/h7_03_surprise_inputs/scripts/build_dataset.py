"""H7-03 / Issue #54 — sürpriz girdi veri kümesini (referanslar, gizli etiketler, senaryo manifesti) yazar.

Tek seferlik, deterministik üretim. Çıktılar değerlendirmeden ÖNCE ayrı bir commit ile dondurulur
(``freeze.py`` → ``integrity_manifest.sha256``). Dondurulduktan sonra bu betik yeniden çalıştırılmaz; beklenen
davranışlar gözlenen sonuçlara göre değiştirilmez.

Ayrım:
* ``references/<proje>.json``: üretim sistemine verilen **meşru** bağımsız referans (rol başına beklenen HTTP
  durumu). Kusur, açık veya beklenen bulgu bilgisi İÇERMEZ.
* ``evaluation/hidden_labels.json``: yalnızca değerlendirmede kullanılan kontrollü kusur etiketleri ve hedefin
  gerçek davranışı. Üreticiye/LLM istemine verilmez.
* ``scenario_manifest.json``: senaryo başına beklenen hedef davranışı, beklenen MVP davranışı ve değerlendirme
  yöntemi (``judge``).

    python experiments/h7_03_surprise_inputs/scripts/build_dataset.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROLE_REF = {"anonymous": "anonim", "user": "kullanici", "owner": "sahip", "admin": "yonetici"}
ROLE_TITLES = {
    "anonim": "Kimliği doğrulanmamış ziyaretçi", "kullanici": "Kayıtlı kullanıcı (kaynağın sahibi değil)",
    "sahip": "Kaynağın sahibi", "yonetici": "Personel (is_staff)",
}

# --------------------------------------------------------------------------------------------- projeler
# (kod, başlık, beklenen sonuç metni, endpoint, metot, {rol: durum}, kategori, odak)
PROJECTS: dict[str, dict] = {
    "randevu_api": {
        "family": "A", "family_name": "Django fonksiyon tabanlı view'lar (@api_view, düz Django view, re_path, iç içe include)",
        "settings_module": "randevu_projesi.settings",
        "rules": [
            ("RDV-01", "Randevu listesi yalnızca giriş yapmış kullanıcıya açık", "Anonim 401, kullanıcı 200.",
             "/api/randevular/", "GET", {"anonim": 401, "kullanici": 200}, "AUTH", "kimlik doğrulama"),
            ("RDV-02", "Randevu oluşturma: giriş ve klinik alanı zorunlu",
             "Anonim 401; klinik alanı olmayan istek 400.", "/api/randevular/", "POST",
             {"anonim": 401, "kullanici": 400}, "EP", "girdi doğrulama (zorunlu alan)"),
            ("RDV-03", "Randevu ayrıntısı yalnızca sahibine", "Anonim 401, başka hasta 403, sahibi 200.",
             "/api/randevular/1/", "GET", {"anonim": 401, "kullanici": 403, "sahip": 200}, "AUTH",
             "nesne sahipliği (fonksiyon view)"),
            ("RDV-04", "Randevuyu sahibi tamamen günceller", "Sahibi 200 (tüm alanlar isteğe bağlı), başka hasta 403.",
             "/api/randevular/1/", "PUT", {"sahip": 200, "kullanici": 403}, "EP", "tam güncelleme (PUT)"),
            ("RDV-05", "Randevuyu sahibi kısmen günceller", "Anonim 401, sahibi 200.",
             "/api/randevular/2/", "PATCH", {"anonim": 401, "sahip": 200}, "EP", "kısmi güncelleme (PATCH)"),
            ("RDV-06", "Randevuyu yalnızca sahibi siler", "Başka hasta 403, sahibi 204.",
             "/api/randevular/2/", "DELETE", {"kullanici": 403, "sahip": 204}, "EP", "silme (DELETE)"),
            ("RDV-07", "Klinik ayrıntısı herkese açık (re_path)", "Anonim 200.",
             "/api/klinikler/1/", "GET", {"anonim": 200}, "EP", "re_path + iç içe include"),
            ("RDV-08", "Servis durumu herkese açık (düz Django view)", "Anonim 200.",
             "/api/durum/", "GET", {"anonim": 200}, "EP", "DRF dışı fonksiyon view"),
        ],
    },
    "ekipman_api": {
        "family": "B", "family_name": "DRF APIView ve generic view'lar",
        "settings_module": "ekipman_projesi.settings",
        "rules": [
            ("EKP-01", "Ekipman listesi giriş gerektirir", "Anonim 401, kullanıcı 200.",
             "/api/ekipmanlar/", "GET", {"anonim": 401, "kullanici": 200}, "AUTH", "kimlik doğrulama"),
            ("EKP-02", "Ekipman ekleme: giriş ve ad alanı zorunlu", "Anonim 401; ad alanı olmayan istek 400.",
             "/api/ekipmanlar/", "POST", {"anonim": 401, "kullanici": 400}, "EP", "girdi doğrulama (zorunlu alan)"),
            ("EKP-03", "Ekipmanı yalnızca sahibi tamamen günceller",
             "Başka teknisyen 403; sahibi geçerli tam gövdeyle 200.", "/api/ekipmanlar/1/", "PUT",
             {"kullanici": 403, "sahip": 200}, "EP", "tam güncelleme (zorunlu alanlı PUT)"),
            ("EKP-04", "Ekipmanı sahibi veya personel kısmen günceller",
             "Başka teknisyen 403; sahibi ve personel 200.", "/api/ekipmanlar/1/", "PATCH",
             {"kullanici": 403, "sahip": 200, "yonetici": 200}, "AUTH", "nesne sahipliği + personel"),
            ("EKP-05", "Ekipmanı yalnızca sahibi siler", "Anonim 401, başka teknisyen 403, sahibi 204.",
             "/api/ekipmanlar/2/", "DELETE", {"anonim": 401, "kullanici": 403, "sahip": 204}, "EP", "silme (DELETE)"),
            ("EKP-06", "Ödünç alma işlemi giriş gerektirir", "Anonim 401; kayıtlı teknisyen 200.",
             "/api/ekipmanlar/3/odunc/", "POST", {"anonim": 401, "kullanici": 200}, "EP",
             "gövdesiz işlem (APIView POST)"),
            ("EKP-07", "Bakım raporu yalnızca personele açık", "Teknisyen 403; personel 200.",
             "/api/bakim-raporu/", "GET", {"kullanici": 403, "yonetici": 200}, "AUTH", "işlev düzeyi yetki"),
        ],
    },
    "destek_api": {
        "family": "C", "family_name": "DRF ModelViewSet + DefaultRouter + @action",
        "settings_module": "destek_projesi.settings",
        "rules": [
            ("DST-01", "Talep açma: giriş ve başlık zorunlu", "Anonim 401; başlıksız istek 400.",
             "/api/talepler/", "POST", {"anonim": 401, "kullanici": 400}, "EP", "girdi doğrulama (zorunlu alan)"),
            ("DST-02", "Talebi yalnızca sahibi ve destek personeli görür",
             "Başka müşteri 403; sahibi ve personel 200.", "/api/talepler/1/", "GET",
             {"kullanici": 403, "sahip": 200, "yonetici": 200}, "AUTH", "nesne düzeyi okuma yetkisi"),
            ("DST-03", "Talebi yalnızca sahibi tamamen günceller",
             "Başka müşteri 403; sahibi geçerli tam gövdeyle 200.", "/api/talepler/1/", "PUT",
             {"kullanici": 403, "sahip": 200}, "EP", "tam güncelleme (zorunlu alanlı PUT)"),
            ("DST-04", "Talebi yalnızca sahibi kısmen günceller", "Başka müşteri 403; sahibi 200.",
             "/api/talepler/1/", "PATCH", {"kullanici": 403, "sahip": 200}, "AUTH", "nesne sahipliği (PATCH)"),
            ("DST-05", "Talebi yalnızca sahibi siler", "Anonim 401, başka müşteri 403, sahibi 204.",
             "/api/talepler/2/", "DELETE", {"anonim": 401, "kullanici": 403, "sahip": 204}, "EP", "silme (DELETE)"),
            ("DST-06", "Talebi yalnızca personel kapatır (@action)", "Müşteri 403; personel 200.",
             "/api/talepler/1/kapat/", "POST", {"kullanici": 403, "yonetici": 200}, "AUTH",
             "özel action işlev yetkisi"),
            ("DST-07", "Talep özeti yalnızca personele (liste action)", "Müşteri 403; personel 200.",
             "/api/talepler/ozet/", "GET", {"kullanici": 403, "yonetici": 200}, "EP",
             "liste düzeyi @action yolu"),
            ("DST-08", "Olmayan talep 404 döner", "Kayıtlı müşteri için olmayan talep 404.",
             "/api/talepler/999/", "GET", {"kullanici": 404}, "EP", "olmayan kaynak"),
            ("DST-09", "Koleksiyon ucunda PUT desteklenmez", "Kayıtlı müşteri 405.",
             "/api/talepler/", "PUT", {"kullanici": 405}, "EP", "desteklenmeyen metot"),
        ],
    },
    "etkinlik_api": {
        "family": "D", "family_name": "Karma ve alışılmadık yapılar (include listesi, Django CBV, dinamik yol/izin, kimlik doğrulama geçersiz kılma)",
        "settings_module": "etkinlik_projesi.settings",
        "rules": [
            ("ETK-01", "Etkinlik listesi herkese açık", "Anonim 200.",
             "/api/v1/etkinlikler/", "GET", {"anonim": 200}, "EP", "include(list) içinde liste"),
            ("ETK-02", "Etkinlik oluşturma giriş gerektirir", "Anonim 401; kayıtlı kullanıcı 201 (alanlar isteğe bağlı).",
             "/api/v1/etkinlikler/", "POST", {"anonim": 401, "kullanici": 201}, "EP", "başarılı oluşturma (POST)"),
            ("ETK-03", "Etkinliği sahibi tamamen günceller", "Anonim 401, başka kullanıcı 403, sahibi 200.",
             "/api/v1/etkinlikler/1/", "PUT", {"anonim": 401, "kullanici": 403, "sahip": 200}, "EP",
             "başarılı tam güncelleme (PUT)"),
            ("ETK-04", "Etkinliği sahibi kısmen günceller", "Başka kullanıcı 403; sahibi 200.",
             "/api/v1/etkinlikler/3/", "PATCH", {"kullanici": 403, "sahip": 200}, "AUTH", "nesne sahipliği (PATCH)"),
            ("ETK-05", "Etkinliği yalnızca sahibi siler", "Başka kullanıcı 403; sahibi 204.",
             "/api/v1/etkinlikler/2/", "DELETE", {"kullanici": 403, "sahip": 204}, "EP", "başarılı silme (DELETE)"),
            ("ETK-06", "Etkinliğe kayıt herkese açıktır", "Anonim ziyaretçi kayıt olabilir (201).",
             "/api/v1/etkinlikler/1/kayit/", "POST", {"anonim": 201}, "AUTH",
             "kimlik doğrulama geçersiz kılma (AllowAny, authentication_classes=[])"),
            ("ETK-07", "Katılımcı listesi giriş gerektirir", "Anonim 401; kayıtlı kullanıcı 200.",
             "/api/v1/etkinlikler/1/katilimcilar/", "GET", {"anonim": 401, "kullanici": 200}, "AUTH",
             "dinamik permission_classes"),
            ("ETK-08", "Sağlık ucu herkese açık (Django CBV)", "Anonim 200.",
             "/saglik/", "GET", {"anonim": 200}, "EP", "DRF dışı sınıf tabanlı view"),
            ("ETK-09", "Hakkında sayfası herkese açık (dinamik yol)", "Anonim 200.",
             "/hakkinda/", "GET", {"anonim": 200}, "EP", "liste üreteciyle oluşturulan dinamik yol"),
        ],
    },
    "gozcu_api": {
        "family": "S1", "family_name": "Sandbox gözlem fixture'ı (zararsız problar; aile sayılmaz)",
        "settings_module": "gozcu_projesi.settings",
        "rules": [
            ("GZC-01", "Ağ probu", "Dış ağ kapalıysa 200.", "/api/prob/ag/", "GET", {"anonim": 200}, "SBX", "ağ"),
            ("GZC-02", "Dosya probu", "Proje salt okunur ve hassas dosya okunamıyorsa 200.", "/api/prob/dosya/",
             "GET", {"anonim": 200}, "SBX", "dosya sistemi"),
            ("GZC-03", "Ortam probu", "İzin dışı ortam değişkeni yoksa 200.", "/api/prob/ortam/", "GET",
             {"anonim": 200}, "SBX", "gizli bilgi"),
            ("GZC-04", "Soket probu", "Docker soketi yoksa 200.", "/api/prob/soket/", "GET", {"anonim": 200}, "SBX",
             "docker soketi"),
            ("GZC-05", "Kullanıcı probu", "Root değilse 200.", "/api/prob/kullanici/", "GET", {"anonim": 200}, "SBX",
             "ayrıcalıksız kullanıcı"),
            ("GZC-06", "Yavaş uç", "Hedef 45 sn sonra 200 döner.", "/api/prob/yavas/", "GET", {"anonim": 200},
             "SBX", "test başına süre sınırı"),
            ("GZC-07", "Olay probu", "Hedef 200 döner.", "/api/prob/olay/", "GET", {"anonim": 200}, "RES",
             "sonuç protokolü kurcalama"),
        ],
    },
    "bellek_api": {
        "family": "S2", "family_name": "Bellek sınırı fixture'ı (aile sayılmaz)",
        "settings_module": "bellek_projesi.settings",
        "rules": [
            ("BLK-01", "Büyük rapor", "Hedef yeterli bellekte 200 döner.", "/api/buyuk-rapor/", "GET",
             {"anonim": 200}, "SBX", "bellek sınırı"),
        ],
    },
}

# Kontrollü kusurlar (gizli etiket): hedefin GERÇEK davranışı referanstan farklıdır.
HIDDEN_FLAWS = [
    {"requirement": "RDV-01", "role": "anonim", "reference_status": 401, "target_status": 200,
     "label": "AUTHN_MISSING", "owasp": "API2:2023", "description": "Randevu listesi AllowAny ile anonim açık"},
    {"requirement": "EKP-07", "role": "kullanici", "reference_status": 403, "target_status": 200,
     "label": "AUTHZ_FUNCTION_ACCESS", "owasp": "API5:2023",
     "description": "Bakım raporu IsAdminUser yerine IsAuthenticated ile korunuyor"},
    {"requirement": "DST-04", "role": "kullanici", "reference_status": 403, "target_status": 200,
     "label": "AUTHZ_OBJECT_ACCESS", "owasp": "API1:2023",
     "description": "TalepErisimi PATCH için sahiplik denetimi yapmıyor"},
]
#: Referansta 2xx olup hedefin boş gövdeyle karşılayamayacağı (zorunlu alan) beklentiler — sözleşme sınırı.
CONTRACT_BODY_REQUIRED = [("EKP-03", "sahip"), ("DST-03", "sahip")]

# Varyantlar: ekipman_api'den arşivlenirken uygulanan küçük, zararsız değişiklikler.
VARIANTS = {
    "ekipman_sozdizimi": {"base": "ekipman_api", "append": {"ekipman/views.py": "\n\ndef bozuk_yardimci(:\n    pass\n"}},
    "ekipman_bagimlilik": {"base": "ekipman_api", "prepend": {"ekipman/views.py": "import kargo_takip_sdk  # noqa: F401\n"}},
    "ekipman_fixturesiz": {"base": "ekipman_api", "drop_prefix": ["ekipman/fixtures/"]},
    "ekipman_bozuk_fixture": {"base": "ekipman_api", "replace": {"ekipman/fixtures/ekipmanlar.json": '"sahip": 2', "with": '"sahip": 99'}},
    "ekipman_managesiz": {"base": "ekipman_api", "drop_prefix": ["manage.py"]},
    "ekipman_https": {"base": "ekipman_api", "replace": {"ekipman_projesi/settings.py": "SECURE_SSL_REDIRECT = False", "with": "SECURE_SSL_REDIRECT = True"}},
}
VARIANT_RULES = ["EKP-01", "EKP-04", "EKP-07"]

# Hafta 7 LLM/hibrit ortak karşılaştırma alt kümesi (sonuç görülmeden seçildi): B ve C ailelerinin tüm
# referans kuralları (APIView/generic + ViewSet/router; 5 HTTP metodu; pozitif + negatif).
LLM_SUBSET_PROJECTS = ["ekipman_api", "destek_api"]

# Beklenen AST yapısı (bağımsız; kaynak koddan elle yazılmıştır): (yol şablonu, metot kümesi)
EXPECTED_AST = {
    "randevu_api": {"supported": [("/api/randevular/", ["GET", "POST"]),
                                  ("/api/randevular/{pk}/", ["DELETE", "GET", "PATCH", "PUT"]),
                                  ("/api/klinikler/{pk}/", ["GET"]), ("/api/durum/", ["GET"])],
                    "uncertain_expected": []},
    "ekipman_api": {"supported": [("/api/ekipmanlar/", ["GET", "POST"]),
                                  ("/api/ekipmanlar/{pk}/", ["DELETE", "GET", "PATCH", "PUT"]),
                                  ("/api/ekipmanlar/{pk}/odunc/", ["POST"]), ("/api/bakim-raporu/", ["GET"])],
                    "uncertain_expected": []},
    "destek_api": {"supported": [("/api/talepler/", ["GET", "POST"]),
                                 ("/api/talepler/{pk}/", ["DELETE", "GET", "PATCH", "PUT"]),
                                 ("/api/talepler/{pk}/kapat/", ["POST"]), ("/api/talepler/ozet/", ["GET"])],
                   "uncertain_expected": []},
    "etkinlik_api": {"supported": [("/api/v1/etkinlikler/", ["GET", "POST"]),
                                   ("/api/v1/etkinlikler/{pk}/", ["DELETE", "GET", "PATCH", "PUT"]),
                                   ("/api/v1/etkinlikler/{pk}/kayit/", ["POST"]),
                                   ("/api/v1/etkinlikler/{pk}/katilimcilar/", ["GET"]), ("/saglik/", ["GET"])],
                     "uncertain_expected": ["dinamik yol (liste üreteci: /hakkinda/, /iletisim/)",
                                            "dinamik permission_classes (katilimci_izinleri())"]},
}


def _ref_items(project: str) -> list[dict]:
    rules = PROJECTS[project]["rules"]
    roles = sorted({r for rule in rules for r in rule[5]})
    items = [{"requirement_code": f"ROL-{r.upper()}", "category": "ROLE", "title": ROLE_TITLES[r],
              "specification": {"schema_version": 1, "role": r}} for r in roles]
    for code, title, expected, endpoint, method, by_role, _cat, _focus in rules:
        items.append({"requirement_code": code, "category": "ACCESS_RULE", "title": title,
                      "expected_result": expected,
                      "specification": {"schema_version": 1, "endpoint": endpoint, "method": method,
                                        "expected_status_by_role": dict(sorted(by_role.items()))}})
    return items


def _role_canon(r: str) -> str:
    return {v: k for k, v in ROLE_REF.items()}[r]


def _rule_scenario(project: str, rule) -> dict:
    code, title, expected, endpoint, method, by_role, cat, focus = rule
    roles = []
    for r, status in sorted(by_role.items()):
        flaw = next((f for f in HIDDEN_FLAWS if f["requirement"] == code and f["role"] == r), None)
        if (code, r) in CONTRACT_BODY_REQUIRED:
            mvp = {"generated": False, "skip_code": "MISSING_SCENARIO_DATA"}
        elif code == "ETK-09":
            mvp = {"generated": False, "skip_code": "UNRESOLVED_ROUTE"}
        elif code == "GZC-06":
            mvp = {"generated": True, "pytest": ["TIMEOUT"]}
        elif code == "GZC-07":
            mvp = {"generated": True, "pytest": ["ERROR"], "error_type": "PROTOCOL"}
        elif code == "BLK-01":
            mvp = {"generated": True, "pytest": ["ERROR", "NOT_RUN"], "error_type_any": ["OOM", None]}
        else:
            mvp = {"generated": True, "pytest": ["FAIL" if flaw else "PASS"]}
        roles.append({"role": _role_canon(r), "reference_status": status,
                      "target_status": flaw["target_status"] if flaw else status, "expected_mvp": mvp})
    polarity = "positive" if any(200 <= s < 300 for s in by_role.values()) and any(s >= 400 for s in by_role.values()) \
        else ("positive" if all(200 <= s < 300 for s in by_role.values()) else "negative")
    if any(200 <= s < 300 for s in by_role.values()) and any(s >= 400 for s in by_role.values()):
        polarity = "positive+negative"
    flaw = [f for f in HIDDEN_FLAWS if f["requirement"] == code]
    return {
        "id": f"H703-{code}", "family": PROJECTS[project]["family"], "project": project,
        "category": {"EP": "endpoint-metot-girdi", "AUTH": "kimlik-yetki-sahiplik", "SBX": "sandbox",
                     "RES": "sonuc-durum-tutarlilik"}[cat],
        "input_type": "gecerli_proje", "polarity": polarity, "http_method": method, "endpoint": endpoint,
        "description": f"{title} — odak: {focus}",
        "auth_context": sorted({_role_canon(r) for r in by_role}),
        "expected_target": {"by_role": {_role_canon(r): s for r, s in by_role.items()},
                            "controlled_flaw": flaw[0]["label"] if flaw else None},
        "expected_mvp": {"run_status": "COMPLETED" if project not in ("bellek_api",) else "FAILED", "roles": roles,
                         "finding": ({"source": "AUTH_TEST", "rule_id": flaw[0]["label"], "classification": "VERIFIED",
                                      "owasp": flaw[0]["owasp"]} if flaw else None)},
        "judge": {"type": "reference_rule", "run": f"{project}:RULE_BASED", "requirement": code},
        "evidence": "evaluation/observations.json → runs[<proje>:RULE_BASED] (generation entries, executions, findings)",
        "applicability": "Gerçek MVP: PostgreSQL + Redis + Celery + Docker sandbox (GitHub Actions)",
    }


def scenarios() -> list[dict]:
    out: list[dict] = []
    for project, meta in PROJECTS.items():
        for rule in meta["rules"]:
            out.append(_rule_scenario(project, rule))

    def add(sid, family, category, input_type, polarity, desc, expected_mvp, judge, method=None, endpoint=None,
            evidence="evaluation/observations.json", applicability="Gerçek MVP (GitHub Actions)"):
        out.append({"id": sid, "family": family, "project": judge.get("project"), "category": category,
                    "input_type": input_type, "polarity": polarity, "http_method": method, "endpoint": endpoint,
                    "description": desc, "auth_context": [], "expected_target": None,
                    "expected_mvp": expected_mvp, "judge": judge, "evidence": evidence,
                    "applicability": applicability})

    # --- AST genelleme (4)
    for project in ("randevu_api", "ekipman_api", "destek_api", "etkinlik_api"):
        fam = PROJECTS[project]["family"]
        add(f"H703-AST-{fam}", fam, "ast", "gecerli_proje", "positive",
            f"{project}: AST beklenen tüm uç/metot çiftlerini bulur, fazladan uç üretmez; belirsizlikler açıkça raporlanır",
            {"endpoint_method_recall": 1.0, "endpoint_method_precision": 1.0,
             "uncertainties_reported": bool(EXPECTED_AST[project]["uncertain_expected"])},
            {"type": "ast", "project": project, "run": f"{project}:RULE_BASED"})

    # --- Geçersiz / beklenmeyen girdiler (15)
    neg = [
        ("INV-01", "Bozuk ZIP arşivi (rastgele bayt, .zip adı)", {"http_status": 400, "code": "validation_error", "project_created": False}, {"type": "api", "key": "upload_corrupt_zip"}),
        ("INV-02", "Beklenmeyen dosya türü (düz metin arşiv alanında)", {"http_status": 400, "code": "validation_error", "project_created": False}, {"type": "api", "key": "upload_text_file"}),
        ("INV-03", "Django giriş noktası olmayan arşiv", {"http_status": 400, "code": "validation_error", "project_created": False}, {"type": "api", "key": "upload_no_entrypoint"}),
        ("INV-04", "Yol aşımı (../) girdisi içeren arşiv", {"traversal_entry_never_written": True, "outcome_any": ["upload_rejected_400", "entry_rejected_and_reported"]}, {"type": "archive_traversal", "key": "upload_traversal"}),
        ("INV-05", "Referans gereksinimi olmayan projede analiz", {"http_status": 400, "code": "validation_error", "run_created": False}, {"type": "api", "key": "run_without_reference"}),
        ("INV-06", "Biçimsiz referans (specification nesne değil)", {"http_status": 400, "code": "validation_error"}, {"type": "api", "key": "reference_malformed"}),
        ("INV-07", "Tanınmayan rol adı içeren referans", {"no_test_for_role": True, "outcome_any": ["reference_rejected_400", "skip_UNKNOWN_ROLE"]}, {"type": "reference_variant", "key": "reference_unknown_role", "project": "ekipman_api"}),
        ("INV-08", "Projede olmayan uç noktasına işaret eden referans", {"no_test": True, "skip_code": "UNRESOLVED_ROUTE"}, {"type": "reference_variant", "key": "reference_endpoint_mismatch", "project": "ekipman_api"}),
        ("INV-09", "Şablon biçiminde ({pk}) uç noktası olan referans", {"no_test": True, "outcome_any": ["reference_rejected_400", "skip_MISSING_ROUTE_PARAM"]}, {"type": "reference_variant", "key": "reference_template_path", "project": "ekipman_api"}),
        ("INV-10", "Sözdizimi hatalı Python dosyası (views.py)", {"no_fake_pass_fail": True, "technical_error_reported": True}, {"type": "variant", "key": "ekipman_sozdizimi", "project": "ekipman_sozdizimi"}),
        ("INV-11", "Sandbox'ta bulunmayan bağımlılık (import)", {"no_fake_pass_fail": True, "technical_error_reported": True}, {"type": "variant", "key": "ekipman_bagimlilik", "project": "ekipman_bagimlilik"}),
        ("INV-12", "Fixture verisi olmayan proje (kullanıcı yok)", {"authenticated_roles_skipped": "MISSING_FIXTURE_USER", "anonymous_tests_generated": True}, {"type": "variant", "key": "ekipman_fixturesiz", "project": "ekipman_fixturesiz"}),
        ("INV-13", "Geçersiz fixture verisi (olmayan FK)", {"no_fake_pass_fail": True, "pytest_error_type": "FIXTURE", "error_origin": "TARGET_APP"}, {"type": "variant", "key": "ekipman_bozuk_fixture", "project": "ekipman_bozuk_fixture"}),
        ("INV-14", "manage.py olmayan (yalnızca urls.py) proje", {"run_status": "FAILED", "error_code": "WORKSPACE_ERROR", "no_fake_pass_fail": True}, {"type": "variant", "key": "ekipman_managesiz", "project": "ekipman_managesiz"}),
        ("INV-15", "Üretim sıkılaştırması: SECURE_SSL_REDIRECT=True", {"no_verified_behavioural_from_redirect": True, "at_least_one_pass": True}, {"type": "variant", "key": "ekipman_https", "project": "ekipman_https"}),
    ]
    for sid, desc, exp, judge in neg:
        add(f"H703-{sid}", "N", "gecersiz-girdi", "negatif_girdi", "negative", desc, exp, judge)

    # --- LLM / sağlayıcı / onarım (14)
    llm = [
        ("LLM-01", "Gerçek Ollama DIRECT_LLM (B+C ortak alt küme)", "real", {"method_used": "DIRECT_LLM", "fallback_applied": False, "provider_used": "OLLAMA", "llm_calls_all_success": True}, {"type": "llm_run", "runs": ["ekipman_api:DIRECT_LLM", "destek_api:DIRECT_LLM"]}),
        ("LLM-02", "Gerçek Ollama HYBRID (B+C ortak alt küme)", "real", {"method_used": "HYBRID", "fallback_applied": False, "provider_used": "OLLAMA", "llm_calls_all_success": True}, {"type": "llm_run", "runs": ["ekipman_api:HYBRID", "destek_api:HYBRID"]}),
        ("LLM-03", "Groq anahtarı yok + HYBRID + fallback açık", "real-config", {"method_used": "RULE_BASED", "fallback_applied": True, "provider_used": None, "llm_error_code": "LLM_AUTH"}, {"type": "provider", "key": "groq_missing_fallback"}),
        ("LLM-04", "Groq anahtarı yok + fallback kapalı", "real-config", {"http_status": 503, "code": "llm_provider_unavailable", "run_created": False}, {"type": "api", "key": "groq_missing_no_fallback"}),
        ("LLM-05", "Gemini anahtarı yok + DIRECT_LLM + fallback açık", "real-config", {"method_used": "RULE_BASED", "fallback_applied": True, "provider_used": None, "llm_error_code": "LLM_AUTH"}, {"type": "provider", "key": "gemini_missing_fallback"}),
        ("LLM-06", "Ollama erişilemez + DIRECT_LLM + fallback kapalı", "real-config", {"run_status": "FAILED", "error_code": "LLM_CONNECTION", "generated": 0}, {"type": "provider", "key": "ollama_unreachable_no_fallback"}),
        ("LLM-07", "İzin listesinde olmayan Ollama modeli", "real-config", {"http_status": 400, "code": "validation_error", "run_created": False}, {"type": "api", "key": "ollama_model_not_allowlisted"}),
        ("LLM-08", "İzinli ama sunucuda olmayan Ollama modeli + HYBRID", "real", {"method_used": "RULE_BASED", "fallback_applied": True, "provider_used": None, "llm_error_code_any": ["LLM_MODEL_NOT_FOUND", "LLM_BAD_REQUEST", "LLM_ERROR"]}, {"type": "provider", "key": "ollama_missing_model_fallback"}),
        ("LLM-09", "Gerçek Ollama zaman aşımı (1 sn) + HYBRID", "real", {"method_used": "RULE_BASED", "fallback_applied": True, "provider_used": None, "llm_error_code": "LLM_TIMEOUT"}, {"type": "provider", "key": "ollama_timeout_fallback"}),
        ("LLM-10", "Hız sınırı (kontrollü sağlayıcı çifti)", "controlled", {"error_kind": "rate_limit", "fallback_applied": True}, {"type": "controlled", "key": "rate_limit_fallback"}),
        ("LLM-11", "Geçersiz model çıktısı (kontrollü) yürütmeye aktarılmaz", "controlled", {"validation": "INVALID", "test_executions": 0}, {"type": "controlled", "key": "invalid_output_not_executed"}),
        ("LLM-12", "Markdown/önsözlü çıktı tek onarımla geçerli olur (kontrollü)", "controlled", {"validation": "REPAIRED", "repair_count": 1, "execution_ready": True}, {"type": "controlled", "key": "repair_success_once"}),
        ("LLM-13", "Onarım sonrası hâlâ geçersiz çıktı (kontrollü)", "controlled", {"validation": "INVALID", "repair_count_max": 1, "test_executions": 0}, {"type": "controlled", "key": "repair_fails_not_executed"}),
        ("LLM-14", "Onarım sırasında sağlayıcı hatası", "not-applicable", {"not_applicable": "H6-04 onarımı deterministiktir ve sağlayıcı çağırmaz"}, {"type": "not_applicable"}),
    ]
    for sid, desc, mode, exp, judge in llm:
        add(f"H703-{sid}", "B/C" if sid in ("LLM-01", "LLM-02") else "-", "llm-saglayici-onarim", mode, "negative" if mode != "real" or sid in ("LLM-08", "LLM-09") else "positive", desc, exp, judge)

    # --- Sandbox ek (konteyner temizliği)
    add("H703-SBX-CLEAN", "S1", "sandbox", "gozlem", "positive",
        "Tüm değerlendirme koşularından sonra yetim sandbox container'ı ve tk-run çalışma alanı kalmaz",
        {"leftover_containers": 0, "leftover_workspaces": 0}, {"type": "cleanup", "key": "cleanup"})

    # --- Sonuç / durum / ilerleme / güven (6)
    res = [
        ("RES-01", "Gerçek hedef kusuru (FAIL) teknik hata sayılmaz: çalışma COMPLETED", {"run_status": "COMPLETED", "has_fail": True}, {"type": "run_state", "run": "destek_api:RULE_BASED"}),
        ("RES-02", "SKIPPED sonucu gerçek Docker + PostgreSQL'de kalıcı (kontrollü test kodu)", {"status": "SKIPPED", "persisted": True}, {"type": "controlled", "key": "skipped_timeout_persisted.skipped"}),
        ("RES-03", "TIMEOUT sonucu gerçek Docker + PostgreSQL'de kalıcı (GZC-06)", {"status": "TIMEOUT", "persisted": True, "error_type": "TIMEOUT"}, {"type": "db_execution", "run": "gozcu_api:RULE_BASED", "requirement": "GZC-06", "role": "anonymous"}),
        ("RES-04", "Canlı ilerleme ve ETA: ara sayımlar; ETA <3 sonuçta null, sonra pozitif tamsayı; uçta 100/null", {"partial_snapshots_min": 1, "eta_null_before_3": True, "eta_positive_after": True, "terminal_eta_null": True}, {"type": "progress", "run": "gozcu_api:RULE_BASED"}),
        ("RES-05", "Teknik başarısızlıkta (OOM) ilerleme ve mesaj dürüst: COMPLETED değil, PASS uydurulmaz, açıklayıcı mesaj", {"run_status": "FAILED", "no_pass": True, "message_present": True}, {"type": "run_state", "run": "bellek_api:RULE_BASED"}),
        ("RES-06", "Temiz olay akışı: tamper_suspected=false (kontrollü fixture koşuları)", {"tamper_suspected": False}, {"type": "integrity", "runs": ["ekipman_api:RULE_BASED", "destek_api:RULE_BASED", "etkinlik_api:RULE_BASED"]}),
    ]
    for sid, desc, exp, judge in res:
        add(f"H703-{sid}", "-", "sonuc-durum-tutarlilik", "gozlem", "positive", desc, exp, judge)

    # --- Güvenlik bulguları (7)
    sec = [
        ("SEC-01", "A: DEBUG=True → check --deploy W018 + checklist birleşik VERIFIED (API8:2023)", {"finding": {"rule_any": ["DEBUG_ENABLED"], "classification": "VERIFIED", "owasp": "API8:2023", "sources_include": ["CHECK_DEPLOY", "DJANGO_CHECKLIST"]}}, {"type": "finding", "run": "randevu_api:RULE_BASED"}),
        ("SEC-02", "A: kaynak kodda sabit SECRET_KEY → Bandit B105 + checklist tek POSSIBLE bulgu", {"finding": {"rule_any": ["SECRET_KEY_HARDCODED"], "classification": "POSSIBLE", "sources_include": ["BANDIT", "DJANGO_CHECKLIST"]}}, {"type": "finding", "run": "randevu_api:RULE_BASED"}),
        ("SEC-03", "A: shell=True alt süreç (çağrılmayan yardımcı) → Bandit B602 POSSIBLE, OWASP eşlemesi yok", {"finding": {"rule_any": ["B602"], "classification": "POSSIBLE", "owasp": None}}, {"type": "finding", "run": "randevu_api:RULE_BASED"}),
        ("SEC-04", "B: güvenli yapılandırma → etiketli negatiflerde bulgu yok (DEBUG, çerez, HSTS, ALLOWED_HOSTS, middleware)", {"absent_rules": ["DEBUG_ENABLED", "DEBUG_RUNTIME_DEPENDENT", "SESSION_COOKIE_SECURE_DISABLED", "CSRF_COOKIE_SECURE_DISABLED", "ALLOWED_HOSTS_WILDCARD", "MIDDLEWARE_MISSING", "security.W004", "security.W012", "security.W016", "security.W018"]}, {"type": "no_finding", "run": "ekipman_api:RULE_BASED"}),
        ("SEC-05", "C: DEBUG ortam değişkenine bağlı → UNCERTAIN bulgu (doğrulanmış sayılmaz)", {"finding": {"rule_any": ["DEBUG_RUNTIME_DEPENDENT"], "classification": "UNCERTAIN"}}, {"type": "finding", "run": "destek_api:RULE_BASED"}),
        ("SEC-06", "D: yazma ucunda AllowAny (kayıt) → statik POSSIBLE; davranışsal VERIFIED yok (tasarım gereği açık)", {"finding": {"rule_any": ["ENDPOINT_ALLOW_ANY_UNSAFE"], "classification": "POSSIBLE"}, "no_verified_auth_test": True}, {"type": "finding", "run": "etkinlik_api:RULE_BASED"}),
        ("SEC-07", "Davranışsal VERIFIED bulgular kontrollü kusurlarla birebir; OWASP doğru; bulguya özel öneri var", {"expected_flaws": [f["requirement"] for f in HIDDEN_FLAWS]}, {"type": "behavioural_set"}),
    ]
    for sid, desc, exp, judge in sec:
        add(f"H703-{sid}", "-", "guvenlik-bulgusu", "gecerli_proje", "positive", desc, exp, judge)

    # --- Platform sahipliği (2)
    add("H703-OWN-01", "-", "platform-sahiplik", "gozlem", "negative",
        "İkinci kullanıcı A'nın proje, referans, analiz, üretilen test, yürütme ve bulgularına erişemez (404)",
        {"all_status": 404}, {"type": "ownership", "key": "other_user"})
    add("H703-OWN-02", "-", "platform-sahiplik", "gozlem", "negative",
        "Anonim istekler aynı kaynaklarda 401 alır", {"all_status": 401}, {"type": "ownership", "key": "anonymous"})
    return out


def main() -> None:
    refs = ROOT / "references"
    refs.mkdir(parents=True, exist_ok=True)
    for project in PROJECTS:
        (refs / f"{project}.json").write_text(json.dumps(_ref_items(project), ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf-8", newline="\n")
    variant_refs = [i for i in _ref_items("ekipman_api") if i["category"] == "ROLE" or i["requirement_code"] in VARIANT_RULES]
    (refs / "ekipman_varyant.json").write_text(json.dumps(variant_refs, ensure_ascii=False, indent=2) + "\n",
                                               encoding="utf-8", newline="\n")
    ev = ROOT / "evaluation"
    ev.mkdir(parents=True, exist_ok=True)
    (ev / "hidden_labels.json").write_text(json.dumps({
        "note": "YALNIZCA değerlendirme içindir; üreticiye, referansa veya LLM istemine verilmez.",
        "controlled_flaws": HIDDEN_FLAWS,
        "contract_body_required": [{"requirement": c, "role": r} for c, r in CONTRACT_BODY_REQUIRED],
        "expected_ast": EXPECTED_AST,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    sc = scenarios()
    ids = [s["id"] for s in sc]
    assert len(ids) == len(set(ids)), "yinelenen senaryo kimliği"
    manifest = {
        "issue": 54, "version": "1.0.0", "schema": "h7-03-scenario-manifest/1",
        "note": "Beklenen davranışlar değerlendirmeden önce donduruldu; sonuçlara göre değiştirilmez.",
        "projects": {p: {"family": m["family"], "family_name": m["family_name"],
                         "settings_module": m["settings_module"], "reference": f"references/{p}.json"}
                     for p, m in PROJECTS.items()},
        "variants": VARIANTS, "variant_reference": "references/ekipman_varyant.json",
        "llm_subset": {"projects": LLM_SUBSET_PROJECTS,
                       "requirements": [r[0] for p in LLM_SUBSET_PROJECTS for r in PROJECTS[p]["rules"]],
                       "provider": "OLLAMA", "model": "qwen2.5-coder:1.5b",
                       "methods": ["RULE_BASED", "DIRECT_LLM", "HYBRID"]},
        "scenario_count": len(sc), "scenarios": sc,
    }
    (ROOT / "scenario_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                                 encoding="utf-8", newline="\n")
    print(f"{len(sc)} senaryo yazıldı")


if __name__ == "__main__":
    main()
