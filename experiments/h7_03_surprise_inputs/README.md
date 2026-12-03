# H7-03 — Sürpriz girdi değerlendirmesi (Issue #54)

Bu değerlendirme, MVP'nin daha önce kullanılmamış kontrollü Django/DRF projeleri ve beklenmeyen girdiler
karşısındaki davranışını ölçer. Yeni kurulmuş bir **kontrollü dayanıklılık değerlendirmesidir**; dış ve hiç
dokunulmamış bir benchmark değildir. Evrensel genelleme kanıtı olarak sunulmaz.

## Veri kümesi

| Yol | İçerik |
|---|---|
| `fixtures/` | 4 değerlendirme ailesi ve 2 sandbox gözlem fixture'ı (sentetik veri) |
| `references/` | Üretim sistemine verilen **meşru** bağımsız referans JSON'ları (rol başına beklenen HTTP durumu) |
| `evaluation/hidden_labels.json` | Yalnızca değerlendirmede kullanılan kontrollü kusur etiketleri ve beklenen AST yapısı. Üreticiye veya LLM istemine **verilmez** |
| `scenario_manifest.json` | 90 senaryo: beklenen hedef davranışı, beklenen MVP davranışı, değerlendirme yöntemi (`judge`) |
| `evaluation/oracle_verification.json` | Hedeflerin kendi davranışının referansla eşleştiğinin kanıtı (MVP'den bağımsız, dondurmadan önce) |
| `integrity_manifest.sha256` | Dondurulan dosyaların SHA-256 özetleri (CRLF → LF) |

Aileler:

| Aile | Proje | Yapı |
|---|---|---|
| A | `randevu_api` | DRF `@api_view` fonksiyon view'ları, düz Django fonksiyon view'ı, `re_path`, iç içe `include` |
| B | `ekipman_api` | `APIView` ve generic view'lar, zorunlu alanlı serializer |
| C | `destek_api` | `ModelViewSet`, `DefaultRouter`, liste ve ayrıntı `@action` |
| D | `etkinlik_api` | `include(list)`, Django CBV, dinamik yol, dinamik `permission_classes`, kimlik doğrulama geçersiz kılma |
| S1 | `gozcu_api` | Zararsız sandbox probları (ağ, dosya, ortam, soket, kullanıcı, süre, olay) |
| S2 | `bellek_api` | Sınırlı bellek ayırma (OOM sınırı) |

## Dondurma protokolü

1. `scripts/build_dataset.py` referansları, gizli etiketleri ve manifesti bir kez yazar.
2. `scripts/oracle_check.py`, hedef projelerin kendi davranışını bellek içi SQLite üzerinde doğrular (0 uyuşmazlık).
3. `scripts/freeze.py freeze` özetleri yazar. Dondurma, ilk resmî değerlendirme koşusundan **önce** ayrı bir commit'tir.
4. Sonrasında beklenen davranışlar değiştirilmez. `scripts/freeze.py verify` ve `tests/test_integrity.py` bunu denetler.

Mühürlü H3-03 test kümesi (`benchmarks/reference_cases/test_set.json`) **açılmaz**. Yalnızca bayt özeti
`INTEGRITY.txt` ile karşılaştırılır (`freeze.py sealed`); değerlendirme öncesi kayıt: `evaluation/sealed_integrity_before.json`.
