"""Üretim girdisi doğrulaması: AST/endpoint özeti ve bağımsız referans gereksinimleri — H6-02 / Issue #46.

**AST/endpoint özeti.** Veri sözleşmesi H3-04'ün ``endpoint_summary.schema.json`` şemasıdır (AST analizi
#76 tamamlandığında bu biçimi üretecektir). Şema ve yapısal kontroller H3-04 yükleyicisiyle
(``parse_endpoint_summary``) **yeniden kullanılarak** yapılır; bu modül sonucu sınıflandırır:

* ``AST_NOT_AVAILABLE`` — analiz çıktısı yok (henüz üretilmemiş).
* ``AST_NO_ENDPOINTS`` — analiz var ama GET/POST/PUT/PATCH/DELETE işlemi olan endpoint yok.
* ``AST_INVALID`` — şema ihlali, yinelenen endpoint/işlem, yol parametresi uyuşmazlığı vb.
* ``AST_PROJECT_MISMATCH`` — analiz başka bir projeye ait.

Kimlik doğrulama/izin bilgisi eksikse varsayılan değer **atanmaz** (güvenli ya da güvensiz sayılmaz);
şema ihlali olarak reddedilir. Özetin kaynağı (``manual_fixture_metadata`` / ``ast_analysis``) sonuçta
taşınır; elle hazırlanmış özet gerçek AST çıktısı gibi raporlanmaz.

**Referans gereksinimleri.** ACCESS_RULE kayıtları için aynı uç nokta + HTTP metodu + istek gövdesi + rol üzerinde
çelişkili beklenen durum kodları ve birebir tekrarlanan kurallar tespit edilir. İstek gövdesi (``request_body``)
farklı olan kurallar ayrı senaryodur (ör. geçerli gövde → 201, eksik zorunlu alan → 400); gövdesiz kural ile boş
gövdeli (``{}``) kural da ayrıdır (deploy öncesi kalite çalışması, PDQ-AI).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from . import _agentpath  # noqa: F401  (depo kökünü sys.path'e ekler)

SUPPORTED_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")


class GenerationInputError(Exception):
    """Üretim girdisi kullanılamaz (görev FAILED + ``code`` ile sonlanır)."""

    def __init__(self, code: str, message: str, issues: list[str] | None = None):
        super().__init__(f"[{code}] {message}")
        self.code = code
        self.message = message
        self.issues = list(issues or [])


@dataclass
class SummaryReport:
    status: str                                   # OK | AST_NOT_AVAILABLE | AST_NO_ENDPOINTS | AST_INVALID | AST_PROJECT_MISMATCH
    issues: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    source_kind: str | None = None                # manual_fixture_metadata | ast_analysis
    operations: dict[str, int] = field(default_factory=dict)   # metot → işlem sayısı (yalnızca 5 metot)
    endpoint_count: int = 0

    @property
    def ok(self) -> bool:
        return self.status == "OK"

    def as_metadata(self) -> dict:
        return {"status": self.status, "source_kind": self.source_kind, "endpoint_count": self.endpoint_count,
                "operations": dict(self.operations), "warnings": list(self.warnings), "issues": list(self.issues)}


def validate_endpoint_summary(data: Any, *, expected_project_id: int | None = None,
                              summary_project_id: int | None = None) -> SummaryReport:
    """Endpoint özetini doğrular ve sınıflandırır. ``summary_project_id`` (AST adaptörünün verdiği proje
    kimliği) ile ``expected_project_id`` farklıysa ``AST_PROJECT_MISMATCH`` döner."""
    if data is None or data == {}:
        return SummaryReport("AST_NOT_AVAILABLE", ["Endpoint/AST özeti henüz üretilmemiş."])
    if not isinstance(data, dict):
        return SummaryReport("AST_INVALID", ["Endpoint özeti bir JSON nesnesi olmalıdır."])
    if expected_project_id is not None and summary_project_id is not None and expected_project_id != summary_project_id:
        return SummaryReport("AST_PROJECT_MISMATCH", ["Analiz çıktısı bu projeye ait değil."])
    if isinstance(data.get("endpoints"), list) and not data["endpoints"]:
        return SummaryReport("AST_NO_ENDPOINTS", ["Analizde hiç endpoint bulunamadı."],
                             source_kind=_source_kind(data))

    from agent.test_generation.rule_based.loaders import InputError, parse_endpoint_summary
    try:
        summary = parse_endpoint_summary(data)
    except InputError as exc:
        return SummaryReport("AST_INVALID", [_diag_text(d) for d in exc.diagnostics][:20],
                             source_kind=_source_kind(data))

    report = SummaryReport("OK", source_kind=summary.source_kind, endpoint_count=len(summary.endpoints))
    seen: dict[tuple[str, str], str] = {}
    for ep in summary.endpoints:
        for method in ep.operations:
            if method not in SUPPORTED_METHODS:
                report.warnings.append(f"{ep.endpoint_id}: {method} desteklenmiyor; üretime alınmaz.")
                continue
            key = (ep.path, method)
            if key in seen and seen[key] != ep.endpoint_id:
                report.issues.append(f"Aynı yol ve metot iki endpoint'te tanımlı: {method} {ep.path} "
                                     f"({seen[key]}, {ep.endpoint_id}).")
            seen[key] = ep.endpoint_id
            report.operations[method] = report.operations.get(method, 0) + 1
    if report.issues:
        report.status = "AST_INVALID"
    elif not report.operations:
        report.status = "AST_NO_ENDPOINTS"
        report.issues.append("GET/POST/PUT/PATCH/DELETE işlemi olan endpoint yok.")
    return report


def _source_kind(data: dict) -> str | None:
    src = data.get("source")
    return src.get("kind") if isinstance(src, dict) else None


def _diag_text(d) -> str:
    """H3-04 tanısını sunucu yolu içermeyen kısa metne çevirir."""
    code = getattr(getattr(d, "code", None), "value", None) or str(getattr(d, "code", ""))
    parts = [p for p in (code, getattr(d, "message", ""), getattr(d, "endpoint_id", None),
                         getattr(d, "detail", "")) if p]
    return " | ".join(str(p) for p in parts)[:300]


# ---------------------------------------------------------------------------- referans gereksinimleri

def _norm_endpoint(path: str) -> str:
    path = (path or "").strip()
    return path if path.endswith("/") else path + "/"


def access_rule_key(spec: dict) -> tuple[str, str] | None:
    if not isinstance(spec, dict):
        return None
    endpoint, method = spec.get("endpoint"), spec.get("method")
    if not isinstance(endpoint, str) or not isinstance(method, str):
        return None
    return _norm_endpoint(endpoint), method.upper()


def _body_key(spec: dict) -> str | None:
    """Gövdenin anahtar sırasından bağımsız kanonik biçimi; gövde yoksa ``None`` (boş ``{}`` ondan farklıdır)."""
    import json
    if "request_body" not in spec:
        return None
    return json.dumps(spec["request_body"], sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def find_reference_conflict_details(rules: list[dict]) -> list[dict]:
    """ACCESS_RULE kuralları arasında çelişki/tekrar bulur: ``[{"message", "codes"}]``.

    ``rules``: ``{"requirement_code", "category", "specification", "is_active"}`` sözlükleri. Yalnızca
    aktif ACCESS_RULE kayıtları karşılaştırılır. ``codes`` çelişkiye karışan kayıt kodlarının kümesidir
    (alt dize eşleşmesi yapılmaz)."""
    by_key: dict[tuple[str, str, str], list[dict]] = {}
    for r in rules:
        if r.get("category") != "ACCESS_RULE" or not r.get("is_active", True):
            continue
        spec = r.get("specification") or {}
        key = access_rule_key(spec)
        if key:
            by_key.setdefault((*key, _body_key(spec) or ""), []).append(r)
    problems: list[dict] = []
    for (endpoint, method, _body), group in sorted(by_key.items()):
        if len(group) < 2:
            continue
        roles: dict[str, tuple[int, str]] = {}
        for r in group:
            for role, status in (r["specification"].get("expected_status_by_role") or {}).items():
                prev = roles.get(role)
                if prev and prev[0] != status:
                    problems.append({
                        "message": f"{method} {endpoint} için '{role}' rolünde çelişkili beklenen durum: "
                                   f"{prev[1]}={prev[0]}, {r.get('requirement_code')}={status}.",
                        "codes": {prev[1], r.get("requirement_code")}})
                roles.setdefault(role, (status, r.get("requirement_code")))
        by_mapping: dict[tuple, list[str]] = {}
        for r in group:
            mapping = tuple(sorted((r["specification"].get("expected_status_by_role") or {}).items()))
            by_mapping.setdefault(mapping, []).append(r.get("requirement_code"))
        for codes in by_mapping.values():
            if len(codes) > 1:
                problems.append({"message": f"{method} {endpoint} için aynı kural birden fazla kez tanımlı "
                                            f"({', '.join(sorted(str(c) for c in codes))}).", "codes": set(codes)})
    return problems


def find_reference_conflicts(rules: list[dict]) -> list[str]:
    """``find_reference_conflict_details`` mesajları (kullanıcıya gösterilebilir)."""
    return [p["message"] for p in find_reference_conflict_details(rules)]
