"""Güvenlik analizi ve bulgu birleştirme — H7-02 / Issue #53.

Kaynaklar ve kanıt türleri:

* **BANDIT** (statik, host): yalnızca ``.py`` dosyalarının yeni bir kopyası üzerinde, **bizim** yapılandırmamızla
  çalışır; projedeki ``.bandit``/``setup.cfg``/``pyproject.toml`` dikkate alınmaz. Bandit kodu import etmez
  (AST okur). Araç hatası "bulgu yok" olarak gösterilmez: durum ``processing_metadata["security"]["tools"]``'ta.
* **DJANGO_CHECKLIST** (statik): H6-07 ``settings_scan`` gözlemleri + DRF varsayılan izin denetimi.
* **AST_ANALYSIS** (statik): endpoint'te izin sınıfı gözlenmeyen/AllowAny durumları (olası erişim açığı).
* **CHECK_DEPLOY** (sandbox): ``manage.py check --deploy`` yalnızca Docker sandbox'ında çalıştırılır.
* **AUTH_TEST** (davranışsal): doğrulanmış bir güvenlik testi 401/403/404 beklerken 2xx gözlediyse.

Sınıflandırma (önem ve güvenden **ayrı**):

* ``VERIFIED``  — davranışsal kanıt (gerçek yürütmede gözlenen yetkisiz erişim) veya sandbox'ta
  ``check --deploy`` ile hedef ayarlarla doğrulanan yapılandırma.
* ``POSSIBLE``  — statik kanıt somut (literal değer, Bandit yüksek/orta güven) ama çalışma ortamında doğrulanmadı.
* ``UNCERTAIN`` — çalışma zamanına bağlı/dinamik ya da düşük güvenli statik sinyal.

OWASP eşlemesi yalnızca OWASP API Security Top 10 **2023** kategorileriyle yapılır; uygun kategori yoksa
``None`` bırakılır (ör. Bandit B602 komut enjeksiyonu: 2023 listesinde "Injection" kategorisi yoktur).
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

from django.db import transaction
from django.utils import timezone

from .access_semantics import login_redirect_denial
from .models import AnalysisRun, Endpoint, SecurityFinding, TestExecution
from .observability import log_event
from .security.redaction import redact, redact_data

logger = logging.getLogger(__name__)

BANDIT_TIMEOUT_S = 120
BANDIT_MAX_FILES = 4000
BANDIT_MAX_BYTES = 40 * 1024 * 1024
_OBSERVED_RX = re.compile(r"check=status expected=(\d{3}) observed=(\d{3})")
# pytest assert yeniden yazımı (LLM testleri): "assert 204 == 403\n +  where 204 = <Response status_code=204, ...>"
_PYTEST_ASSERT_RX = re.compile(r"assert (\d{3}) == (\d{3})\b")
_PYTEST_RESPONSE_RX = re.compile(r"where (\d{3}) = <\w*Response status_code=(\d{3})\b")


def observed_from_failure(summary: str, expected_status: int | None) -> tuple[int, int] | None:
    """FAIL mesajından ``(beklenen, gözlenen)`` durum kodu; kanıt yoksa ``None``.

    1. H3-04 kural tabanlı mesajı: ``check=status expected=X observed=Y``.
    2. pytest assert yeniden yazımı (LLM testleri): iki durum kodunun karşılaştırıldığı ``assert A == B`` ve gözlenen
       değerin gerçek yanıt nesnesinden geldiğini gösteren ``where A = <Response status_code=A ...>``. Diğer taraf
       testin referanstaki beklenen durumuna birebir eşit olmalıdır; aksi halde (ör. model yanlış beklenti yazdıysa)
       bulgu üretilmez."""
    summary = summary or ""
    m = _OBSERVED_RX.search(summary)
    if m:
        return int(m.group(1)), int(m.group(2))
    if expected_status is None:
        return None
    a = _PYTEST_ASSERT_RX.search(summary)
    if not a:
        return None
    left, right = int(a.group(1)), int(a.group(2))
    from_response = {int(w.group(1)) for w in _PYTEST_RESPONSE_RX.finditer(summary) if w.group(1) == w.group(2)}
    if left in from_response and right == expected_status:
        return right, left
    if right in from_response and left == expected_status:
        return left, right
    return None

# ------------------------------------------------------------------------------------------- katalog

#: Kural → (OWASP API 2023 | None, öneri anahtarı). Eşleşme yoksa None (zorla kategori atanmaz).
OWASP_MAP: dict[str, str | None] = {
    # davranışsal
    "AUTHZ_OBJECT_ACCESS": "API1:2023",          # BOLA
    "AUTHN_MISSING": "API2:2023",                # kimlik doğrulama olmadan erişim
    "AUTHZ_FUNCTION_ACCESS": "API5:2023",        # BFLA (rol/işlev düzeyi)
    # AST / checklist
    "ENDPOINT_NO_PERMISSION": "API5:2023",
    "ENDPOINT_ALLOW_ANY_UNSAFE": "API5:2023",
    "DRF_DEFAULT_ALLOW_ANY": "API8:2023",
    "DEBUG_ENABLED": "API8:2023",
    "DEBUG_RUNTIME_DEPENDENT": "API8:2023",
    "SESSION_COOKIE_SECURE_DISABLED": "API8:2023",
    "CSRF_COOKIE_SECURE_DISABLED": "API8:2023",
    "SECURE_SSL_REDIRECT_DISABLED": "API8:2023",
    "ALLOWED_HOSTS_WILDCARD": "API8:2023",
    "MIDDLEWARE_MISSING": "API8:2023",
    "SECRET_KEY_HARDCODED": "API8:2023",
    "SECRET_KEY_HARDCODED_FALLBACK": "API8:2023",
    "SECRET_SETTING_HARDCODED": "API8:2023",
    # check --deploy (security.W***) → tümü güvenlik yapılandırması
    "security.*": "API8:2023",
    # Bandit
    "B105": "API8:2023", "B106": "API8:2023", "B107": "API8:2023",   # sabit parola
    "B201": "API8:2023",                                              # Flask debug=True
    "B501": "API8:2023", "B502": "API8:2023", "B503": "API8:2023", "B504": "API8:2023",  # TLS doğrulama
    "B113": "API4:2023",                                              # zaman aşımsız istek (kaynak tüketimi)
    "B310": "API7:2023",                                              # urlopen: SSRF riski
}

#: Öneri kataloğu: bulguya özgü, uygulanabilir metin (genel "güvenliği artırın" yok).
RECOMMENDATIONS: dict[str, str] = {
    "AUTHZ_OBJECT_ACCESS": "Nesne düzeyinde sahiplik denetimi ekleyin: get_queryset'i request.user'a göre filtreleyin "
                           "veya has_object_permission içinde owner == request.user kontrol edin.",
    "AUTHN_MISSING": "Endpoint'e IsAuthenticated (veya daha kısıtlayıcı) permission_classes ekleyin; anonim isteğin "
                     "401/403 aldığını test edin.",
    "AUTHZ_FUNCTION_ACCESS": "Rol/işlev düzeyi izin ekleyin (ör. IsAdminUser veya özel izin); yazma işlemlerini "
                             "yetkili rollerle sınırlayın.",
    "ENDPOINT_NO_PERMISSION": "View için açık permission_classes tanımlayın; DRF varsayılanına güvenmeyin.",
    "ENDPOINT_ALLOW_ANY_UNSAFE": "Yazma (POST/PUT/PATCH/DELETE) yöntemlerinde AllowAny kullanmayın; "
                                "IsAuthenticated + nesne/rol izni uygulayın.",
    "DRF_DEFAULT_ALLOW_ANY": "REST_FRAMEWORK['DEFAULT_PERMISSION_CLASSES'] değerini "
                             "['rest_framework.permissions.IsAuthenticated'] yapın.",
    "DEBUG_ENABLED": "Üretimde DEBUG = False kullanın; değeri ortam değişkeninden güvenli varsayılanla okuyun.",
    "DEBUG_RUNTIME_DEPENDENT": "DEBUG ortam değişkenine bağlı: üretim dağıtımında False olduğunu ve varsayılanın "
                               "False olduğunu doğrulayın.",
    "SESSION_COOKIE_SECURE_DISABLED": "SESSION_COOKIE_SECURE = True ayarlayın (yalnızca HTTPS üzerinden çerez).",
    "CSRF_COOKIE_SECURE_DISABLED": "CSRF_COOKIE_SECURE = True ayarlayın.",
    "SECURE_SSL_REDIRECT_DISABLED": "SECURE_SSL_REDIRECT = True ayarlayın (veya yönlendirmeyi ters vekilde yapın).",
    "ALLOWED_HOSTS_WILDCARD": "ALLOWED_HOSTS'ta '*' yerine gerçek alan adlarını listeleyin.",
    "MIDDLEWARE_MISSING": "Eksik güvenlik middleware'ini MIDDLEWARE listesine ekleyin.",
    "SECRET_KEY_HARDCODED": "SECRET_KEY'i kaynak koddan kaldırın, ortam değişkeni/gizli yöneticisinden okuyun ve "
                            "anahtarı döndürün (rotate).",
    "SECRET_KEY_HARDCODED_FALLBACK": "SECRET_KEY için sabit yedek değeri kaldırın; değer yoksa uygulama başlamasın.",
    "SECRET_SETTING_HARDCODED": "Gizli ayarı kaynak koddan kaldırın ve ortam değişkeninden okuyun.",
    "SECRET_KEY_WEAK": "En az 50 karakterli, rastgele ve 'django-insecure-' önekisiz bir SECRET_KEY üretin "
                       "(django.core.management.utils.get_random_secret_key) ve ortam değişkeninden okuyun.",
    "CHECK_DEPLOY": "Django dağıtım denetimi uyarısını giderin (bkz. bulgu açıklamasındaki ayar).",
    "BANDIT_HARDCODED_PASSWORD": "Sabit parolayı kaldırın; gizli değerleri ortam değişkeninden okuyun.",
    "BANDIT_SUBPROCESS": "shell=True kullanmayın; argümanları liste olarak verin ve kullanıcı girdisini doğrulayın.",
    "BANDIT_EVAL": "eval/exec kullanmayın; ast.literal_eval veya açık ayrıştırıcı kullanın.",
    "BANDIT_SQL": "Ham SQL yerine ORM veya parametreli sorgu kullanın.",
    "BANDIT_DESERIALIZE": "Güvenilmeyen veriyi pickle/yaml.load ile açmayın; json veya yaml.safe_load kullanın.",
    "BANDIT_TLS": "TLS sertifika doğrulamasını kapatmayın (verify=True).",
    "BANDIT_GENERIC": "Bandit kuralının açıklamasındaki riskli kullanımı gözden geçirip güvenli alternatifle değiştirin.",
}

#: G-17 (H9-05): katalogdaki genel metinler yerine Bandit kuralına ve check --deploy kimliğine özgü öneriler.
#: Bilinen her Bandit kuralı (1.8) ve Django güvenlik denetimi özel bir anahtar alır; BANDIT_GENERIC ve CHECK_DEPLOY
#: yalnızca araçların gelecekte ekleyeceği bilinmeyen kimlikler için yedektir.
_BANDIT_SPECIFIC: dict[str, str] = {
    "B101": "Güvenlik denetimini assert ile yapmayın (python -O ile kaldırılır); açık if + istisna kullanın.",
    "B103": "Dosya izinlerini en az yetkiyle verin (ör. 0o600/0o640); başkalarına yazma/çalıştırma izni vermeyin.",
    "B104": "Sunucuyu 0.0.0.0 yerine gereken arayüze bağlayın veya erişimi güvenlik duvarı/ters vekille sınırlayın.",
    "B108": "Sabit /tmp yolu yerine tempfile.mkstemp/TemporaryDirectory kullanın (öngörülebilir dosya adı saldırısı).",
    "B110": "İstisnayı sessizce yutmayın (try/except: pass); beklenen istisnayı daraltın ve loglayın.",
    "B112": "Döngüde istisnayı sessizce atlamayın (except: continue); istisnayı daraltın ve loglayın.",
    "B113": "requests çağrılarına timeout verin (ör. timeout=10); zaman aşımsız istek kaynak tüketimine açıktır.",
    "B201": "Flask'ı debug=True ile çalıştırmayın; Werkzeug hata ayıklayıcısı uzaktan kod çalıştırmaya izin verir.",
    "B202": "tarfile.extractall'ı üyeleri doğrulamadan çağırmayın; filter='data' kullanın veya yol aşımını denetleyin.",
    "B302": "marshal ile güvenilmeyen veri açmayın; json gibi güvenli bir biçim kullanın.",
    "B303": "MD5/SHA1'i güvenlik amacıyla kullanmayın; SHA-256 veya parolalar için Django parola hasher'ı kullanın.",
    "B304": "Zayıf veya modsuz şifreleme kullanmayın; cryptography kütüphanesinin AES-GCM/Fernet API'sini kullanın.",
    "B305": "ECB gibi güvensiz şifreleme modlarını kullanmayın; AES-GCM gibi kimlik doğrulamalı mod kullanın.",
    "B306": "tempfile.mktemp yarış durumuna açıktır; tempfile.mkstemp veya NamedTemporaryFile kullanın.",
    "B308": "mark_safe'i kullanıcı girdisiyle çağırmayın; format_html veya şablon otomatik kaçışını kullanın.",
    "B310": "urlopen'a kullanıcı URL'si vermeyin; şemayı (yalnızca https) ve hedef alan adını izinli listeyle denetleyin.",
    "B311": "Güvenlik amaçlı rastgelelikte random yerine secrets modülünü kullanın.",
    "B312": "Telnet şifresizdir; SSH gibi şifreli bir protokol kullanın.",
    "B313": "Güvenilmeyen XML'i standart ayrıştırıcıyla açmayın; defusedxml kullanın (XXE ve billion laughs).",
    "B320": "lxml ile güvenilmeyen XML ayrıştırırken defusedxml.lxml veya resolve_entities=False kullanın.",
    "B321": "FTP şifresizdir; SFTP/FTPS kullanın.",
    "B323": "ssl._create_unverified_context kullanmayın; sertifika doğrulaması açık varsayılan bağlamı kullanın.",
    "B324": "hashlib'de MD5/SHA1'i güvenlik amacıyla kullanmayın; gerekirse usedforsecurity=False belirtin veya SHA-256 kullanın.",
    "B401": "telnetlib yerine şifreli bir protokol kütüphanesi (ör. paramiko) kullanın.",
    "B402": "ftplib yerine şifreli aktarım (SFTP/FTPS) kullanın.",
    "B403": "pickle ile güvenilmeyen veri açmayın; json kullanın.",
    "B404": "subprocess kullanırken komutu sabit argüman listesiyle verin, shell=False tutun ve girdiyi doğrulayın.",
    "B405": "Güvenilmeyen XML için xml.etree yerine defusedxml kullanın.",
    "B406": "Güvenilmeyen XML için xml.sax yerine defusedxml.sax kullanın.",
    "B407": "Güvenilmeyen XML için xml.dom.expatbuilder yerine defusedxml kullanın.",
    "B408": "Güvenilmeyen XML için xml.dom.minidom yerine defusedxml.minidom kullanın.",
    "B409": "Güvenilmeyen XML için xml.dom.pulldom yerine defusedxml.pulldom kullanın.",
    "B410": "Güvenilmeyen XML için lxml yerine defusedxml.lxml kullanın veya varlık çözümlemesini kapatın.",
    "B411": "xmlrpc'yi defusedxml.xmlrpc.monkey_patch() ile koruyun.",
    "B412": "httpoxy açığına karşı CGI'da Proxy başlığını yok sayın; wsgiref.handlers.CGIHandler kullanmayın.",
    "B413": "Bakımı bırakılmış pycrypto yerine cryptography kütüphanesini kullanın.",
    "B415": "IPMI protokolünü güvenilmeyen ağlarda kullanmayın.",
    "B502": "SSLv2/SSLv3/TLS 1.0 kullanmayın; ssl.PROTOCOL_TLS_CLIENT ve en az TLS 1.2 kullanın.",
    "B503": "Varsayılan olarak zayıf protokol seçen SSL ayarlarını kullanmayın; en az TLS 1.2 belirtin.",
    "B504": "SSL bağlantısında protokol sürümünü açıkça en az TLS 1.2 olarak belirtin.",
    "B505": "Zayıf anahtar boyutu kullanmayın: RSA/DSA en az 2048 bit, EC en az 224 bit.",
    "B507": "SSH'de AutoAddPolicy/WarningPolicy kullanmayın; bilinen anahtarlarla RejectPolicy kullanın.",
    "B508": "SNMPv1/v2c yerine kimlik doğrulamalı SNMPv3 kullanın.",
    "B509": "SNMPv3'te authPriv düzeyi ve güçlü şifreleme kullanın.",
    "B601": "paramiko exec_command'a kullanıcı girdisi vermeyin; komutu sabit tutun ve shlex.quote ile kaçışlayın.",
    "B606": "Kabuksuz süreç başlatmada da yürütülebilir dosyanın yolunu sabit ve doğrulanmış tutun.",
    "B607": "Süreci kısmi yol yerine tam yürütülebilir yoluyla başlatın (PATH ele geçirmesine karşı).",
    "B609": "Kabuk komutunda joker karakter (*) kullanmayın; dosya listesini Python'da (glob) üretin.",
    "B612": "logging.config.listen ağdan yapılandırma ve kod yükler; kullanmayın veya yalnızca yerel arayüzde, doğrulamayla açın.",
    "B613": "Kaynak koddaki çift yönlü Unicode kontrol karakterlerini (Trojan Source) kaldırın.",
    "B614": "torch.load'u güvenilmeyen dosyayla çağırmayın; weights_only=True veya safetensors kullanın.",
    "B615": "Hugging Face modelini sabit revizyonla (revision=<commit>) indirin.",
    "B701": "Jinja2 Environment'ı autoescape=True (veya select_autoescape) ile oluşturun.",
    "B702": "Mako şablonlarında varsayılan kaçışı açın (default_filters=['h']).",
    "B703": "Django mark_safe/SafeString'i kullanıcı girdisiyle kullanmayın; format_html kullanın.",
    "B704": "markupsafe.Markup'a kullanıcı girdisi vermeyin; Markup.format/escape kullanın.",
}
#: Mevcut genel anahtarlara giden Bandit kuralları (metinleri zaten kurala özgüdür).
_BANDIT_REC = {"B105": "BANDIT_HARDCODED_PASSWORD", "B106": "BANDIT_HARDCODED_PASSWORD",
               "B107": "BANDIT_HARDCODED_PASSWORD", "B602": "BANDIT_SUBPROCESS", "B603": "BANDIT_SUBPROCESS",
               "B604": "BANDIT_SUBPROCESS", "B605": "BANDIT_SUBPROCESS", "B307": "BANDIT_EVAL", "B102": "BANDIT_EVAL",
               "B608": "BANDIT_SQL", "B610": "BANDIT_SQL", "B611": "BANDIT_SQL", "B301": "BANDIT_DESERIALIZE",
               "B506": "BANDIT_DESERIALIZE", "B501": "BANDIT_TLS",
               # Aynı riskin farklı API'leri (blacklist çağrıları): kuralın içe aktarma karşılığıyla aynı öneri.
               "B314": "BANDIT_B313", "B315": "BANDIT_B313", "B316": "BANDIT_B313", "B317": "BANDIT_B313",
               "B318": "BANDIT_B313", "B319": "BANDIT_B313", "B414": "BANDIT_B413"}
for _rule, _text in _BANDIT_SPECIFIC.items():
    RECOMMENDATIONS[f"BANDIT_{_rule}"] = _text
    _BANDIT_REC.setdefault(_rule, f"BANDIT_{_rule}")

#: check --deploy kimliği → öneri. Checklist ile aynı sorunlar (_CHECK_TO_SETTING) o anahtarı kullanmaya devam eder.
_CHECK_SPECIFIC: dict[str, str] = {
    "security.W004": "SECURE_HSTS_SECONDS'ı (ör. 31536000) ayarlayın; önce kısa süreyle deneyip tüm alt alanların "
                     "HTTPS sunduğunu doğrulayın.",
    "security.W005": "Tüm alt alanlar HTTPS ise SECURE_HSTS_INCLUDE_SUBDOMAINS = True ayarlayın.",
    "security.W006": "SECURE_CONTENT_TYPE_NOSNIFF = True ayarlayın (X-Content-Type-Options: nosniff).",
    "security.W010": "SESSION_COOKIE_SECURE = True ayarlayın (oturum çerezi yalnızca HTTPS).",
    "security.W011": "SessionMiddleware kullanılıyorsa SESSION_COOKIE_SECURE = True ayarlayın.",
    "security.W013": "SESSION_COOKIE_HTTPONLY = True ayarlayın (JavaScript oturum çerezini okuyamasın).",
    "security.W014": "SessionMiddleware kullanılıyorsa SESSION_COOKIE_HTTPONLY = True ayarlayın.",
    "security.W015": "SESSION_COOKIE_HTTPONLY = True ayarlayın.",
    "security.W019": "X_FRAME_OPTIONS = 'DENY' ayarlayın (sayfa çerçevelenmeyecekse; clickjacking).",
    "security.W020": "ALLOWED_HOSTS'a sunulan gerçek alan adlarını yazın; boş bırakmayın.",
    "security.W021": "HSTS preload listesine girmek için SECURE_HSTS_PRELOAD = True ayarlayın (alt alanlar dahil HTTPS şart).",
    "security.W022": "SECURE_REFERRER_POLICY'yi 'same-origin' veya 'strict-origin-when-cross-origin' yapın.",
    "security.E023": "SECURE_REFERRER_POLICY değerini geçerli bir Referrer-Policy değeriyle değiştirin.",
    "security.W025": "SECRET_KEY_FALLBACKS içindeki zayıf anahtarları kaldırın veya güçlü rastgele anahtarlarla değiştirin.",
    "security.E024": "SECURE_CROSS_ORIGIN_OPENER_POLICY'yi geçerli bir değerle ('same-origin' gibi) ayarlayın.",
    "security.E101": "CSRF_FAILURE_VIEW'i (request, reason=\"\") imzasını kabul eden bir görünüm yapın.",
    "security.E102": "CSRF_FAILURE_VIEW yolunu içe aktarılabilir gerçek bir görünüme yönlendirin.",
}
_CHECK_REC = {cid: "CHECK_" + cid.split(".", 1)[1] for cid in _CHECK_SPECIFIC}
for _cid, _text in _CHECK_SPECIFIC.items():
    RECOMMENDATIONS[_CHECK_REC[_cid]] = _text
_SEVERITY = {"HIGH": "HIGH", "MEDIUM": "MEDIUM", "LOW": "LOW"}
#: Kanıt kesitinde string literal'leri maskelenen (gizli değer içerebilecek) Bandit kuralları.
_SECRET_RULES = {"B105", "B106", "B107"}
_STR_LITERAL_RX = re.compile(r"""(?P<q>['"]{1,3})(?:(?!(?P=q)).)*(?P=q)""")


def mask_literals(code: str) -> str:
    return _STR_LITERAL_RX.sub("'<maskelendi>'", code)
_CHECKLIST_SEVERITY = {"DEBUG_ENABLED": "HIGH", "SECRET_KEY_HARDCODED": "HIGH", "SECRET_KEY_HARDCODED_FALLBACK": "MEDIUM",
                       "SECRET_SETTING_HARDCODED": "MEDIUM", "ALLOWED_HOSTS_WILDCARD": "MEDIUM",
                       "DRF_DEFAULT_ALLOW_ANY": "MEDIUM", "DEBUG_RUNTIME_DEPENDENT": "LOW",
                       "MIDDLEWARE_MISSING": "MEDIUM"}
_TITLES = {
    "DEBUG_ENABLED": "DEBUG açık (literal True)", "DEBUG_RUNTIME_DEPENDENT": "DEBUG çalışma ortamına bağlı",
    "SESSION_COOKIE_SECURE_DISABLED": "SESSION_COOKIE_SECURE kapalı", "CSRF_COOKIE_SECURE_DISABLED": "CSRF_COOKIE_SECURE kapalı",
    "SECURE_SSL_REDIRECT_DISABLED": "SECURE_SSL_REDIRECT kapalı", "ALLOWED_HOSTS_WILDCARD": "ALLOWED_HOSTS joker karakter içeriyor",
    "MIDDLEWARE_MISSING": "Güvenlik middleware'i eksik", "SECRET_KEY_HARDCODED": "SECRET_KEY kaynak kodda sabit",
    "SECRET_KEY_HARDCODED_FALLBACK": "SECRET_KEY için sabit yedek değer", "SECRET_SETTING_HARDCODED": "Gizli ayar kaynak kodda sabit",
    "DRF_DEFAULT_ALLOW_ANY": "DRF varsayılan izni AllowAny", "ENDPOINT_NO_PERMISSION": "Endpoint'te izin sınıfı gözlenmedi",
    "ENDPOINT_ALLOW_ANY_UNSAFE": "Yazma işleminde AllowAny",
    "AUTHZ_OBJECT_ACCESS": "Başka kullanıcının nesnesine yetkisiz erişim gözlendi",
    "AUTHN_MISSING": "Kimlik doğrulamasız erişim gözlendi", "AUTHZ_FUNCTION_ACCESS": "Yetkisiz rol işlemi gözlendi",
}


def owasp_for(rule: str) -> str | None:
    if rule in OWASP_MAP:
        return OWASP_MAP[rule]
    if rule.startswith("security."):
        return OWASP_MAP["security.*"]
    return None


def fingerprint(*parts) -> str:
    """Kopya tespiti: kaynaktan bağımsız *aynı sorun* anahtarı (ör. ayar adı) + kural kökü."""
    return hashlib.sha256("\x1f".join(str(p) for p in parts).encode("utf-8")).hexdigest()


def _safe_rel(path: str | None) -> str:
    p = (path or "").replace("\\", "/").lstrip("/")
    return "" if ".." in p.split("/") else p[:500]


@dataclass
class Candidate:
    source: str
    rule_id: str
    severity: str
    classification: str
    title: str
    description: str = ""
    file_path: str = ""
    line_number: int | None = None
    evidence: str = ""
    confidence: str | None = None
    owasp: str | None = None
    recommendation_key: str | None = None
    key: tuple = ()
    endpoint_id: int | None = None
    test_execution_id: int | None = None
    details: dict = field(default_factory=dict)


_RANK = {"VERIFIED": 3, "POSSIBLE": 2, "UNCERTAIN": 1}
_SEV_RANK = {"HIGH": 3, "MEDIUM": 2, "LOW": 1, "UNKNOWN": 0}


def persist_findings(run_id: int, candidates: list[Candidate]) -> dict:
    """Bulguları parmak iziyle birleştirir: aynı sorun farklı kaynaklardan gelirse tek kayıt olur, kanıtlar
    ``details["evidence"]``'te toplanır ve en güçlü sınıf/önem korunur. Tekrar çalıştırma çoğaltmaz."""
    created = merged = 0
    with transaction.atomic():
        run = AnalysisRun.objects.select_for_update().get(pk=run_id)
        for c in candidates:
            fp = fingerprint(*(c.key or (c.source, c.rule_id, c.file_path, c.line_number)))
            ev_entry = redact_data({"source": c.source, "rule_id": c.rule_id, "classification": c.classification,
                                    "file": c.file_path or None, "line": c.line_number,
                                    "excerpt": redact(c.evidence)[:300] if c.evidence else None, **c.details})
            existing = SecurityFinding.objects.select_for_update().filter(analysis_run=run, fingerprint=fp).first()
            if existing is None:
                SecurityFinding.objects.create(
                    analysis_run=run, source=c.source, rule_id=c.rule_id[:100], severity=c.severity,
                    classification=c.classification, title=c.title[:255], description=redact(c.description)[:5000],
                    file_path=_safe_rel(c.file_path), line_number=c.line_number if (c.line_number or 0) >= 1 else None,
                    evidence_excerpt=redact(c.evidence)[:1000], recommendation_key=c.recommendation_key,
                    confidence=c.confidence, owasp_category=c.owasp, endpoint_id=c.endpoint_id,
                    test_execution_id=c.test_execution_id, fingerprint=fp,
                    details={"evidence": [ev_entry], "sources": [c.source]})
                created += 1
                continue
            details = dict(existing.details or {})
            evidence = list(details.get("evidence") or [])
            if ev_entry not in evidence and len(evidence) < 20:
                evidence.append(ev_entry)
            details["evidence"] = evidence
            details["sources"] = sorted(set(details.get("sources") or []) | {c.source})
            if _RANK[c.classification] > _RANK[existing.classification]:
                # Sınıf yükselirse görünen metin de güçlü kanıta ait olmalı: "doğrulanmış açık değildir" diyen
                # statik açıklama VERIFIED kayıtta kalmaz (önceki kanıt details.evidence'te korunur).
                existing.classification = c.classification
                existing.source = c.source
                existing.title = c.title[:255]
                existing.description = redact(c.description)[:5000]
                existing.evidence_excerpt = redact(c.evidence)[:1000] if c.evidence else existing.evidence_excerpt
                existing.confidence = c.confidence or existing.confidence
                existing.test_execution_id = c.test_execution_id or existing.test_execution_id
            if _SEV_RANK[c.severity] > _SEV_RANK[existing.severity]:
                existing.severity = c.severity
            existing.owasp_category = existing.owasp_category or c.owasp
            existing.recommendation_key = existing.recommendation_key or c.recommendation_key
            existing.endpoint_id = existing.endpoint_id or c.endpoint_id
            existing.details = details
            existing.save()
            merged += 1
    return {"created": created, "merged": merged}


# ------------------------------------------------------------------------------------------- statik

def checklist_candidates(report: dict) -> list[Candidate]:
    settings = (report or {}).get("settings") or {}
    out: list[Candidate] = []
    for f in settings.get("findings") or []:
        rule = f.get("rule") or ""
        if not rule:
            continue
        ev = f.get("evidence") or {}
        runtime_dependent = rule == "DEBUG_RUNTIME_DEPENDENT" or "not_set" in str(f.get("observed", ""))
        # not_set: Django varsayılanı False olduğu için somut; yine de çalışma ortamı (ör. vekil) doğrulanmadı.
        classification = "UNCERTAIN" if rule == "DEBUG_RUNTIME_DEPENDENT" else "POSSIBLE"
        setting = f.get("setting") or ""
        extra = f.get("observed") if rule == "MIDDLEWARE_MISSING" else ""
        out.append(Candidate(
            source="DJANGO_CHECKLIST", rule_id=rule, severity=_CHECKLIST_SEVERITY.get(rule, "LOW"),
            classification=classification, title=_TITLES.get(rule, rule) + (f": {extra}" if extra else ""),
            description=(f"{setting} gözlemi: {f.get('observed')}. " + (f.get("context") or "")).strip(),
            file_path=ev.get("file") or "", line_number=ev.get("line"),
            evidence=f"{setting} = {f.get('observed')}", confidence="HIGH" if not runtime_dependent else "MEDIUM",
            owasp=owasp_for(rule), recommendation_key=rule if rule in RECOMMENDATIONS else None,
            key=("CONFIG", setting, rule, extra)))
    rf = settings.get("rest_framework") or {}
    perms = rf.get("default_permission_classes")
    if (rf.get("source") == "framework_default") or (rf.get("source") == "observed" and (perms is None or "AllowAny" in perms)):
        out.append(Candidate(
            source="DJANGO_CHECKLIST", rule_id="DRF_DEFAULT_ALLOW_ANY", severity="MEDIUM", classification="POSSIBLE",
            title=_TITLES["DRF_DEFAULT_ALLOW_ANY"],
            description="DRF DEFAULT_PERMISSION_CLASSES açıkça kısıtlanmamış (DRF varsayılanı AllowAny). Kendi "
                        "permission_classes'ını tanımlamayan her view anonim erişime açıktır.",
            evidence=f"DEFAULT_PERMISSION_CLASSES = {perms if perms is not None else '<tanımsız → AllowAny>'}",
            confidence="HIGH" if rf.get("source") == "observed" else "MEDIUM", owasp=owasp_for("DRF_DEFAULT_ALLOW_ANY"),
            recommendation_key="DRF_DEFAULT_ALLOW_ANY", key=("CONFIG", "DEFAULT_PERMISSION_CLASSES")))
    return out


def ast_candidates(report: dict, endpoint_ids: dict[tuple[str, str], int]) -> list[Candidate]:
    """Endpoint düzeyinde statik erişim kanıtı (yalnızca gözlenen/çerçeve kuralı; tahmin değil)."""
    out: list[Candidate] = []
    for ep in (report or {}).get("endpoints") or []:
        view = ep.get("view") or {}
        for method, op in sorted((ep.get("operations") or {}).items()):
            authz = (op or {}).get("authorization") or {}
            perms = authz.get("permission_classes")
            if perms is None:
                continue
            unsafe = method not in ("GET", "HEAD", "OPTIONS")
            if "AllowAny" in perms and unsafe:
                rule = "ENDPOINT_ALLOW_ANY_UNSAFE"
            elif perms == [] and authz.get("source") in ("view_attribute", "settings"):
                rule = "ENDPOINT_NO_PERMISSION"
            else:
                continue
            out.append(Candidate(
                source="AST_ANALYSIS", rule_id=rule, severity="HIGH" if unsafe else "MEDIUM", classification="POSSIBLE",
                title=f"{_TITLES[rule]}: {method} {ep.get('path')}",
                description=f"{view.get('name')} ({method}) için permission_classes = {perms} "
                            f"(kaynak: {authz.get('source')}). Statik gözlem; davranışsal doğrulama yürütme sonucundadır.",
                file_path=view.get("file") or "", line_number=view.get("line"),
                evidence=f"permission_classes = {perms}", confidence="HIGH" if authz.get("source") == "view_attribute"
                else "MEDIUM", owasp=owasp_for(rule), recommendation_key=rule,
                endpoint_id=endpoint_ids.get((ep.get("path"), method)), key=("ACCESS", ep.get("path"), method)))
    return out


def _bandit_config() -> str:
    # B101 (assert_used) atlanır: Django uygulama kodundaki assert'ler API güvenlik bulgusu üretmez ve gürültüdür.
    return json.dumps({"exclude_dirs": [], "skips": ["B101"]})


def run_bandit(tree, project_root: str) -> tuple[dict, list[Candidate]]:
    """Bandit'i proje ``.py`` dosyalarının taze kopyasında çalıştırır. Dönüş: (araç durumu, adaylar).

    Durumlar: ``OK`` (bulgu olsun/olmasın başarıyla tarandı), ``TOOL_ERROR`` (bandit çalışmadı/çıktısı bozuk),
    ``TIMEOUT``, ``SKIPPED_LIMIT``, ``NOT_INSTALLED``. Yalnızca ``OK`` "bulgu yok" anlamına gelebilir."""
    prefix = f"{project_root.strip('/')}/" if project_root.strip("/") else ""
    files = {p[len(prefix):]: data for p, data in tree.python.items() if p.startswith(prefix)}
    if not files:
        return {"status": "OK", "files_scanned": 0, "findings": 0}, []
    if len(files) > BANDIT_MAX_FILES or sum(len(d or b"") for d in files.values()) > BANDIT_MAX_BYTES:
        return {"status": "SKIPPED_LIMIT", "files_scanned": 0}, []
    try:
        import bandit  # noqa: F401
    except ImportError:
        return {"status": "NOT_INSTALLED"}, []
    work = Path(tempfile.mkdtemp(prefix="tk-bandit-"))
    try:
        src = work / "src"
        for rel, data in files.items():
            target = src / rel
            if not target.resolve().is_relative_to(src.resolve()):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data or b"")
        cfg = work / "tk-bandit.yaml"
        cfg.write_text(_bandit_config())
        ini = work / "tk-bandit.ini"
        ini.write_text("[bandit]\n")
        out = work / "report.json"
        argv = [sys.executable, "-I", "-m", "bandit", "-r", str(src), "-c", str(cfg), "--ini", str(ini),
                "-f", "json", "-o", str(out), "-q"]
        try:
            proc = subprocess.run(argv, capture_output=True, timeout=BANDIT_TIMEOUT_S, cwd=str(work), check=False,
                                  env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(work)})
        except subprocess.TimeoutExpired:
            return {"status": "TIMEOUT"}, []
        # Bandit: 0 = bulgu yok, 1 = bulgu var; diğerleri araç hatası. Rapor yoksa da araç hatası.
        if proc.returncode not in (0, 1) or not out.exists():
            return {"status": "TOOL_ERROR", "exit_code": proc.returncode,
                    "detail": redact(proc.stderr.decode(errors="replace"))[-300:].replace(str(work), "<work>")}, []
        try:
            data = json.loads(out.read_text())
        except ValueError:
            return {"status": "TOOL_ERROR", "detail": "rapor JSON değil"}, []
        errors = [e for e in data.get("errors") or []]
        results = data.get("results") or []
        if proc.returncode == 1 and not results:
            return {"status": "TOOL_ERROR", "detail": "çıkış kodu bulgu bildirdi ama sonuç yok"}, []
        cands = []
        for r in results:
            rel = os.path.relpath(r.get("filename", ""), src).replace("\\", "/")
            test_id = str(r.get("test_id") or "B000")
            sev = _SEVERITY.get(str(r.get("issue_severity", "")).upper(), "UNKNOWN")
            conf = _SEVERITY.get(str(r.get("issue_confidence", "")).upper(), "UNKNOWN")
            classification = "POSSIBLE" if conf in ("HIGH", "MEDIUM") else "UNCERTAIN"
            path = f"{prefix}{rel}"
            cands.append(Candidate(
                source="BANDIT", rule_id=test_id, severity=sev, classification=classification,
                title=f"{test_id} {r.get('test_name', '')}".strip(),
                description=(mask_literals if test_id in _SECRET_RULES else str)(str(r.get("issue_text", "")))[:2000],
                file_path=path, line_number=r.get("line_number"),
                evidence=(mask_literals if test_id in _SECRET_RULES else str)(str(r.get("code", "")))[:600],
                confidence=conf, owasp=owasp_for(test_id),
                recommendation_key=_BANDIT_REC.get(test_id, "BANDIT_GENERIC"),
                key=("BANDIT", test_id, path, r.get("line_number")),
                details={"cwe": (r.get("issue_cwe") or {}).get("id")}))
        status = {"status": "OK", "files_scanned": len(files), "findings": len(cands),
                  "parse_errors": len(errors), "version": _bandit_version()}
        if errors:
            status["parse_error_files"] = [os.path.relpath(e.get("filename", ""), src)[:200] for e in errors[:10]]
        return status, cands
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _bandit_version() -> str | None:
    try:
        from importlib.metadata import version
        return version("bandit")
    except Exception:  # noqa: BLE001
        return None


def correlate_secret_findings(config_cands: list[Candidate], bandit_cands: list[Candidate]) -> int:
    """Bandit sabit gizli değer bulgusu (B105/B106/B107) ile checklist'in aynı dosya **ve satırdaki** gizli ayar
    bulgusu aynı sorundur: Bandit adayı checklist anahtarını alır, ``persist_findings`` tek kayıtta birleştirir
    ve iki kaynağın kanıtı ``details.evidence``'te korunur. Satır eşleşmesi yoksa birleştirme yapılmaz."""
    by_loc = {(c.file_path, c.line_number): c for c in config_cands
              if c.source == "DJANGO_CHECKLIST" and c.rule_id in ("SECRET_KEY_HARDCODED", "SECRET_KEY_HARDCODED_FALLBACK",
                                                                    "SECRET_SETTING_HARDCODED")
              and c.file_path and c.line_number}
    n = 0
    for b in bandit_cands:
        match = by_loc.get((b.file_path, b.line_number)) if b.rule_id in _SECRET_RULES else None
        if match is not None:
            b.key = match.key
            n += 1
    return n


# ---------------------------------------------------------------------------------------------- H8-04 / #61 logları
#: Araç çalışmadı / sonuç üretemedi (teknik hata) — bulgu yokluğu ile karıştırılmaz.
_TOOL_FAILED = {"TOOL_ERROR", "TIMEOUT"}
#: Araç bu ortamda/girdide uygulanamadı (yapılandırma veya girdi sınırı).
_TOOL_SKIPPED = {"NOT_AVAILABLE", "NOT_INSTALLED", "SKIPPED_LIMIT"}


def _tool_exception(run_id: int, tool: str, exc: Exception) -> None:
    log_event(logger, logging.ERROR, "security.tool.failed", "Güvenlik aracı teknik hatası.", analysis_run_id=run_id,
              tool=tool, status="TOOL_ERROR", exception_type=type(exc).__name__, exc_info=exc)


def _log_scan_result(run_id: int, phase: str, tools: dict, counts: dict, candidates: list, started: float,
                     excepted: set[str]) -> None:
    """Araç durumları (tamamlandı / uygulanamadı / teknik hata) ile tespit edilen bulgular ayrı olaylardır."""
    for tool, st in tools.items():
        status = (st or {}).get("status")
        if status in _TOOL_FAILED:
            if tool not in excepted:
                log_event(logger, logging.ERROR, "security.tool.failed", "Güvenlik aracı sonuç üretemedi.",
                          analysis_run_id=run_id, tool=tool, status=status, exit_code=st.get("exit_code"))
        elif status in _TOOL_SKIPPED:
            log_event(logger, logging.WARNING, "security.tool.skipped", "Güvenlik aracı uygulanamadı.",
                      analysis_run_id=run_id, tool=tool, status=status, reason=st.get("reason"))
        else:
            log_event(logger, logging.INFO, "security.tool.completed", "Güvenlik aracı tamamlandı.",
                      analysis_run_id=run_id, tool=tool, status=status, findings=st.get("findings"))
    by_severity: dict[str, int] = {}
    for c in candidates:
        sev = str(getattr(c, "severity", None) or "UNKNOWN")
        by_severity[sev] = by_severity.get(sev, 0) + 1
    log_event(logger, logging.INFO, "security.findings.recorded", "Güvenlik bulguları kaydedildi.",
              analysis_run_id=run_id, phase=phase, candidates=len(candidates), created=counts.get("created"),
              merged=counts.get("merged"), by_severity=dict(sorted(by_severity.items())),
              duration_ms=int((time.monotonic() - started) * 1000))


def static_scan(run_id: int) -> dict:
    """ANALYZING aşamasından sonra (üretimden bağımsız) çalışan statik tarama. Hata yükseltmez; durum döner."""
    from .ast_analysis import SourceError
    from .ast_analysis.source import read_project

    run = AnalysisRun.objects.select_related("project").get(pk=run_id)
    report = run.ast_results or {}
    tools: dict = {}
    candidates: list[Candidate] = []
    excepted: set[str] = set()
    started = time.monotonic()
    log_event(logger, logging.INFO, "security.scan.started", "Statik güvenlik analizi başladı.",
              analysis_run_id=run_id, phase="static", tools=["django_checklist", "ast_access", "bandit"])
    if report.get("status") in (None, "failed") or not report.get("settings"):
        tools["django_checklist"] = {"status": "NOT_AVAILABLE", "reason": "AST_NOT_AVAILABLE"}
        tools["ast_access"] = {"status": "NOT_AVAILABLE", "reason": "AST_NOT_AVAILABLE"}
    else:
        cl = checklist_candidates(report)
        endpoint_ids = {(e.path, e.http_method): e.pk for e in Endpoint.objects.filter(analysis_run=run)}
        ac = ast_candidates(report, endpoint_ids)
        tools["django_checklist"] = {"status": "OK", "findings": len(cl)}
        tools["ast_access"] = {"status": "OK", "findings": len(ac)}
        candidates += cl + ac
    try:
        tree = read_project(run.project)
        status, bc = run_bandit(tree, report.get("project_root") or "")
    except SourceError:
        status, bc = {"status": "TOOL_ERROR", "detail": "kaynak okunamadı"}, []
    except Exception as exc:  # noqa: BLE001
        _tool_exception(run_id, "bandit", exc)
        excepted.add("bandit")
        status, bc = {"status": "TOOL_ERROR", "detail": type(exc).__name__}, []
    tools["bandit"] = status
    correlate_secret_findings(candidates, bc)
    candidates += bc
    counts = persist_findings(run_id, candidates)
    _store_security_meta(run_id, tools=tools, static_scanned_at=timezone.now().isoformat(), static=counts)
    _log_scan_result(run_id, "static", tools, counts, candidates, started, excepted)
    return tools


def _store_security_meta(run_id: int, *, tools: dict | None = None, **changes) -> None:
    with transaction.atomic():
        run = AnalysisRun.objects.select_for_update().get(pk=run_id)
        meta = dict(run.processing_metadata or {})
        sec = dict(meta.get("security") or {})
        if tools:
            merged_tools = dict(sec.get("tools") or {})
            merged_tools.update(redact_data(tools))
            sec["tools"] = merged_tools
        sec.update(redact_data(changes))
        meta["security"] = sec
        run.processing_metadata = meta
        run.save(update_fields=["processing_metadata", "updated_at"])


# ------------------------------------------------------------------------------------------- yürütme sonrası

_CHECK_RX = re.compile(r"^\?:\s*\((security\.[WE]\d{3})\)\s*(.+)$")


def parse_check_deploy(lines: list[str]) -> list[tuple[str, str]]:
    """``manage.py check --deploy`` çıktısından (kimlik, mesaj) çiftleri; yalnızca ``security.W/E`` kimlikleri."""
    found, current = [], None
    for raw in lines:
        line = raw.strip()
        m = _CHECK_RX.match(line)
        if m:
            current = [m.group(1), m.group(2)]
            found.append(current)
        elif current is not None and line and not line.startswith(("System check", "WARNINGS", "ERRORS", "?:")):
            current[1] = (current[1] + " " + line)[:1500]
        else:
            current = None
    seen, out = set(), []
    for cid, msg in found:
        if cid not in seen:
            seen.add(cid)
            out.append((cid, msg))
    return out


#: check --deploy kimliği → aynı sorunun checklist anahtarı (çapraz kaynak birleştirme için).
_CHECK_TO_SETTING = {"security.W018": ("CONFIG", "DEBUG", "DEBUG_ENABLED", ""),
                     "security.W012": ("CONFIG", "SESSION_COOKIE_SECURE", "SESSION_COOKIE_SECURE_DISABLED", ""),
                     "security.W016": ("CONFIG", "CSRF_COOKIE_SECURE", "CSRF_COOKIE_SECURE_DISABLED", ""),
                     "security.W008": ("CONFIG", "SECURE_SSL_REDIRECT", "SECURE_SSL_REDIRECT_DISABLED", ""),
                     # W009 = zayıf/"django-insecure-" anahtar. Sabit kodlanmış olmakla aynı sorun değildir;
                     # SECRET_KEY_HARDCODED ile birleştirilirse checklist bulgusu yanlışlıkla VERIFIED olur.
                     "security.W009": ("CONFIG", "SECRET_KEY", "SECRET_KEY_WEAK", ""),
                     # Eksik güvenlik middleware'i: checklist MIDDLEWARE_MISSING ile aynı sorun (aynı anahtar).
                     "security.W001": ("CONFIG", "MIDDLEWARE", "MIDDLEWARE_MISSING", "SecurityMiddleware"),
                     "security.W002": ("CONFIG", "MIDDLEWARE", "MIDDLEWARE_MISSING", "XFrameOptionsMiddleware"),
                     "security.W003": ("CONFIG", "MIDDLEWARE", "MIDDLEWARE_MISSING", "CsrfViewMiddleware")}
_CHECK_SEVERITY = {"security.W018": "HIGH", "security.W009": "HIGH", "security.W004": "MEDIUM", "security.W008": "MEDIUM",
                   "security.W012": "MEDIUM", "security.W016": "MEDIUM", "security.W020": "MEDIUM"}


def check_deploy_candidates(pairs: list[tuple[str, str]]) -> list[Candidate]:
    out = []
    for cid, msg in pairs:
        key = _CHECK_TO_SETTING.get(cid, ("CHECK_DEPLOY", cid))
        out.append(Candidate(
            source="CHECK_DEPLOY", rule_id=cid, severity=_CHECK_SEVERITY.get(cid, "LOW"), classification="VERIFIED",
            title=f"check --deploy {cid}", description=msg, evidence=msg[:600], confidence="HIGH",
            owasp=owasp_for(cid), recommendation_key=key[2] if len(key) > 2 and key[2] in RECOMMENDATIONS
            else _CHECK_REC.get(cid, "CHECK_DEPLOY"), key=key, details={"check_id": cid}))
    return out


_RELATION_RX = re.compile(r"fixture ilişkisi: ([a-z_]+)")


def actor_relation(gt) -> str | None:
    """Senaryonun aktör–kaynak ilişkisi (ör. ``sahip_olmayan``).

    Öncelik üretim üst verisidir (F-033: planlayıcı ilişkisi her iki motor için kaydedilir; aksi hâlde LLM testlerinde
    ilişki bulunmadığından aynı senaryo BOLA yerine BFLA sınıflanıyordu). Üst veri yoksa (eski kayıtlar) kural
    tabanlı üreticinin (H3-04 codegen) test docstring'ine yazdığı fixture ilişkisi okunur.

    Yalnızca ilgili test fonksiyonunun docstring'i okunur (sunucunun ürettiği, saklanan kod; çalıştırılmaz). Bilgi
    yoksa ``None``: LLM üretimi testlerde bulunmayabilir; bu durumda rol tabanlı kural kullanılır."""
    meta = (getattr(gt, "generation_metadata", None) or {}).get("actor_relation")
    if meta:
        return meta
    code = gt.source_code or ""
    start = code.find(f"def {gt.test_name}(")
    if start < 0:
        return None
    m = re.search(r'"""(.*?)"""', code[start:start + 4000], re.S)
    found = _RELATION_RX.search(m.group(1)) if m else None
    return found.group(1) if found else None


def denied_roles_by_scenario(run: AnalysisRun) -> dict[str, frozenset]:
    """Senaryo kimliği → aynı gereksinimde referansın erişimi REDDETTİĞİ (401/403/404) kanonik roller (H10-07 / B5)."""
    from core.generation.project_reference import _scenario_id, access_rules, canonical_role
    out: dict[str, frozenset] = {}
    for rule in access_rules(run.requirements_snapshot if isinstance(run.requirements_snapshot, list) else []):
        roles = (rule.get("specification") or {}).get("expected_status_by_role") or {}
        if not isinstance(roles, dict):
            continue
        denied = frozenset(r for r in (canonical_role(k) for k, v in roles.items() if v in (401, 403, 404)) if r)
        code = str(rule.get("requirement_code", ""))
        for label in roles:
            out[_scenario_id(code, canonical_role(label) or label)] = denied
    return out


def allowed_roles_by_scenario(run: AnalysisRun) -> dict[str, frozenset]:
    """Senaryo kimliği → referansın 2xx erişim verdiği kanonik roller (``requirements_snapshot``'tan).

    Senaryo kimliği üretimle aynı kuralla kurulur (``project_reference._scenario_id``). Anlık görüntüde ACCESS_RULE
    yoksa (ör. eski kayıtlar, kontrollü örnek uygulama yolu) boş sözlük döner."""
    from core.generation.project_reference import _scenario_id, access_rules, canonical_role
    out: dict[str, frozenset] = {}
    for rule in access_rules(run.requirements_snapshot if isinstance(run.requirements_snapshot, list) else []):
        roles = (rule.get("specification") or {}).get("expected_status_by_role") or {}
        if not isinstance(roles, dict):
            continue
        allowed = frozenset(r for r in (canonical_role(k) for k, v in roles.items()
                                        if isinstance(v, int) and 200 <= v < 300) if r)
        code = str(rule.get("requirement_code", ""))
        for label in roles:
            out[_scenario_id(code, canonical_role(label) or label)] = allowed
    return out


def access_violation_rule(role: str, expected: int, relation: str | None,
                          allowed: frozenset | None, denied: frozenset | None = None) -> tuple[str, str]:
    """Kimliği doğrulanmış aktörün yetkisiz 2xx erişiminin OWASP API 2023 türü: (kural, dayanak).

    H10-03 / G-11: önceki kural sahibi olmayan kullanıcıyı (ve ``owner`` rolünü) her zaman BOLA sayıyordu; yalnızca
    yöneticiye açık bir işlevde bu yanlış kategoridir. Tür bağımsız referansın rol tablosundan belirlenir
    (deney puanlayıcısının ``reference_roles`` etiketlemesiyle aynı tanım):

    * Kaynağın sahibi olan aktör kendi nesnesinde yetkisiz işlem yaptıysa nesne düzeyi değil işlev düzeyidir → BFLA.
    * Kural erişimi kaynağın sahibine veriyorsa erişim nesne sahipliğine bağlıdır → BOLA.
    * Kural erişimi yalnızca yöneticiye veriyorsa rol/işlev düzeyidir → BFLA.
    * Referans bilgisi yoksa önceki kural korunur (404 beklentisi veya sahip olmayan ilişki → BOLA)."""
    from core.generation.project_reference import canonical_role
    if canonical_role(role) == "owner" or relation == "kaynak_sahibi":
        return "AUTHZ_FUNCTION_ACCESS", "actor_owns_resource"
    if allowed:
        if "owner" in allowed:
            return "AUTHZ_OBJECT_ACCESS", "reference_roles"
        if "admin" in allowed:
            return "AUTHZ_FUNCTION_ACCESS", "reference_roles"
    # H10-07 / B5: referans kaynağın SAHİBİNE de erişimi reddediyorsa yetki nesne sahipliğine bağlı değildir; sahip
    # olmayan kullanıcının başarılı erişimi işlev düzeyi (BFLA) ihlalidir (ör. "yalnızca yönetici onaylar; sahip dahil
    # diğerleri 403" — referans izinli rolü yazmasa bile).
    if denied and "owner" in denied:
        return "AUTHZ_FUNCTION_ACCESS", "reference_roles"
    if expected == 404 or "owner" in role or "other" in role or relation == "sahip_olmayan":
        return "AUTHZ_OBJECT_ACCESS", "fallback"
    return "AUTHZ_FUNCTION_ACCESS", "fallback"


def behavioural_candidates(run: AnalysisRun, attempt: int) -> list[Candidate]:
    """Güvenlik testi 401/403/404 beklerken gerçek yürütmede 2xx gözlendiyse **VERIFIED** bulgu.

    Yalnızca bu denemede FAIL olan, doğrulanmış (VALID) ve ``is_security_test`` testleri kullanılır. Gözlenen
    durum H3-04 test mesajından veya pytest assert yeniden yazımından okunur (``observed_from_failure``); kanıt
    yoksa bulgu üretilmez."""
    out = []
    allowed_by_scenario = denied_by_scenario = None  # yalnızca gerektiğinde (ilk yetkilendirme bulgusunda) kurulur
    rows = (TestExecution.objects.select_related("generated_test")
            .filter(generated_test__analysis_run=run, attempt_number=attempt, status=TestExecution.Status.FAIL,
                    generated_test__is_security_test=True))
    for ex in rows:
        gt = ex.generated_test
        parsed = observed_from_failure(ex.error_summary or "", gt.expected_status)
        if parsed is None:
            continue
        expected, observed = parsed
        role = (gt.role or "").lower()
        method = (gt.generation_metadata or {}).get("http_method") or ""
        # F-030: Django oturum görünümünde anonim GET/HEAD için giriş yönlendirmesi de bir erişim reddidir.
        redirect_denial = login_redirect_denial(expected, role, method)
        if (expected not in (401, 403, 404) and not redirect_denial) or not (200 <= observed < 300):
            continue
        if ex.observed_status != observed:
            ex.observed_status = observed
            ex.save(update_fields=["observed_status"])
        relation = actor_relation(gt)
        if expected == 401 or redirect_denial or role in ("anonymous", "anon", "unauthenticated"):
            rule, basis = "AUTHN_MISSING", "anonymous"
        else:
            if allowed_by_scenario is None:
                allowed_by_scenario = allowed_roles_by_scenario(run)
                denied_by_scenario = denied_roles_by_scenario(run)
            rule, basis = access_violation_rule(role, expected, relation,
                                                allowed_by_scenario.get(gt.requirement_code or ""),
                                                denied_by_scenario.get(gt.requirement_code or ""))
        out.append(Candidate(
            source="AUTH_TEST", rule_id=rule, severity="HIGH", classification="VERIFIED",
            title=f"{_TITLES[rule]} ({method} {gt.requirement_code or gt.test_name})",
            description=f"Gereksinim {gt.requirement_code or '-'} ({gt.role or 'rol yok'}) için {expected} beklendi; "
                        f"izole yürütmede {observed} gözlendi.",
            evidence=f"expected={expected} observed={observed} test={gt.test_module}::{gt.test_name}",
            confidence="HIGH", owasp=owasp_for(rule), recommendation_key=rule, endpoint_id=gt.endpoint_id,
            test_execution_id=ex.pk, key=("ACCESS_BEHAVIOUR", gt.endpoint_id or gt.test_module, method, rule, gt.role),
            details={"requirement_code": gt.requirement_code or None, "expected_status": expected,
                     "observed_status": observed, "actor_relation": relation, "classification_basis": basis}))
    return out


def post_execution_scan(run_id: int, *, attempt: int, runner, workspace, events_trusted: bool = True) -> dict:
    """SCANNING aşaması: sandbox'ta ``check --deploy`` + davranışsal bulgular. Hata yükseltmez; durum döner.

    ``events_trusted=False``: sonuç olay akışında kurcalama şüphesi var (bkz. core/sandbox/protocol.py). Bu
    durumda davranışsal adaylar VERIFIED değil POSSIBLE kaydedilir; hedef kodun bildirdiği sonuç tek başına
    doğrulama kanıtı sayılmaz."""
    tools: dict = {}
    candidates: list[Candidate] = []
    excepted: set[str] = set()
    started = time.monotonic()
    log_event(logger, logging.INFO, "security.scan.started", "Dinamik güvenlik analizi başladı.",
              analysis_run_id=run_id, phase="dynamic", attempt=attempt, tools=["check_deploy", "behavioural"])
    try:
        code, lines, evidence = runner.run_command(
            run_id=run_id, workspace_root=str(workspace.root), settings_module=workspace.settings_module,
            command=["/sandbox/work/project/manage.py", "check", "--deploy", "--no-color"], timeout_s=90)
        pairs = parse_check_deploy(lines)
        # check --deploy uyarı bulunca 0, hata (security.E) veya sistem hatası bulunca 1 döner.
        ok = code in (0, 1) and (pairs or any("System check identified" in ln for ln in lines))
        tools["check_deploy"] = {"status": "OK" if ok else "TOOL_ERROR", "exit_code": code, "findings": len(pairs),
                                 "executor": evidence.get("executor")}
        if not ok:
            tools["check_deploy"]["output_tail"] = [redact(ln)[:200] for ln in lines[-5:]]
        else:
            candidates += check_deploy_candidates(pairs)
    except Exception as exc:  # noqa: BLE001
        _tool_exception(run_id, "check_deploy", exc)
        excepted.add("check_deploy")
        tools["check_deploy"] = {"status": "TOOL_ERROR", "detail": type(exc).__name__}
    try:
        run = AnalysisRun.objects.get(pk=run_id)
        bc = behavioural_candidates(run, attempt)
        if not events_trusted:
            for c in bc:
                c.classification = "POSSIBLE"
                c.details = {**c.details, "downgraded": "EVENT_INTEGRITY_SUSPECT"}
        tools["behavioural"] = {"status": "OK" if events_trusted else "DEGRADED", "findings": len(bc),
                                "events_trusted": events_trusted}
        candidates += bc
    except Exception as exc:  # noqa: BLE001
        _tool_exception(run_id, "behavioural", exc)
        excepted.add("behavioural")
        tools["behavioural"] = {"status": "TOOL_ERROR", "detail": type(exc).__name__}
    counts = persist_findings(run_id, candidates)
    _store_security_meta(run_id, tools=tools, dynamic=counts, dynamic_scanned_at=timezone.now().isoformat())
    _log_scan_result(run_id, "dynamic", tools, counts, candidates, started, excepted)
    return {}
