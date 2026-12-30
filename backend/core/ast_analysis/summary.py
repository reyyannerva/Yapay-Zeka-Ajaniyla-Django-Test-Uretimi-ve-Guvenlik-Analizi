"""AST raporu → H3-04/H6-01 endpoint özeti uyarlayıcısı — H6-07 / Issue #76.

Ortak rapordaki zengin bilgi, H6-01 üretim servisinin kullandığı H3-04 ``endpoint_summary.schema.json``
sözleşmesine indirgenir (``source.kind = "ast_analysis"``, ``ast_integration = true``). İlkeler:

* Belirsiz bilgi kesin gibi yazılmaz: kimlik zorunluluğu çözülemediyse ``authentication_required = null``,
  nesne düzeyi izin doğrulanamadıysa ``object_permission = "unknown"``.
* Metodu belirlenemeyen uç nokta özete **varsayılan GET ile eklenmez**; raporda kalır, özetten dışlanır.
* ``intentionally_insecure`` daima ``false``: bilinen açık etiketleri AST'den türetilmez/sızdırılmaz.
* Ground truth ve senaryolar bu modülde okunmaz/üretilmez.
"""
from __future__ import annotations

import json
import re

from .engine import _DRF_DEFAULT_AUTH

_DRF_TYPES = {"ViewSet", "APIView", "GenericAPIView"}
_PARAM_NAME = re.compile(r"^[a-z_][a-z0-9_]*$")
_MODEL_LABEL = re.compile(r"^[a-z_][a-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*$")


class SummaryError(Exception):
    def __init__(self, code: str, reason: str, message: str):
        super().__init__(message)
        self.code, self.reason, self.message = code, reason, message


def _fixture_records(source_fixtures: dict[str, bytes], path: str) -> list | None:
    try:
        data = json.loads(source_fixtures[path].decode("utf-8"))
    except (KeyError, UnicodeDecodeError, ValueError):
        return None
    return data if isinstance(data, list) else None


def select_fixtures(report: dict, fixtures: dict[str, bytes]) -> dict:
    """Kullanıcı ve kaynak fixture dosyalarını kayıtlardaki ``model`` alanına göre seçer (dosya adına göre değil)."""
    models = {(e.get("resource") or {}).get("model") for e in report["endpoints"]} - {None}
    # H10-07 / B2: iç içe rotada üst kaynak kayıtları da kaynak fixture'ında aranır.
    models |= {((e.get("resource") or {}).get("parent") or {}).get("model") for e in report["endpoints"]} - {None}
    users, resources = [], []
    for path in sorted(fixtures):
        recs = _fixture_records(fixtures, path)
        if not recs:
            continue
        labels = {str(r.get("model", "")).lower() for r in recs if isinstance(r, dict)}
        if "auth.user" in labels or any(lbl.endswith(".user") for lbl in labels):
            users.append(path)
        if labels & {m.lower() for m in models}:
            resources.append(path)
    return {"users": users[0] if users else None, "resources": resources[0] if resources else None,
            "all": [p for p in sorted(fixtures) if _fixture_records(fixtures, p)]}


#: Tek nesne üzerinde çalışan işlemler (rota parametresi nesnenin kendisini adresler).
_DETAIL_ACTIONS = frozenset({"retrieve", "update", "partial_update", "destroy", "custom_action"})


def _auth_required(op: dict, method: str):
    auth = op["authentication"]
    return auth["required_safe"] if method == "GET" else auth["required_unsafe"]


def _object_permission(op: dict) -> str:
    level = op["authorization"]["object_level"]
    return "none" if level == "none" else "unknown"


def _permission_names(ep: dict) -> list[str]:
    out: list[str] = []
    for op in ep["operations"].values():
        for name in op["authorization"].get("permission_classes") or []:
            short = name.rsplit(".", 1)[-1].lstrip("?")
            if short and short not in out:
                out.append(short)
    return out


def _unsupported_reason(ep: dict) -> str | None:
    """Ucun test üretimince desteklenip desteklenmediği.

    H7-05 (H703-D04): Modeli çözümlenemeyen uç ve DRF dışı Django view'ı artık kendiliğinden "desteklenmeyen"
    değildir. Model ve fixture gereksinimi vaka düzeyinde değerlendirilir: kaynak gerektiren beklenti, fixture
    kaydı yoksa ``MISSING_SCENARIO_DATA`` ile gerekçeli atlanır; kaynak gerektirmeyen beklentiler (anonim/rol
    erişimi, sağlık ucu, istatistik) üretilir. Yalnızca çerçevenin ürettiği API kökü kapsam dışı kalır."""
    if "FRAMEWORK_GENERATED_ROOT" in ep["uncertainties"]:
        return "Çerçevenin ürettiği API kök görünümü (DefaultRouter); kaynak modeli yok."
    return None


def to_endpoint_summary(report: dict, fixtures: dict[str, bytes], target_path: str) -> tuple[dict, list[dict]]:
    """Rapordan H3-04 özeti üretir. Dönüş: (özet, özetten dışlanan uç noktalar ve nedenleri)."""
    if report["status"] == "failed":
        raise SummaryError("AST_INVALID" if report.get("root_urlconf_source") == "unparseable"
                           else "AST_NOT_AVAILABLE", "ANALYSIS_FAILED", "AST analizi tamamlanamadı.")
    excluded: list[dict] = []
    endpoints = []
    for ep in report["endpoints"]:
        if not ep["operations"]:
            excluded.append({"endpoint_id": ep["endpoint_id"], "path": ep["path"],
                             "reason": "HTTP_METHODS_UNRESOLVED"})
            continue
        if any(not _PARAM_NAME.match(p["name"]) for p in ep["route_params"]):
            excluded.append({"endpoint_id": ep["endpoint_id"], "path": ep["path"], "reason": "ROUTE_PARAM_NAME"})
            continue
        res = ep.get("resource") or {}
        model = res.get("model") if res.get("model") and _MODEL_LABEL.match(res["model"]) else None
        lookup = res.get("lookup_field") or "pk"
        parent = res.get("parent") if model else None
        if parent and not (_MODEL_LABEL.match(parent.get("model") or "")):
            parent = None
        # H10-07 / B2: nesnenin kendisini adresleyen parametre ``lookup_url_kwarg``'dır (DRF varsayılanı
        # lookup_field). Koleksiyon ucunda (list/create) rota parametreleri nesneyi değil üst kaynağı adresler.
        detail = any(op.get("action") in _DETAIL_ACTIONS for op in ep["operations"].values())
        own_kwarg = res.get("lookup_url_kwarg")
        params = []
        for p in ep["route_params"]:
            if parent and p["name"] == parent["url_kwarg"]:
                source = f"parent_ref.{parent['model'].split('.')[-1].lower()}"
            elif model and detail and (p["name"] == own_kwarg if own_kwarg else p["name"] in (lookup, "pk")):
                source = f"fixture_ref.{model.split('.')[-1].lower()}"
            else:
                source = "unknown"
            params.append({"name": p["name"], "type": p["type"], "source": source})
        reason = _unsupported_reason(ep)
        entry = {
            "endpoint_id": ep["endpoint_id"], "path": ep["path"],
            "url_name": ep["url_name"] or ep["endpoint_id"].lower(),
            "route_params": params,
            "view": {"name": ep["view"]["name"], "module": ep["view"]["module"], "type": ep["view"]["type"]},
            "operations": {m: {"action": op["action"], "authentication_required": _auth_required(op, m),
                               "object_permission": _object_permission(op)}
                           for m, op in ep["operations"].items()},
            "permissions": _permission_names(ep),
            "resource": {"model": model, "lookup_field": lookup, "owner_field": res.get("owner_field"),
                         **({"parent": {k: parent.get(k) for k in ("model", "lookup_field", "url_kwarg",
                                                                    "owner_field", "link_field")}}
                            if parent else {})},
            "request": {"content_type": "application/json", "writable_fields": res.get("writable_fields") or {}},
            "supported": reason is None,
            "intentionally_insecure": False,
        }
        if reason:
            entry["unsupported_reason"] = reason
        notes = [f"AST belirsizlikleri: {', '.join(ep['uncertainties'])}"] if ep["uncertainties"] else []
        if not ep["url_name"]:
            notes.append("URL adı tanımlı değil; endpoint_id'den türetildi.")
        if notes:
            entry["notes"] = " ".join(notes)
        endpoints.append(entry)
    if not endpoints:
        raise SummaryError("AST_NO_ENDPOINTS", "NO_ENDPOINTS", "Kaynak kodda test üretilebilir endpoint bulunamadı.")
    # H7-05 (H703-D01): fixture yokluğu özeti düşürmez. Kullanıcı/kaynak dosyası yoksa ``None`` kalır; fixture
    # gerektiren vakalar üretim aşamasında gerekçeli atlanır (MISSING_FIXTURE_USER / MISSING_SCENARIO_DATA) ve
    # hiç vaka kalmazsa gerçek neden raporlanır. Kayıt uydurulmaz.
    chosen = select_fixtures(report, fixtures)
    rf = report["settings"]["rest_framework"]
    # Uç nokta düzeyiyle (routes.py) aynı kural: açık sınıflar → onlar; statik çözülemeyen ayar → bilinmiyor;
    # aksi hâlde (REST_FRAMEWORK yok ya da DEFAULT_AUTHENTICATION_CLASSES anahtarı yok) DRF varsayılanı.
    # H10-03: anahtar eksikken ``unknown`` yazılıyordu ve kural tabanlı planlayıcı kimliği doğrulanmış
    # vakaları reddediyordu.
    if rf["default_authentication_classes"] is not None:
        mechanisms = sorted(rf["default_authentication_classes"])
    elif rf["source"] == "dynamic":
        mechanisms = ["unknown"]
    else:
        mechanisms = sorted(_DRF_DEFAULT_AUTH)
    derived = sorted({ep["view"]["file"] for ep in report["endpoints"] if ep["view"].get("file")}
                     | {ep["route_source"]["file"] for ep in report["endpoints"] if ep["route_source"].get("file")})
    summary = {
        "schema_version": "1.0.0",
        "source": {"kind": "ast_analysis", "ast_integration": True, "derived_from": derived or ["<boş>"],
                   "note": f"Statik AST analizi (import/çalıştırma yok); rapor durumu: {report['status']}."},
        "target_app": {"path": target_path, "settings_module": report["settings_module"] or "unknown",
                       "fixtures": [p.rsplit("/", 1)[-1][:-5] for p in chosen["all"]] or ["unknown"],
                       "fixture_files": {"users": chosen["users"], "resources": chosen["resources"]}},
        "authentication": {"mechanisms": mechanisms or ["none"], "test_strategy": "force_authenticate"},
        "endpoints": sorted(endpoints, key=lambda e: e["path"]),
    }
    return summary, excluded
