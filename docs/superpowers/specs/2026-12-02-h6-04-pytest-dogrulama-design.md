# H6-04 — Üretilen Pytest Kodlarının Doğrulanması ve Sınırlı Düzeltme Modülü (Tasarım)

**Issue:** #48 (H6-04) · **Sahip:** Merve · **Tarih:** 2026-12-02 · **Boyut:** Orta modül (kısa tasarım)

## Amaç ve neden

AI tarafından üretilen Python/Pytest kodu, gerçek test yürütmesine (izole Docker sandbox, ileride)
aktarılmadan önce **statik bir doğrulama kapısından** geçsin. Amaç: geçersiz/hatalı üretilen kodun
yürütmeye sızmasını önlemek ve yalnızca belirli **teknik** üretim hataları için **en fazla bir**
kontrollü düzeltme uygulayarak kurtarılabilir çıktıları kurtarmak. Bu modül #45 (H6-01) ortak test
üretimi servisinin çağıracağı, yeniden kullanılabilir bir bileşendir; aynı doğrulama/düzeltme mantığı
#45'te yeniden geliştirilmez.

## Hedefler

- `ast.parse()` ile **sözdizim doğrulaması** (hedef proje kodu import edilmez/çalıştırılmaz).
- **Temel Pytest yapı kontrolü**: `test_` isimlendirmesi, en az bir test fonksiyonu/sınıfı,
  temel fixture kullanımı, beklenen test modülü yapısı.
- **Bağımsız referans gereksinim JSON'uyla uyum**: `specification.endpoint`, `specification.method`
  (GET/POST/PUT/PATCH/DELETE), rol ve `expected_status_by_role` beklenen durum kodu — testin AST'inden
  çıkarılan HTTP çağrısı ve asserted durum kodu ile karşılaştırılır.
- **Kesin doğrulanabilen** koşulları **kısmen/çalışma zamanında** doğrulanabilenlerden ayırmak;
  doğrulanamayanı otomatik "başarılı" saymamak.
- Geçersiz üretimleri sınıflandırmak (sözdizim hatası, eksik test fonksiyonu, bozuk çıktı formatı,
  temel yapısal hata); hata türü/konumu/gerekçesini yapılandırılmış kaydetmek.
- İzin verilen teknik hatalar için **≤1 deterministik düzeltme**; düzeltme sonrası kontrolleri tekrar
  çalıştırmak; **ikinci düzeltmeyi engellemek**.
- Ortak bir **doğrulama sonuç sözleşmesi** (`VALID / INVALID / REPAIRED / UNVERIFIABLE`) +
  yürütmeye-uygunluk kararı (gerekçeli) üretmek; metadata'yı #47 (H6-03) kayıt yapısına eşlenebilir
  biçimde döndürmek.

## Hedef-dışı (non-goals) ve anti-hedefler

- **Pytest yürütmez / import etmez / `--collect-only` yapmaz.** Gerçek çalıştırma Docker sandbox
  aşamasının işidir. Statik doğrulamadan geçmek "çalışır/güvenli" anlamına gelmez.
- **LLM çağırmaz.** Modül saf-statiktir; LLM'li yeniden üretim #45'in fallback/retry kapsamıdır.
- **Veritabanına yazmaz.** Django modeline (Reyyan'ın H4-01/#47 alanı) dokunmaz; bellek içi zengin
  sonuç nesnesi döndürür, DB'ye eşleme #45/#47'nin işidir.
- **Anti-hedef:** düzeltme adımının iş mantığını, beklenen HTTP durum kodunu, rol/güvenlik beklentisini,
  hedef Django projesini, referans JSON'u veya ground truth'u değiştirmesi. Bunlardan biri olursa iş
  başarısızdır (teknik olarak çalışsa bile).

## Kısıtlar

- Girdiler **değiştirilemez**: hedef proje kaynağı, referans gereksinim JSON'u, ground truth. Düzeltme
  yalnızca **üretilen test kodunu** değiştirebilir.
- Yalnızca `agent/test_generation/` içindeki mevcut saf-Python mimariyle uyumlu; Django bağımlılığı yok.
- Repo'ya sır (API anahtarı vb.) yazılmaz; sonuç/hata kayıtlarında hassas bilgi tutulmaz.
- Tekrarlanabilir: deterministik düzeltme, sabit sonuç.

## Değerlendirilen yaklaşımlar (ve seçimler)

**Konum/biçim** — *Seçilen:* yeni saf-Python paketi `agent/test_generation/validation/`. Mevcut
jeneratör bileşenleri de burada; backend onları çağırıyor, test kolay. *Elenen:* `backend/core/` içinde
Django servisi — mevcut mimariye ters, birim testini Django'ya bağlar.

**Düzeltme mekanizması** — *Seçilen (A):* **deterministik/kural tabanlı** düzeltme. Yalnızca güvenli
teknik düzeltmeler (markdown ``` çitlerini/düz metni ayıkla, açık bir eksik `import pytest`, apaçık
önemsiz biçim düzeltmesi). Tekrarlanabilir, anlamı değiştiremez, LLM gerektirmez. *Elenen (B):* LLM
destekli düzeltme — semantiği kaydırma riski + LLM bağımlılığı; #48'in statik ruhuna aykırı.

**Referans uyumu derinliği** — *Seçilen (A):* **AST tabanlı sezgisel** eşleme — testteki HTTP çağrısını
(`client.post(...)`) ve asserted durum kodunu (`response.status_code == 403`) AST'ten çıkar, referansla
karşılaştır; yalnızca **açık çelişkide** "kesin uyumsuz", aksi halde "kısmen doğrulanabilir". *Elenen (B):*
katı/tam eşleme — kırılgan, çok yanlış-pozitif.

## Modül yapısı (builder'a bırakılan ayrıntı sınırlı)

```
agent/test_generation/validation/
  __init__.py
  contracts.py     # ValidationOutcome, ExecReadiness, ValidationIssue, ReferenceAlignment, ValidationResult
  syntax.py        # ast.parse sözdizim kontrolü (mevcut fikir yeniden kullanılır)
  structure.py     # test_ isimlendirme, test fonksiyonu/sınıfı, temel fixture, modül yapısı
  reference.py     # referans gereksinim uyumu (endpoint/method/status/role) — AST sezgisel
  repair.py        # ≤1 deterministik teknik düzeltme
  service.py       # genel giriş: validate_generated_test(code, reference, options) -> ValidationResult
  README.md
  tests/           # senaryo başına birim testleri
```

**Sonuç sözleşmesi (`ValidationResult`) alanları:** `outcome` (VALID/INVALID/REPAIRED/UNVERIFIABLE),
`execution_ready` (bool) + `reason`, `issues` (tür/konum/gerekçe listesi), `first_pass_outcome`
(düzeltme öncesi), `repair_applied` (bool), `repair_count` (0/1), `repair_reason`, `repaired_code`,
`reference_alignment` (endpoint/method eşleşmesi + status tutarlılığı: `certain|partial|mismatch`),
`unverifiable_conditions` (statik kesinleşmeyen, otomatik başarılı sayılmayan koşullar).

**Akış (`service.validate_generated_test`):** sözdizim → yapı → referans uyumu doğrula → yalnızca
*izin verilen teknik hata* varsa `repair` ile **bir kez** düzelt → kontrolleri tekrar çalıştır →
`outcome`/`execution_ready` sonlandır. İkinci düzeltme denemesi engellenir.

## Test planı (gerçek testlerle doğrulama — sonuç uydurulmaz)

Birim testleri (issue senaryoları): geçerli kod; sözdizim hatası; eksik test yapısı; referans uyumsuzluğu
(5 HTTP metodunun her biri için en az bir örnek); başarılı düzeltme; başarısız düzeltme; **ikinci düzeltme
girişiminin engellenmesi**; statik-doğrulanamayan koşulun otomatik başarılı sayılmaması. Mevcut üretilmiş
örnek kodlardan (ör. `experiments/h3_05_llm_baseline/generated_tests/`) gerçek girdi kullanılır.
Çalıştırma: `agent/test_generation/validation/` içinde `pytest`; tüm testler yeşil olmadan "çalışıyor" denmez.

## Entegrasyon sözleşmesi (sonraki issue'lara)

- **#45 (H6-01):** `service.validate_generated_test(...)` çağrılır; sonuç nesnesi üretim akışına bağlanır
  (doğrulama + ≤1 düzeltme #45'te yeniden yazılmaz).
- **#47 (H6-03, Reyyan):** `ValidationResult` alanları `GeneratedTest.validation_status`,
  `validation_errors`, `repair_count`, `generation_metadata` alanlarına eşlenebilir — eşleme #45/#47'de.
  Modül DB'ye yazmaz, Reyyan'ın modeline dokunmaz.

## Kapsam dışı / bilinen sınırlılıklar

- Gerçek yürütme, coverage, güvenlik taraması yoktur (statik kapı).
- Referans uyumu sezgiseldir; dinamik kurulan URL/değişken durum kodları "kısmen/doğrulanamaz" işaretlenir.
