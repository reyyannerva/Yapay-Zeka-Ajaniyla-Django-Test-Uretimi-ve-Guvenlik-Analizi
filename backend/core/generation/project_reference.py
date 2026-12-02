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


def build_cases(rules: list[dict], summary_data: dict, parsed, users: list[dict], resources: list[dict]):
    """Referans kurallarını rule_based ``ReferenceCase`` + llm ``Case`` listelerine dönüştürür.

    Dönüş: (rb_cases, llm_cases, rb_diagnostics, rapor). Rapor, her referans girdisinin akıbetini taşır."""
    from agent.test_generation.llm.contracts import Case
    from agent.test_generation.rule_based.contracts import Code, Diagnostic, ReferenceCase, Severity
    from agent.test_generation.rule_based.planner import resolve_endpoint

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
            lookup = kwargs.get(ep.route_params[0].name) if ep.route_params else None
            model = (ep.model or "").lower()
            resource = next((r for r in resources if str(r.get("model", "")).lower() == model
                             and r.get("pk") == lookup), None) if lookup is not None else None
            username = None
            if role != "anonymous":
                username = _pick_user(role, users, resource, ep.owner_field)
                if username is None:
                    skip(sid, Code.MISSING_FIXTURE_USER, "Rol için uygun fixture kullanıcısı bulunamadı",
                         f"rol={role}; kaynak={lookup!r}", ep.endpoint_id)
                    continue
            behavior = str(rule.get("expected_result") or rule.get("title") or "")
            rb_cases.append(ReferenceCase(
                scenario_id=sid, http_method=method, user_role=role, expected_status=status,
                expected_behavior=behavior, label="positive" if isinstance(status, int) and status < 300
                else "negative", reference_source=REFERENCE_SOURCE, validation_status="project_reference",
                is_known_flaw=False, security_finding=None, endpoint=path, request_input=None,
                fixture_user=username, fixture_resource=lookup, category=CATEGORY))
            raw = raw_by_path.get(ep.path, {})
            llm_cases.append(Case(
                scenario_id=sid, http_method=method, endpoint_path=path, url_name=ep.url_name,
                pk=lookup if isinstance(lookup, int) else None, user_username=username, user_role=role,
                request_input=None, writable_fields=raw.get("request", {}).get("writable_fields", {}),
                category=CATEGORY, expected_secure_status=status, expected_behavior=behavior))
            entries.append({"scenario_id": sid, "status": "PLANNED", "requirement_code": code,
                            "endpoint_id": ep.endpoint_id, "role": role, "user": username,
                            "expected_status": status})
    report: dict[str, Any] = {
        "source": "project_reference", "access_rules": len(rules), "cases": len(rb_cases),
        "skipped": sum(1 for e in entries if e["status"] == "SKIPPED"), "entries": entries,
        "sha256": snapshot_digest(rules),
    }
    return rb_cases, llm_cases, diags, report
