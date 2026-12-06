"""Rapor belgesinden Türkçe PDF üretimi (reportlab, BSD) — PDQ-REPORT.

* Yazı tipi: depodaki DejaVu Sans / Sans Mono (``fonts/``, lisans ``fonts/LICENSE-DejaVu.txt``); sistem yazı tipine
  veya harici kütüphaneye bağımlı değildir, Türkçe karakterler (ç ğ ı İ ö ş ü) gömülü yazı tipiyle çizilir.
* Yapı: kapak bilgileri, içindekiler (sayfa numaralı), yalnızca seçilen bölümler (kanonik sırayla), her sayfada
  sayfa numarası ve rapor kimliği, sonda kapsam ve sınırlılıklar.
* Uzun içerik: tablo hücreleri sarılır; test kodu PDF'te ``MAX_CODE_LINES`` satırla sınırlanır ve satırlar
  ``MAX_CODE_COLS`` sütunda kırılır (tam kod JSON raporundadır). Kullanıcı verisi XML-kaçışlı yazılır.
"""
from __future__ import annotations

import io
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table,
                                TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

from .sections import SECTION_TITLES

FONT_DIR = Path(__file__).resolve().parent / "fonts"
MAX_CODE_LINES = 60
MAX_CODE_COLS = 95

STATUS_TR = {
    "QUEUED": "Kuyrukta", "ANALYZING": "Analiz ediliyor", "GENERATING": "Test üretiliyor", "GENERATED": "Testler üretildi",
    "EXECUTING": "Yürütülüyor", "COMPLETED": "Tamamlandı", "FAILED": "Başarısız", "CANCELLED": "İptal edildi",
}
METHOD_TR = {"RULE_BASED": "Kural tabanlı", "DIRECT_LLM": "Doğrudan LLM", "HYBRID": "Hibrit", "LLM": "LLM"}
CLASS_TR = {"VERIFIED": "Doğrulanmış", "POSSIBLE": "Olası", "UNCERTAIN": "Belirsiz"}
SEVERITY_TR = {"HIGH": "Yüksek", "MEDIUM": "Orta", "LOW": "Düşük", "UNKNOWN": "Bilinmiyor"}
VALIDATION_TR = {"VALID": "Geçerli", "INVALID": "Geçersiz", "REPAIRED": "Düzeltildi", "UNVERIFIABLE": "Doğrulanamadı",
                 "REJECTED_POLICY": "Politika reddi", "PENDING": "Bekliyor"}
SCOPE_TR = {"FULL": "Tam rapor", "PARTIAL": "Kısmi rapor (analiz tamamlanmadı)"}

_registered = False


def _register_fonts() -> None:
    global _registered
    if _registered:
        return
    pdfmetrics.registerFont(TTFont("TK-Sans", str(FONT_DIR / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont("TK-Sans-Bold", str(FONT_DIR / "DejaVuSans-Bold.ttf")))
    pdfmetrics.registerFont(TTFont("TK-Mono", str(FONT_DIR / "DejaVuSansMono.ttf")))
    pdfmetrics.registerFontFamily("TK-Sans", normal="TK-Sans", bold="TK-Sans-Bold", italic="TK-Sans",
                                  boldItalic="TK-Sans-Bold")
    _registered = True


def _styles() -> dict[str, ParagraphStyle]:
    base = ParagraphStyle("base", fontName="TK-Sans", fontSize=9.5, leading=13, alignment=TA_LEFT)
    return {
        "base": base,
        "small": ParagraphStyle("small", parent=base, fontSize=8, leading=10.5),
        "cell": ParagraphStyle("cell", parent=base, fontSize=8, leading=10),
        "cellb": ParagraphStyle("cellb", parent=base, fontName="TK-Sans-Bold", fontSize=8, leading=10),
        "title": ParagraphStyle("title", parent=base, fontName="TK-Sans-Bold", fontSize=20, leading=26, spaceAfter=6),
        "h1": ParagraphStyle("h1", parent=base, fontName="TK-Sans-Bold", fontSize=14, leading=18, spaceBefore=8,
                             spaceAfter=6, textColor=colors.HexColor("#1f3a5f")),
        "h2": ParagraphStyle("h2", parent=base, fontName="TK-Sans-Bold", fontSize=10.5, leading=14, spaceBefore=6,
                             spaceAfter=3),
        "code": ParagraphStyle("code", fontName="TK-Mono", fontSize=7, leading=8.6),
        "toc1": ParagraphStyle("toc1", parent=base, fontSize=10, leading=15),
    }


def _t(value) -> str:
    """Kullanıcı/kayıt verisini Paragraph için güvenli metne çevirir."""
    if value is None or value == "":
        return "—"
    return escape(str(value))


def format_timestamp(value) -> str:
    """ISO zaman damgasını sunucunun saat dilimine göre "gg.aa.yyyy ss:dd" biçimine çevirir."""
    if not value:
        return "—"
    from datetime import datetime

    from django.utils import timezone
    try:
        moment = datetime.fromisoformat(str(value))
    except ValueError:
        return str(value)
    if timezone.is_aware(moment):
        moment = timezone.localtime(moment)
    return moment.strftime("%d.%m.%Y %H:%M")


def _pct(part: dict | None) -> str:
    if not part or part.get("ratio") is None:
        return "ölçülmedi"
    return f"%{part['ratio'] * 100:.1f} ({part.get('count', part.get('covered'))}/{part['of']})"


class _Doc(SimpleDocTemplate):
    def __init__(self, buf, report_label: str, **kw):
        super().__init__(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=16 * mm,
                         bottomMargin=16 * mm, title="TestKalkan Analiz Raporu", author="TestKalkan", **kw)
        self.report_label = report_label

    def afterFlowable(self, flowable):  # noqa: N802 (reportlab API)
        if isinstance(flowable, Paragraph) and flowable.style.name == "h1":
            self.notify("TOCEntry", (0, flowable.getPlainText(), self.page))


def _footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("TK-Sans", 7.5)
    canvas.setFillColor(colors.grey)
    canvas.drawString(16 * mm, 9 * mm, doc.report_label)
    canvas.drawRightString(A4[0] - 16 * mm, 9 * mm, f"Sayfa {doc.page}")
    canvas.restoreState()


def _table(rows: list[list], widths: list[float], st: dict, header: bool = True) -> Table:
    data = [[Paragraph(_t(c), st["cellb" if header and i == 0 else "cell"]) for c in row]
            for i, row in enumerate(rows)]
    table = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#b8c2cc")),
             ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef5")))
    table.setStyle(TableStyle(style))
    return table


def _kv(pairs: list[tuple[str, object]], st: dict) -> Table:
    return _table([[k, v] for k, v in pairs], [55 * mm, 123 * mm], st, header=False)


def _wrap_code(code: str) -> tuple[str, bool]:
    lines = (code or "").splitlines()
    truncated = len(lines) > MAX_CODE_LINES
    out = []
    for line in lines[:MAX_CODE_LINES]:
        while len(line) > MAX_CODE_COLS:
            out.append(line[:MAX_CODE_COLS])
            line = "  ↪ " + line[MAX_CODE_COLS:]
        out.append(line)
    return "\n".join(out), truncated


def _summary(doc: dict, st: dict) -> list:
    s = doc["summary"]
    a, m = s["analysis"], s["metrics"]
    gen = a.get("generation") or {}
    out = [Paragraph(SECTION_TITLES["ANALYSIS_SUMMARY"], st["h1"])]
    out.append(_kv([
        ("Analiz durumu", STATUS_TR.get(a.get("status"), a.get("status"))),
        ("İstenen yöntem", METHOD_TR.get(gen.get("method_requested") or a.get("method"), a.get("method"))),
        ("Kullanılan yöntem", METHOD_TR.get(gen.get("method_used"), gen.get("method_used"))),
        ("LLM sağlayıcı / model (kullanılan)",
         f"{gen.get('provider_used') or '—'} / {gen.get('model_used') or '—'}" if gen.get("model_used")
         else "LLM kullanılmadı ya da başarılı LLM çağrısı yok"),
        ("Fallback uygulandı", "Evet" if gen.get("fallback_applied") else "Hayır"),
        ("Referans gereksinim sayısı", a.get("reference_requirement_count")),
        ("Oluşturulma / bitiş",
         f"{format_timestamp(a.get('created_at'))} / {format_timestamp(a.get('finished_at'))}"),
        ("Hata kodu", a.get("error_code") or "—"),
    ], st))
    ast = gen.get("ast") or {}
    out += [Paragraph("Kaynak kod analizi ve kapsam", st["h2"]), _kv([
        ("Keşfedilen uç nokta / işlem", f"{ast.get('endpoints', '—')} / {ast.get('operations', '—')}"),
        ("Çözümlenemeyen / hariç tutulan", f"{ast.get('unresolved', '—')} / {ast.get('excluded', '—')}"),
        ("Atlanan senaryo", len(gen.get("skipped_scenarios") or [])),
        ("Uç nokta kapsamı", _pct(m.get("endpoint_coverage"))),
    ], st)]
    out += [Paragraph("Ürün ölçütleri", st["h2"]), _kv([
        ("Üretilen / yürütülen test", f"{m['generated_tests']} / {m['executed_tests']}"),
        ("İlk geçişte çalıştırılabilirlik", _pct(m.get("first_pass_executable"))),
        ("LLM çağrısı", m.get("llm_calls")),
        ("Token (istem / yanıt)", f"{m.get('prompt_tokens') or 0} / {m.get('completion_tokens') or 0}"
         if m.get("llm_calls") else "LLM çağrısı yok"),
        ("Ortalama LLM gecikmesi", f"{m['mean_llm_latency_ms']} ms" if m.get("mean_llm_latency_ms") is not None
         else "ölçülmedi"),
    ], st), Paragraph(_t(m["first_pass_executable"]["definition"]), st["small"])]
    return out


def _tests(doc: dict, st: dict) -> list:
    rows = doc["tests"]
    out = [Paragraph(SECTION_TITLES["GENERATED_TESTS"], st["h1"]),
           Paragraph(f"Toplam {len(rows)} test.", st["base"]), Spacer(1, 3)]
    table = [["Test", "Senaryo / rol", "Yöntem", "Beklenen", "Doğrulama", "Son yürütme"]]
    for r in rows:
        table.append([r["test_name"], f"{r.get('requirement_code') or '—'} / {r.get('role') or '—'}",
                      METHOD_TR.get(r.get("generation_method"), r.get("generation_method")),
                      r.get("expected_status"),
                      VALIDATION_TR.get(r.get("validation_status"), r.get("validation_status"))
                      + (f" (düzeltme {r['repair_count']})" if r.get("repair_count") else ""),
                      r.get("latest_execution_status")])
    out.append(_table(table, [44 * mm, 36 * mm, 22 * mm, 19 * mm, 31 * mm, 26 * mm], st))
    out.append(Paragraph("Test kaynak kodları", st["h2"]))
    for r in rows:
        code, cut = _wrap_code(r.get("source_code") or "")
        block = [Paragraph(f"<b>{_t(r['test_module'])}</b> · {_t(r['test_name'])}", st["small"]),
                 Preformatted(code or "(boş)", st["code"])]
        if cut or r.get("source_truncated"):
            block.append(Paragraph(f"Kod {MAX_CODE_LINES} satırda kısaltıldı; tamamı JSON raporundadır.", st["small"]))
        block.append(Spacer(1, 4))
        # Kısa kod bloğu başlığıyla aynı sayfada tutulur; uzun blok sayfalar arasında bölünebilir.
        out += [KeepTogether(block)] if code.count("\n") < 45 else block
    return out


def _executions(doc: dict, st: dict) -> list:
    rows = doc["executions"]
    counts = doc.get("execution_counts") or {}
    out = [Paragraph(SECTION_TITLES["EXECUTION_RESULTS"], st["h1"])]
    if not rows:
        return out + [Paragraph("Bu analiz için yürütme kaydı yok.", st["base"])]
    out.append(Paragraph("Son deneme · " + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())), st["base"]))
    table = [["Test", "Durum", "Gözlenen HTTP", "Süre (ms)", "Hata türü / kaynağı", "Özet"]]
    for e in rows:
        table.append([e["test_name"], e["status"], e.get("observed_status"), e.get("duration_ms"),
                      f"{e.get('error_type') or '—'} / {e.get('error_origin') or '—'}",
                      (e.get("error_summary") or e.get("skip_reason") or "")[:300]])
    out.append(_table(table, [46 * mm, 16 * mm, 18 * mm, 16 * mm, 30 * mm, 52 * mm], st))
    return out


def _findings(doc: dict, st: dict) -> list:
    rows = doc["findings"]
    out = [Paragraph(SECTION_TITLES["SECURITY_FINDINGS"], st["h1"])]
    if not rows:
        return out + [Paragraph("Bu analizde güvenlik bulgusu kaydedilmedi.", st["base"])]
    c = doc.get("finding_counts") or {}
    out.append(Paragraph("Sınıf: " + ", ".join(f"{CLASS_TR.get(k, k)} {v}" for k, v in
                                              sorted((c.get("by_classification") or {}).items())) +
                         " · Önem: " + ", ".join(f"{SEVERITY_TR.get(k, k)} {v}" for k, v in
                                                 sorted((c.get("by_severity") or {}).items())), st["base"]))
    for f in rows:
        loc = f"{f['file_path']}:{f['line_number']}" if f.get("file_path") and f.get("line_number") else f.get("file_path")
        block = [Paragraph(f"{_t(f['title'])}", st["h2"]), _kv([
            ("Sınıf / önem / güven", f"{CLASS_TR.get(f['classification'], f['classification'])} / "
                                     f"{SEVERITY_TR.get(f['severity'], f['severity'])} / "
                                     f"{SEVERITY_TR.get(f.get('confidence'), f.get('confidence') or '—')}"),
            ("Kural / kaynak", f"{f['rule_id']} / {', '.join(f.get('sources') or [f['source']])}"),
            ("OWASP API Security 2023", f.get("owasp_category") or "eşleşme yok"),
            ("Konum", loc or "—"),
            ("Açıklama", f.get("description") or "—"),
            ("Kanıt", f.get("evidence_excerpt") or "—"),
            ("Öneri", f.get("recommendation") or "—"),
        ], st), Spacer(1, 4)]
        out.append(KeepTogether(block))
    return out


def render(doc: dict, report_label: str) -> bytes:
    """Rapor belgesini PDF baytlarına çevirir."""
    _register_fonts()
    st = _styles()
    buf = io.BytesIO()
    pdf = _Doc(buf, report_label)
    a = doc["analysis"]
    story: list = [
        Paragraph("TestKalkan Analiz Raporu", st["title"]),
        _kv([("Proje", doc["project"]["name"]), ("Analiz", f"#{a['id']} — {STATUS_TR.get(a['status'], a['status'])}"),
             ("Kapsam", SCOPE_TR.get(doc["scope"], doc["scope"])),
             ("Bölümler", ", ".join(SECTION_TITLES[k] for k in doc["sections"])),
             ("Oluşturulma zamanı", format_timestamp(doc["generated_at"])),
             ("Biçim sürümü", doc["schema_version"])], st),
        Spacer(1, 8), Paragraph("İçindekiler", st["h2"]),
    ]
    toc = TableOfContents()
    toc.levelStyles = [st["toc1"]]
    story += [toc, PageBreak()]
    renderers = {"ANALYSIS_SUMMARY": _summary, "GENERATED_TESTS": _tests, "EXECUTION_RESULTS": _executions,
                 "SECURITY_FINDINGS": _findings}
    for key in doc["sections"]:
        story += renderers[key](doc, st)
        story.append(Spacer(1, 6))
    story.append(Paragraph("Kapsam ve sınırlılıklar", st["h1"]))
    story += [Paragraph("• " + _t(x), st["base"]) for x in doc["limitations"]]
    pdf.multiBuild(story, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()
