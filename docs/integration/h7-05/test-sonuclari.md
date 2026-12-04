# H7-05 Test Sonuçları (Issue #56)

Tüm sonuçlar GitHub Actions üzerinde, PR #113 dalında üretildi. Yerelde Docker/PostgreSQL/Redis/Ollama kurulmadı.

## 1. Son yeşil tur

| İş akışı | Commit | Çalıştırma | Sonuç |
|---|---|---|---|
| mvp-integration | `e3f1029` | [47307622153](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47307622153) | başarılı |
| h7-01-real-llm (gerçek Ollama) | `e3f1029` | [47307622119](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47307622119) | başarılı |
| h3-04-rule-based | `e3f1029` | [47307622195](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47307622195) | başarılı |
| h7-03-surprise-evaluation (deterministik + llm) | `cec3124`¹ | [47303947131](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47303947131) | başarılı; 83/89 |

¹ `cec3124` → `e3f1029` arasında yalnızca E2E betiğindeki bir kanıt alanı değişti; ürün kodu aynıdır.

| Paket | Sonuç |
|---|---|
| Backend pytest (PostgreSQL) | **1075 geçti**, 0 başarısız, 12 atlandı |
| Frontend Vitest | 40/40 test dosyası geçti; typecheck ve production build başarılı |
| Gerçek Docker izolasyon testleri | 6/6 geçti (atlama kabul edilmez) |
| H7-02 gerçek Docker sandbox E2E | 13 PASS / 0 FAIL (H702D-10 demo v2 dahil) |
| H7-02 sandbox kapalı E2E | 8 PASS / 0 FAIL |
| H7-01 E2E (JWT-RACE dahil) | 21 PASS / 0 FAIL |
| H5-03 E2E | 30 PASS / 0 FAIL |
| H6-02 betiği (değiştirilmeden) | 12/12 PASS |
| H6-06 betiği | 15/16 PASS; E-12 kasıtlı davranış değişikliği (D01), yeni davranış doğrulandı |
| H6-07 betiği | 12/13 PASS; A-10 kasıtlı davranış değişikliği (D01), yeni davranış doğrulandı |
| Gerçek Ollama E2E (`qwen2.5-coder:1.5b`) | 22 PASS / 0 FAIL |
| Yetim sandbox container'ı | 0 |
| Kanıtta sır taraması | temiz |

Kanıt kopyaları: [evidence/ci/](evidence/ci/).

## 2. Ara turlarda görülen başarısızlıklar (açıkça raporlanır)

| Tur | Başarısızlık | Neden | Çözüm |
|---|---|---|---|
| `4f739ea` | Backend 11 test | 7'si eski (hatalı) davranışı sabitleyen H5/H6/Hafta 6 testleri; 3'ü yeni regresyon testlerimdeki kusurlar; 1'i D07 eşleme hatası (Hafta 6 kuralı) | Testler gerekçeleriyle güncellendi (güvenlik amacı korunarak); kod hatası düzeltildi |
| `4f739ea` | h3-04: H3-04 donmuş örnek EX-13 (yerel) | Django view desteği koşulsuzdu | Yalnızca AST özetlerinde açık |
| `4f739ea` | Gerçek Ollama E2E: LLM-OLLAMA | D08 sonrası ilk test kural tabanlı olabiliyor; E2E ilk testi LLM sanıyordu | E2E, motor filtresiyle LLM testini seçer |
| `d9ec63d` | H7-03 r1: sahte VERIFIED bulgu (RDV-03/04-USER) | Modelsiz uçta aktör tahmini | R1-a düzeltmesi + regresyon testi |
| `cec3124` | E2E MVP-15 (`leaked is not defined`) | Benim E2E düzenlememde kalan değişken | `e3f1029` |

## 3. Demo verisi v2 (H702D-10) — gerçek sonuç dağılımı

5 PASS, 9 FAIL, 1 ERROR; **fixture kurulum hatası 0** (H5-06 sürümünde 15/15 ERROR). Davranışsal bulgu 0.
Bu doğru bir sonuçtur, çünkü hiçbir FAIL erişim atlatma değildir:

| Vakalar | Beklenen | Gözlenen | Açıklama |
|---|---|---|---|
| DELETE/PATCH/PUT `user` | 403 | 404 | Hedef `get_queryset` sahibine göre filtreliyor; başkasının nesnesi gizleniyor (ret, ama farklı kod) |
| DELETE/PATCH `admin` | 204/200 | 404 | Aynı filtre yöneticiyi de dışlıyor (hedef ↔ referans uyuşmazlığı) |
| Anonim yazma | 401 | 403 | DRF kimlik doğrulama başlığı yapılandırması (ret, farklı kod) |
| LIST anonim | 401 | ERROR (`TypeError`) | Hedefte gerçek kusur: anonim kullanıcıyla `filter(owner=...)` |

Hedef proje değiştirilmedi; bu farklar demo projesinin kendi davranışıdır.

## 4. Mühürlü veri kümesi bütünlüğü

| Zaman | Sonuç | Kanıt |
|---|---|---|
| H7-05 öncesi (yerel) | ok | [evidence/sealed_integrity_before.json](evidence/sealed_integrity_before.json) |
| H7-03 yeniden ölçüm (CI, iki iş) | ok | [evidence/h703-post/](evidence/h703-post/) `sealed_integrity_ci_*.json` |
| H7-05 sonrası (yerel) | ok | [evidence/sealed_integrity_after.json](evidence/sealed_integrity_after.json) |

Dosyalar açılmadı; yalnızca hash ile denetlendi.
