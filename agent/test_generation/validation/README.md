# Pytest Doğrulama ve Sınırlı Düzeltme Modülü — H6-04 / Issue #48

AI tarafından üretilen Python/Pytest kodunu, **gerçek test yürütmesine (izole Docker sandbox, ileride)
aktarılmadan önce** statik olarak doğrular ve yalnızca belirli teknik biçim hataları için **en fazla bir**
deterministik düzeltme uygular.

## Ne yapar / ne yapmaz

- ✅ `ast.parse` ile sözdizim doğrulaması (hedef proje **import edilmez/çalıştırılmaz**).
- ✅ Temel Pytest yapı kontrolü (`test_` fonksiyonu veya `Test*` sınıfında `test_` metodu).
- ✅ Bağımsız referans gereksinim JSON'uyla uyum: `endpoint`, `method` (GET/POST/PUT/PATCH/DELETE),
  rol ve `expected_status_by_role` — testin AST'inden çıkarılan HTTP çağrısı ve asserted durum koduyla
  karşılaştırılır. Yalnızca **açık çelişkide** uyumsuz; kesinleşmeyen durum `PARTIAL` (otomatik başarılı
  sayılmaz).
- ✅ İzin verilen teknik biçim hataları için **≤1** deterministik düzeltme (Markdown çitleri, kod öncesi
  düz metin; F-024: sabit eşlemedeki eksik importlar — `pytest`, `json`, `User`, `get_user_model`, `reverse`,
  `APIClient`, `status`, `HTTPStatus`). İkinci düzeltme yapılmaz.
- ✅ F-024 tanımsız ad denetimi (`UNDEFINED_NAME`, engelleyici): modülün hiçbir yerinde bağlanmayan, yerleşik
  olmayan okunan ad. Akışa duyarsız ve tutucudur; eşlemede olmayan ad düzeltilmez. DB'de `INVALID_SYNTAX`'a eşlenir.
- ❌ Pytest **çalıştırmaz / import etmez / `--collect-only` yapmaz** (o Docker aşamasının işi).
- ❌ **LLM çağırmaz.** ❌ **Veritabanına yazmaz** (sonuç bellek içi nesnedir).
- ❌ Düzeltme; iş mantığını, assert'leri, durum kodunu, rol/güvenlik beklentisini, referans JSON'u veya
  ground truth'u **değiştirmez** (yalnızca üretilen test kodunun biçimi).

## Kullanım

```python
from agent.test_generation.validation.service import validate_generated_test

reference = {
    "requirement_code": "REQ-ART-LIST",
    "category": "ACCESS_RULE",
    "specification": {
        "endpoint": "/api/articles/",
        "method": "GET",
        "expected_status_by_role": {"anonymous": 401, "user": 200},
    },
}

result = validate_generated_test(generated_code, reference)   # reference isteğe bağlı
if result.execution_ready:
    ...  # yürütme aşamasına aktarılabilir
result.to_metadata()   # #47 (H6-03) kaydına eşlenebilir güvenli özet
```

## Sonuç sözleşmesi (`ValidationResult`)

| Alan | Açıklama |
|---|---|
| `outcome` | `VALID` / `INVALID` / `REPAIRED` / `UNVERIFIABLE` |
| `execution_ready` | Yürütmeye uygun mu (engelleyici hata yoksa `True`) |
| `reason` | Kararın gerekçesi |
| `issues` | `ValidationIssue(type, message, location)` listesi |
| `first_pass_outcome` | Düzeltme öncesi sonuç |
| `repair_applied` / `repair_count` / `repair_reason` / `repaired_code` | Düzeltme kaydı (en fazla 1) |
| `reference_alignment` | endpoint/method eşleşmesi + `status_consistency` (`certain`/`partial`/`mismatch`) |
| `unverifiable_conditions` | Statik kesinleşmeyen koşullar (otomatik başarılı sayılmaz) |

**Sonuç anlamları:** `VALID` kontrollerden geçti + referans uyumu kesin (ya da referans yok); `REPAIRED`
teknik biçim hatası bir kez düzeltilip geçti; `UNVERIFIABLE` engelleyici hata yok ama referans uyumu
statik kesinleşmedi (yürütme bunu belirler); `INVALID` engelleyici hata (yürütmeye aktarılmaz).

## Entegrasyon

- **#45 (H6-01):** `validate_generated_test(...)` çağrılır; doğrulama/düzeltme #45'te yeniden geliştirilmez.
- **#47 (H6-03):** `result.to_metadata()` → `GeneratedTest.validation_status` / `validation_errors` /
  `repair_count` / `generation_metadata` alanlarına eşlenir (eşleme #45/#47'de; modül DB'ye yazmaz).

## Testler

```bash
# Depo kökünden (backend sanal ortamının pytest'i ile):
cd agent/test_generation/validation
../../../backend/bvenv/Scripts/python.exe -m pytest -q
```

Senaryolar: geçerli kod; boş/sözdizim hatası; eksik test fonksiyonu; referans uyumsuzluğu (5 HTTP metodu);
başarılı düzeltme; düzeltilemeyen hata; ikinci düzeltmenin engellenmesi; referans `PARTIAL` → `UNVERIFIABLE`;
**gerçek üretilmiş test dosyaları** (`experiments/h3_05_llm_baseline`, `experiments/h3_04_rule_based_baseline`).

## Bilinen sınırlılıklar

- Gerçek yürütme/coverage/güvenlik taraması yoktur (statik kapı).
- Referans uyumu sezgiseldir; `reverse()`/değişkenle kurulan URL veya dinamik durum kodu `PARTIAL`
  işaretlenir, kesin uyumsuz sayılmaz.

## Örnek giriş-çıkış

Gerçek çalıştırmadan üretilmiş örnek kayıtlar: [`examples/sample_results.json`](examples/sample_results.json)
(betik: [`examples/generate_samples.py`](examples/generate_samples.py)).
