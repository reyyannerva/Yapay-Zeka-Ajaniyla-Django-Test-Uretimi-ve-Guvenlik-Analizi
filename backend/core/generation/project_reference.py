"""Projenin bağımsız referans gereksinimlerinden üretim vakaları — H6-06 / Issue #50.

H6-07'ye kadar gerçek AST yolu da beklenen sonuçları yalnızca H3-03 ``ground_truth.json``'dan (sample_app'e
özgü kontrollü küme) alıyordu; başka bir projede referans eşleşmediği için üretim boş kalıyordu. Bu modül,
analiz çalıştırmasının oluşturulduğu anda dondurulan **proje referans gereksinimlerini**
(``AnalysisRun.requirements_snapshot`` içindeki etkin ``ACCESS_RULE`` kayıtları) gerçek AST özetiyle ve projenin
kendi fixture verisiyle birleştirir.

Kurallar:

* Beklenen HTTP durum kodu **yalnızca** referanstaki ``expected_status_by_role``'dan gelir; AST'den, uygulama
  kodundan veya varsayımdan türetilmez.
* Endpoint, referanstaki somut yolun AST özetindeki yol şablonlarıyla eşlenmesiyle bulunur. Eşleşmeyen, birden
  çok şablona uyan veya şablon biçiminde (``{pk}``) verilen yol için test üretilmez; tanı kaydı oluşturulur.
* Rol adı kanonik role (anonymous/user/owner/admin) eşlenir; bilinmeyen rol için test üretilmez. Kullanıcı,
  projenin fixture verisinden ``is_staff`` ve kaynağın sahip alanına bakılarak deterministik seçilir (pk sırası).
* İstek gövdesi referans sözleşmesinde yoktur; uydurulmaz (gövde gerektiren başarılı yazma testleri bu nedenle
  boş gövdeyle üretilir ve tanıda belirtilir).
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from . import _agentpath  # noqa: F401

ROLE_ALIASES = {
    "anonymous": "anonymous", "anonim": "anonymous", "anon": "anonymous", "misafir": "anonymous",
    "guest": "anonymous", "ziyaretci": "anonymous",
    "user": "user", "kullanici": "user", "authenticated": "user", "uye": "user", "okur": "user",
    "owner": "owner", "sahip": "owner", "kaynak_sahibi": "owner",
    "admin": "admin", "yonetici": "admin", "staff": "admin", "personel": "admin",
}
CATEGORY = "ACCESS_CONTROL"
REFERENCE_SOURCE = "PROJECT_REFERENCE"


def canonical_role(name: str) -> str | None:
    return ROLE_ALIASES.get(str(name).strip().lower())


def access_rules(snapshot: list[dict] | None) -> list[dict]:
    """Anlık görüntüdeki etkin ACCESS_RULE kayıtları (kod sırasıyla)."""
    rows = [r for r in (snapshot or []) if r.get("category") == "ACCESS_RULE" and r.get("is_active", True)]
    return sorted(rows, key=lambda r: str(r.get("requirement_code", "")))


def snapshot_digest(rules: list[dict]) -> str:
    keep = [{k: r.get(k) for k in ("requirement_code", "specification", "expected_result", "revision")} for r in rules]
    return hashlib.sha256(json.dumps(keep, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _scenario_id(code: str, role: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", f"{code}-{role}").strip("-").upper()


def resource_key(record: dict, lookup_field: str | None):
    """Fixture kaydının rota arama değeri: ``pk``/``id`` için birincil anahtar, aksi hâlde ilgili alan (slug vb.)."""
    if not lookup_field or lookup_field in ("pk", "id"):
        return record.get("pk")
    return (record.get("fields") or {}).get(lookup_field, record.get("pk"))


def _pick_user(role: str, users: list[dict], resource: dict | None, owner_field: str | None) -> str | None:
    """Rol için fixture kullanıcısı. Bulunamazsa ``None`` (çağıran tanı üretir)."""
    ordered = sorted(users, key=lambda u: (str(type(u.get("pk"))), u.get("pk")))
    staff = [u for u in ordered if u.get("fields", {}).get("is_staff")]
    plain = [u for u in ordered if not u.get("fields", {}).get("is_staff")]
    owner_pk = (resource or {}).get("fields", {}).get(owner_field) if owner_field else None
    if role == "admin":
        pick = staff[:1]
    elif role == "owner":
        pick = [u for u in plain if owner_pk is not None and u.get("pk") == owner_pk] if resource else plain[:1]
    else:  # user: kaynağın sahibi olmayan, yönetici olmayan kullanıcı
        pick = [u for u in plain if owner_pk is None or u.get("pk") != owner_pk][:1]
    return pick[0]["fields"]["username"] if pick else None


#: Ön koşul gerektirmeyen beklenen durumlar: kimlik doğrulama/yöntem reddi kaynağa veya gövdeye bakmadan oluşur.
_PRECONDITION_FREE = {401, 405}


def _unsatisfiable_precondition(method, status, ep, raw: dict, lookup, resource, role,
                                body: dict | None = None, target=None) -> tuple[str, str] | None:
    """Referans sözleşmesinin karşılayamadığı ön koşulu döndürür (yoksa ``None``). Hafta 6 nihai denetimi, §11–12.

    Referans kaydı istek gövdesi taşımaz ve gövde/kaynak **uydurulmaz**. Bu nedenle:

    * Zorunlu yazılabilir alanı olan uçta başarılı (2xx) POST/PUT beklentisi boş gövdeyle karşılanamaz (DRF 400
      döner); test üretilmez, gerekçe raporlanır.
    * Somut yoldaki kaynak fixture'da yoksa yalnızca 404/401/405 beklentisi doğrulanabilir; 2xx/403 için önce
      kaynağın fixture'da bulunması gerekir.
    Ön koşul gerektirmeyen (ör. anonim 401, 405) beklentiler engellenmez."""
    if not isinstance(status, int) or status in _PRECONDITION_FREE or (role == "anonymous" and status >= 400):
        return None
    # H10-07 / B2: iç içe koleksiyon ucunda (ör. /etkinlikler/{slug}/katilimlar/) hedef üst kaynaktır. Sahibi
    # statik olarak bilinmiyorsa "sahip"/"sahip olmayan kullanıcı" seçimi tahmin olur; üst kaynak fixture'da yoksa
    # yalnızca 404 beklentisi doğrulanabilir.
    if target is not None and target.nested_collection:
        if role in ("user", "owner") and target.owner_field is None:
            return ("Üst kaynağın sahibi statik olarak belirlenemedi; sahip olan/olmayan kullanıcı tahmin edilmez",
                    f"ust_kaynak={target.parent_key!r}; rol={role}; beklenen={status}; "
                    "gerekli=sahiplik bilgisi (tahmin edilmedi)")
        if target.parent is None and status != 404:
            return ("Yoldaki üst kaynak fixture verisinde yok; beklenen sonuç bu ön koşul olmadan doğrulanamaz",
                    f"ust_kaynak={target.parent_key!r}; beklenen={status}; gerekli=fixture kaydı (uydurulmadı)")
    # H7-05: modeli çözümlenemeyen nesne ucunda sahiplik fixture'dan belirlenemez. "Sahip" ve "sahip olmayan
    # kullanıcı" vakaları için seçilecek kullanıcı tahmin olur; yanlış aktör sahte FAIL ve sahte VERIFIED güvenlik
    # bulgusu üretir (H7-05 yeniden ölçümünde RDV-03/04-USER). Bu vakalar gerekçeli atlanır; anonim/yönetici kalır.
    if lookup is not None and not ep.model and role in ("user", "owner"):
        return ("Uç noktanın modeli statik olarak çözümlenemedi; kaynağın sahibi fixture verisinden belirlenemez",
                f"kaynak={lookup!r}; rol={role}; beklenen={status}; gerekli=sahiplik bilgisi (tahmin edilmedi)")
    # H7-05 (H703-D01/D04): modeli çözümlenemeyen uçta kaynağın varlığı "yok" değil "doğrulanamaz"dır; fixture
    # eşlemesi yapılamaz. Beklenen sonuç referanstan alınır, veri uydurulmaz (yalnızca istek gönderilir).
    if lookup is not None and resource is None and status != 404 and ep.model:
        return ("Somut yoldaki kaynak fixture verisinde yok; beklenen sonuç bu ön koşul olmadan doğrulanamaz",
                f"kaynak={lookup!r}; beklenen={status}; gerekli=fixture kaydı (uydurulmadı)")
    if body is not None:
        return None  # Faz C: referans istek gövdesini veriyor (uydurulmuyor); verilen gövde kullanılır
    op = ep.operations.get(method)
    fields = (raw.get("request") or {}).get("writable_fields") or {}
    required = sorted(k for k, v in fields.items() if isinstance(v, dict) and v.get("required"))
    if method in ("POST", "PUT") and 200 <= status < 300 and op is not None \
            and op.action in ("create", "update") and required:
        return ("Başarılı POST/PUT beklentisi istek gövdesi gerektirir; referans sözleşmesinde gövde yok ve "
                "uydurulmadı (boş gövde DRF'de 400 üretir)", f"zorunlu alanlar={required}; beklenen={status}")
    return None


def reference_coverage(rules: list[dict], endpoints) -> dict[str, Any]:
    """H10-07: AST'nin bulduğu işlemlerden (uç nokta × HTTP metodu) hangilerinin referansta kuralı olmadığını raporlar.

    Yalnızca raporlama yapar: kuralı olmayan işlem için referans veya beklenen davranış ÜRETİLMEZ. Bir işlem, somut
    yolu tek bir AST şablonuna eşlenen ve aynı metodu taşıyan bir referans kuralı varsa "kapsanmış" sayılır (kuralın
    vakaları sonradan atlanmış olsa da). Eşlenemeyen kurallar ayrıca sayılır (``unmatched_rules``)."""
    from agent.test_generation.rule_based.planner import resolve_endpoint
    covered: set[tuple[str, str]] = set()
    unmatched = 0
    for rule in rules:
        spec = rule.get("specification") or {}
        path, method = spec.get("endpoint"), str(spec.get("method") or "").upper()
        matches = resolve_endpoint(path, endpoints) if isinstance(path, str) and "{" not in path else []
        if len(matches) == 1:
            covered.add((matches[0][0].endpoint_id, method))
        else:
            unmatched += 1
    operations, uncovered = 0, []
    for ep in endpoints:
        for method, op in sorted(ep.operations.items()):
            operations += 1
            if (ep.endpoint_id, method.upper()) not in covered:
                uncovered.append({"endpoint_id": ep.endpoint_id, "path": ep.path, "method": method.upper(),
                                  "action": op.action})
    return {"operations": operations, "covered": operations - len(uncovered), "uncovered": uncovered,
            "unmatched_rules": unmatched}


def build_cases(rules: list[dict], summary_data: dict, parsed, users: list[dict], resources: list[dict]):
    """Referans kurallarını rule_based ``ReferenceCase`` + llm ``Case`` listelerine dönüştürür.

    Dönüş: (rb_cases, llm_cases, rb_diagnostics, rapor). Rapor, her referans girdisinin akıbetini taşır."""
    from agent.test_generation.llm.contracts import Case
    from agent.test_generation.rule_based.planner import actor_relation as _planner_relation
    from agent.test_generation.rule_based.contracts import DJANGO_VIEW_TYPES
    from agent.test_generation.rule_based.contracts import Code, Diagnostic, ReferenceCase, Severity
    from agent.test_generation.rule_based.planner import resolve_endpoint, resolve_target

    raw_by_path = {e["path"]: e for e in summary_data.get("endpoints", [])}
    rb_cases: list = []
    llm_cases: list = []
    diags: list = []
    entries: list[dict] = []

    def skip(sid, code, message, detail, endpoint_id=None):
        diags.append(Diagnostic(code, Severity.ERROR, message, scenario_id=sid, endpoint_id=endpoint_id,
                                detail=detail))
        entries.append({"scenario_id": sid, "status": "SKIPPED", "code": code.value, "detail": detail})

    for rule in rules:
        spec = rule.get("specification") or {}
        code = str(rule.get("requirement_code", ""))
        path, method = spec.get("endpoint"), spec.get("method")
        roles = spec.get("expected_status_by_role") or {}
        matches = resolve_endpoint(path, parsed.endpoints) if isinstance(path, str) and "{" not in path else []
        for role_label, status in sorted(roles.items()):
            role = canonical_role(role_label)
            sid = _scenario_id(code, role or role_label)
            if role is None:
                skip(sid, Code.UNKNOWN_ROLE, "Referans rolü tanınan bir role eşlenemedi; test üretilmedi",
                     f"rol={role_label!r}; tanınanlar={sorted(set(ROLE_ALIASES))}")
                continue
            if not isinstance(path, str) or "{" in path:
                skip(sid, Code.MISSING_ROUTE_PARAM, "Referans uç noktası somut bir yol olmalı (ör. /api/x/1/)",
                     f"endpoint={path!r}")
                continue
            if not matches:
                skip(sid, Code.UNRESOLVED_ROUTE, "Referans uç noktası AST analizinde bulunamadı; test üretilmedi",
                     f"endpoint={path}; analiz={[e.path for e in parsed.endpoints]}")
                continue
            if len(matches) > 1:
                skip(sid, Code.AMBIGUOUS_ENDPOINT, "Referans uç noktası birden fazla şablona uyuyor",
                     ", ".join(m[0].endpoint_id for m in matches))
                continue
            ep, kwargs = matches[0]
            if not ep.supported:
                skip(sid, Code.UNSUPPORTED_ENDPOINT, "Uç nokta AST analizinde desteklenmiyor; test üretilmedi",
                     ep.unsupported_reason or "", ep.endpoint_id)
                continue
            # F-009 / H10-07 (B2): hedef, nesneyi adresleyen rota parametresiyle ve arama alanıyla (pk, slug…)
            # eşlenir; iç içe rotada çocuk kaydın yoldaki üst kaynağa aitliği de denetlenir (planlayıcıyla ortak).
            target = resolve_target(ep, kwargs, resources)
            lookup, resource = target.lookup, target.resource
            if role != "anonymous" and not users:
                # H7-05 (H703-INV-12): projede kullanıcı fixture'ı hiç yoksa kimlikli vakaların temel eksiği budur;
                # kaynak/gövde ön koşullarından önce raporlanır.
                skip(sid, Code.MISSING_FIXTURE_USER, "Projede kullanıcı fixture verisi yok; kimlikli vaka üretilmedi",
                     f"rol={role}; kullanıcı fixture'ı=yok", ep.endpoint_id)
                continue
            body = spec.get("request_body")
            needs_data = _unsatisfiable_precondition(method, status, ep, raw_by_path.get(ep.path, {}),
                                                     lookup, resource, role, body, target)
            if needs_data:
                skip(sid, Code.MISSING_SCENARIO_DATA, needs_data[0], needs_data[1], ep.endpoint_id)
                continue
            username = None
            if role != "anonymous":
                username = _pick_user(role, users, target.owner_record, target.owner_field)
                if username is None:
                    skip(sid, Code.MISSING_FIXTURE_USER, "Rol için uygun fixture kullanıcısı bulunamadı",
                         f"rol={role}; kaynak={lookup!r}", ep.endpoint_id)
                    continue
            behavior = str(rule.get("expected_result") or rule.get("title") or "")
            # F-033: aktör–kaynak ilişkisi kural tabanlı planlayıcıyla aynı tanımdan hesaplanır ve iki motor için
            # de kaydedilir (bulgu türü BOLA/BFLA testi hangi motorun yazdığına bağlı olmamalı).
            key = target.ownership_key
            relation = _planner_relation(
                username, key,
                {u["fields"]["username"]: u for u in users if "username" in (u.get("fields") or {})},
                {key: target.owner_record} if target.owner_record is not None else {}, target.owner_field)
            rb_cases.append(ReferenceCase(
                scenario_id=sid, http_method=method, user_role=role, expected_status=status,
                expected_behavior=behavior, label="positive" if isinstance(status, int) and status < 300
                else "negative", reference_source=REFERENCE_SOURCE, validation_status="project_reference",
                is_known_flaw=False, security_finding=None, endpoint=path, request_input=body,
                fixture_user=username, fixture_resource=lookup, category=CATEGORY))
            raw = raw_by_path.get(ep.path, {})
            llm_cases.append(Case(
                scenario_id=sid, http_method=method, endpoint_path=path, url_name=ep.url_name,
                pk=lookup if isinstance(lookup, int) else None, user_username=username, user_role=role,
                request_input=body, writable_fields=raw.get("request", {}).get("writable_fields", {}),
                category=CATEGORY, expected_secure_status=status, expected_behavior=behavior,
                url_kwargs=dict(kwargs), session_login=ep.view_type in DJANGO_VIEW_TYPES,
                resource_exists=target.exists))
            entries.append({"scenario_id": sid, "status": "PLANNED", "requirement_code": code,
                            "endpoint_id": ep.endpoint_id, "role": role, "user": username,
                            "expected_status": status, "actor_relation": relation})
    report: dict[str, Any] = {
        "source": "project_reference", "access_rules": len(rules), "cases": len(rb_cases),
        "skipped": sum(1 for e in entries if e["status"] == "SKIPPED"), "entries": entries,
        "sha256": snapshot_digest(rules),
        "coverage": reference_coverage(rules, parsed.endpoints),
    }
    return rb_cases, llm_cases, diags, report
