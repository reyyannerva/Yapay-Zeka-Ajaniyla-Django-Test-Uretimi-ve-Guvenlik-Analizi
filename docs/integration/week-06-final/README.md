# Hafta 6 nihai denetimi — yönetici özeti, testler, demo ve Hafta 7 devri

**Kısa özet (eğitmen için).** Hafta 6'nın yedi issue'su (#45, #46, #47, #48, #49, #50, #76) özgün metinleriyle
madde madde yeniden denetlendi: 136 görevden 120'si gerçek kanıtla, 12'si kontrollü testle doğrulandı; 3'ü kısmi
(Gemini/Ollama başarılı çağrı ve gerçek kota/timeout örneği yok), 1'i Hafta 7 kapsamı (gerçek yürütme sonuç
alanlarını dolduran motor). 90 kabul kriterinden 81'i gerçek, 7'si kontrollü testle doğrulandı, 2'si kısmi.
Denetimde üç gerçek sözleşme hatası (P2) düzeltildi ve **103 benzersiz senaryo** hedefi gerçek üretim ve gerçek
pytest yürütmesi kanıtıyla tamamlandı: yeni 48 senaryoda kural tabanlı üretici 48/48 çalıştırılabilir test üretti,
bilinen kusurlarda F1 **0.909** (P 1.000, R 0.833); Groq LLM ve hibrit 8 senaryoluk alt kümede F1 1.000.
Ürün backend'i hâlâ test **yürütmez**; üretilen testler `GENERATED` durumundadır, `COMPLETED`/`PASS` gösterilmez.

| Belge | İçerik |
|---|---|
| [issue-matrisi.md](issue-matrisi.md) | 7 issue × 226 madde: durum + kanıt |
| [denetim-ve-senaryolar.md](denetim-ve-senaryolar.md) | Bileşen denetimi, hata triyajı (kök neden → düzeltme → test), teknik borç, 103 senaryo envanteri, metrikler, bilimsel değerlendirme ve sınırlılıklar |
| `experiments/h6_final_scenario_expansion/` | Katman C verisi, kehanet, dondurma, üretilmiş testler, gerçek yürütme kanıtı |
| `experiments/h6_05_error_analysis/reports/degerlendirme-raporu.md` §8–§9 | H6-05 düzeltme notu (38 → 20 → 15) ve genişleme sonuçları |

## Nihai regresyon (tek kapsamlı koşu, 2026-12-02)

| Kontrol | Komut | Sonuç |
|---|---|---|
| Backend | `cd backend && python -m pytest -q -p no:cacheprovider` | **889 passed, 3 skipped** (880 + 9 yeni; atlananlar: süreçte `GROQ_API_KEY` yok, canlı LLM testleri) |
| Paketler (değişmedi) | `python -m pytest -q agent/test_generation/rule_based/tests` · `…/llm/tests …/validation/tests` | 132 · 61 |
| Deney testleri | `python -m pytest -q experiments/h5_05_hybrid_experiment/tests experiments/h6_final_scenario_expansion/tests` | 51 (44 + 7 yeni) |
| Django | `manage.py check` · `makemigrations --check --dry-run` · `spectacular --validate --fail-on-warn` | 0 sorun · değişiklik yok · geçerli |
| Frontend | `npx vitest run` · `npx tsc -b` · `npm run build` | 261/261 · 0 hata · başarılı |
| E2E | `bash e2e/h5-03/run.sh` | **30/30**, konsol sorunu 0 |
| H6-02 provası (gerçek Groq) | `python docs/integration/h6-02/scripts/real_integration.py --groq` | **14/14** (R-06: demo + referans → 15 test) |
| H6-07 provası | `python docs/integration/h6-07/scripts/real_integration.py` | **13/13** (A-10: demo referansıyla `FIXTURE_DATA_MISSING`) |
| H6-06 provası (gerçek Groq) | `python docs/integration/h6-06/scripts/real_integration.py --groq` | **16/16** (E-12: referanssız proje API'de 400, kayıt yok) |
| Katman C | `python -m experiments.h6_final_scenario_expansion.run {verify,evaluate}` | dondurma OK; 48 + 8 + 8 gerçek yürütme |
| PostgreSQL / Redis / Celery | provalar | gerçek PostgreSQL 16, Redis, Celery worker |
| Gizli değer taraması | diff + yeni dosyalar (anahtar/JWT/özel anahtar/parola desenleri) | bulgu yok |

Hiçbir test silinmedi, atlanmadı, `xfail` yapılmadı veya zayıflatılmadı. Beklentisi değişen 5 test (H6-06'da 3,
OpenAPI'de 2) yeni sözleşmeyi (erken 400) doğrular; görev düzeyindeki eski kontrol ayrıca test edilir.
**CI kapsamı:** GitHub Actions yalnızca `h3-04-rule-based` paket iş akışını (Windows + Ubuntu) çalıştırır;
yukarıdaki backend/frontend/E2E/prova sonuçları bu ortamda elle koşturulmuştur.

## Mimari (değişiklik özeti)

```
POST /api/analysis-runs/ ──► AnalysisRunCreateSerializer
   │  yöntem/sağlayıcı/model + referans çelişkisi + [YENİ] ACCESS_RULE yok ve kaynak ≠ sample_app → 400
   ▼
AnalysisRun(QUEUED) ─► Celery run_test_generation ─► ANALYZING: gerçek AST (H6-07)
   ─► prepare_ast_input: proje referansı (project_reference.build_cases, [YENİ] karşılanamayan ön koşul → SKIPPED)
      veya yalnız birebir sample_app için benchmark ground truth
   ─► GENERATING: kural / LLM / hibrit (H6-01) ─► H6-04 doğrulama (≤1 onarım) ─► GENERATED (yürütme yok)
```

## Canlı demo yönergesi

1. `service postgresql start`; `redis-server --port 6379 --daemonize yes`; `cd backend && python manage.py migrate`.
2. `celery -A config worker -l info` ve `python manage.py runserver`; `cd frontend && npm run dev`.
3. Giriş yap → **Proje yükle**: `docs/demo/h5-06/demo-verileri/ornek-proje.zip`.
4. **Referans**: `docs/demo/h5-06/demo-verileri/referans-gereksinimler.json` (5 kural). Referans yüklemeden
   analiz başlatmak artık doğrudan "Projenin etkin erişim kuralı (ACCESS_RULE) referansı yok…" hatası verir.
5. **Analiz başlat** (Kural tabanlı) → `GENERATED`, 15 test; 5 kayıt gerekçeli `SKIPPED` (gövde gerektiren başarılı
   oluşturma/tam güncelleme). Durum "üretildi, çalıştırılmadı" olarak gösterilir; PASS gösterilmez.
6. İsteğe bağlı: Hibrit + Groq (anahtar yalnız sunucu ortamında/proxy'de) → sağlayıcı ve model kaydı; anahtarsız
   ortamda kural tabanlı fallback ve nedeni görünür.

## Hafta 7 devri

**Durum.** `main`'de: erken referans kontrolü, ön koşul atlama kuralları, Katman C (103 senaryo), H6-05 düzeltme
notu. Issue'lar #45, #46, #47, #48, #49, #50, #76 kapalı (yeniden açılmadı).

**Öncelikli işler.** (1) İzole gerçek Pytest yürütme motoru (`EXECUTING`/`COMPLETED`, `TestExecution`
zaman/süre/hata alanları; #47 T10). (2) Referans sözleşmesine isteğe bağlı istek gövdesi (TB-2) — atlanan başarılı
POST/PUT senaryolarını üretilebilir yapar. (3) Fixture'sız projede ön koşulsuz testler (TB-1). (4) İçerik düzeyi
doğrulama (tek FN sınıfı). (5) Gemini/Ollama erişimi sağlanırsa gerçek başarılı çağrı provası. (6) Kusur türü
çeşitliliği daha yüksek ikinci kontrollü hedefte genişleme.

**Yeniden çalıştırma.** Yukarıdaki regresyon tablosu komutları (depo kökünden; PostgreSQL ayakta, `redis-server`
kurulu). Katman C verisini yeniden yazmak dondurmayı bozar: `build_dataset.py` yalnız tarihçe içindir.
