# Deney Tekrarlanabilirlik Kılavuzu (H10-03, #72)

Bu belgede makalede kullanılabilecek her tablo için bir yeniden üretim kaydı var. Her kayıt şunları verir:

- komut;
- commit;
- CI koşusu;
- ham dosya;
- beklenen çıktı.

> **Ayrım kuralı.** §2'deki bütün tablolar **geliştirme verisidir**. Bağımsız nihai sonuçlar §3'tedir
> (#71). Farklı kümelerin sonuçları eşdeğer deney gibi birleştirilmez. Metrik tanımları ve paydalar:
> [metrik-tanimlari.md](../evaluation/h10-02/metrik-tanimlari.md).

## 1. Ham CI artefaktlarının arşivi

GitHub Actions artefaktları süreyle silinir. Bu belge yazılırken (2026-12-30) son tarihler şöyleydi:

| Koşular | Son tarih |
|---|---|
| İstem ablasyonu | 2027-01-03 |
| v6 taraması | 2027-01-05 |
| mut5, mut6, teşhis ve PyGoat | 2027-01-15 |
| H9 | 2027-01-22 |

Aşağıdaki koşuların artefaktları, süreleri dolmadan `gh run download <koşu> -D <arşiv>/<koşu>` komutuyla repo dışındaki
bir arşive indirildi:

- 47394457018, 47397331059, 47400851466;
- 47649400812;
- 49752389995, 49752394942, 49760319601, 49766345575, 49767461227;
- 52790391879, 52790413698 (ürün `e40afd0` üzerinde yenilenen geliştirme koşuları; son tarih 2027-01-29);
- 52833939609 (**nihai bağımsız koşu**, `77d247f`; 155 dosya; §3);
- 51322891617, 51333727686, 51346351446, 51357927774, 51360904131, 51380291830.

Arşivin özellikleri:

- **Boyut:** 541 dosya (nihai koşu dahil).
- **Bütünlük:** Dosya özetleri [ci-arsiv-SHA256SUMS.txt](ci-arsiv-SHA256SUMS.txt) içindedir. Dosyanın kendi SHA-256
  özeti `cab32d8de3cbb481483f77d789239bf8b28e9568a05e09a7e0a46a3d3aa2f573`'tir.
- **Denetim:** Arşiv kökünde `sha256sum -c SHA256SUMS` komutu bütün dosyaları doğrular.
- **İçerik:** Gerçek sır içermez. Sır biçimine benzeyen tek eşleşme redaksiyon testinin sahte parametre adlarıdır.

Arşivin kalıcı yeri (ör. Zenodo) ekip kararıdır. Karar verilene kadar arşiv ekip üyesinin yerel diskinde
tutulur.

Bu arşiv öncesindeki H7-03 koşusu (47406274196) artefakt bırakmadı. O deneyin sonuçları depoya commit'lenmiştir
(§2, T-SUR).

Her artefakt kendi bağlamını taşır:

- `mutation.json`: `commit`, `method`, `model`, `prompt_version`, `variant`;
- `diagnostic.json`: `commit`, `model`;
- `ollama-version.json`: Ollama sürümü;
- `sealed_integrity.json`: koşu sırasında mühürlü küme özetlerinin değişmediğini gösterir.

## 2. Geliştirme tabloları

Ortam:

- Depo kökü, Python 3.12.
- Gerekli paketler: `pip install -r backend/requirements.txt`. H3 deneyleri ayrıca kendi `requirements.txt` dosyalarını kullanır.
- Yerel yeniden hesaplama LLM çağrısı yapmaz.
- LLM gerektiren yeniden koşular `audit-llm-diagnostic` iş akışıyla (workflow_dispatch) yapılır. Bu koşular Ollama'yı
  CI koşucusunda çalıştırır; ücretli API kullanmaz.

| ID | Tablo | Komut | Commit | CI koşusu | Ham dosya | Beklenen çıktı |
|---|---|---|---|---|---|---|
| T-SEC | Güvenlik tespiti (türden bağımsız ve tür eşleşmeli F1, GA) | `python experiments/paper_stats/dev_stats.py --mutation <arşiv>/49760319601/mutation-mut5-*/mutation.json <arşiv>/49766345575/mutation-mut6-*/mutation.json --diagnostic <arşiv>/49752394942/llm-diagnostic-cov-*/diagnostic.json --json <çıktı>.json --md <çıktı>.md` | mut5 `b3d484c`, mut6 `1549f4c`, teşhis `d8c9f83`; betik `7922934` | 49760319601, 49766345575, 49752394942 | Arşiv; özetler [gelistirme-istatistikleri.md](../evaluation/h10-02/gelistirme-istatistikleri.md#kaynaklar) | [gelistirme-istatistikleri.json](../evaluation/h10-02/gelistirme-istatistikleri.json) ile bayt bayt aynı |
| T-MUT | Mutasyon skoru (64 mutant) | T-SEC ile aynı komut | aynı | 49760319601, 49766345575 | aynı | aynı (§2) |
| T-FP | İlk geçiş, ham ve aktör düzeltmeli (payda: planlı senaryolar) | T-SEC ile aynı komut | aynı; aktör yeniden hesabı `experiments/paper_stats/actor_replay.py` | 49752394942 | aynı | aynı (§3) |
| T-MCN | Eşleştirilmiş McNemar ve Holm | T-SEC ile aynı komut | aynı | aynı | aynı | aynı (§4–§5) |
| T-AST | AST doğruluğu (15 uygulama) | `python experiments/ast_accuracy/score.py <hedef_ortam_pythonpath> > results.json` | `541acd8` | — (yerel) | [`experiments/ast_accuracy/results.json`](../../experiments/ast_accuracy/results.json) | Yol F1 0,984, işlem F1 1,000 |
| T-PROMPT | İstem sürümleri v1 → v2 (1.5B, 36 test) | `audit-llm-diagnostic`, `mode=diagnostic`, model `qwen2.5-coder:1.5b` | `3014d9c`, `1cf51aa`, `cfd938d` | 47394457018, 47397331059, 47400851466 | Arşiv `<koşu>/llm-diagnostic/diagnostic.json` | [model-basarisizlik-analizi.md](../audit/week-01-07/model-basarisizlik-analizi.md) tablosu |
| T-V6 | v6 tekrarlı tarama (×3) | `audit-llm-diagnostic`, `mode=diagnostic` | `2bedf97` | 47649400812 | Arşiv `47649400812/*` (16 artefakt) | v6 istemi main'de yok; makalede kullanılırsa dal ve commit belirtilir |
| T-PYG | PyGoat, yalnızca geliştirme bölümü (35 senaryo) | `audit-llm-diagnostic`, `extras=pygoat` | `d8c9f83`; yeniden koşu `4ff1f22` | 49752389995, 49767461227 | Arşiv `pg-*`, `pg2-*` | Bilgi dosyası §9.7; nihai 4 modül koşulmadı |
| T-COV | Uç nokta kapsamı (9 varyant) | `python experiments/endpoint_coverage/coverage.py <diagnostic.json> [...] > results_dev.json` | `a289510` | Varyant başına koşu: [README tablosu](../../experiments/endpoint_coverage/README.md) | [`results_dev.json`](../../experiments/endpoint_coverage/results_dev.json) | README tablosu |
| T-PRV | Gerçek sağlayıcılar (H8-03, 17 senaryo) | `python e2e/h8-03/run.py --base http://127.0.0.1:8080 --out <çıktı>` (yığın ayakta, `.env`'de anahtarlar) | `40d9a07` | — (yerel koşu) | [`docs/deployment/h8-03/evidence/`](../deployment/h8-03/evidence/) | [H8-03 README](../deployment/h8-03/README.md). Anahtar yoksa ilgili adımlar `NOT_VERIFIED` |
| T-PERF | Performans ve kapasite (H9-03) | `python e2e/h9-03/run.py --base <adres> --out <çıktı> --profile full` | `83e9a1b` | 51333727686, 51346351446, 51357927774, 51360904131, 51380291830 | [`docs/testing/h9-03/veri/`](../testing/h9-03/veri/), arşiv | [H9-03 README](../testing/h9-03/README.md) §7 |
| T-SUR | Sürpriz girdiler (H7-03, 34 senaryo) | [H7-03 README](../../experiments/h7_03_surprise_inputs/README.md) | `a6fa132` | 47406274196 (artefakt yok) | [`experiments/h7_03_surprise_inputs/evaluation/`](../../experiments/h7_03_surprise_inputs/evaluation/) | `metrics.json` |
| T-H36 | H3-06 değerlendirmesi (18 senaryo) | `python -m agent.evaluation verify && python -m agent.evaluation run` | `481eaec` | — (yerel, ağsız) | `experiments/h3_06_baseline_evaluation/results/` | `git diff --exit-code` temiz ([reproduction.md](../evaluation/h3-06/reproduction.md)) |
| T-INV | Senaryo envanteri | `python experiments/scenario_inventory/inventory.py > experiments/scenario_inventory/inventory.json` | `8970836` | — | [`inventory.json`](../../experiments/scenario_inventory/inventory.json) | 298 benzersiz senaryo |

### Doğrulama kaydı

T-SEC, T-MUT, T-FP ve T-MCN tabloları bu belgenin hazırlanması sırasında bağımsız olarak yeniden hesaplandı.

- **Kim:** Reyyan (koşuyu yapan değil).
- **Ne zaman:** 2026-12-30.
- **Neyle:** `main` `e40afd0` üzerinde, yukarıdaki arşivden.
- **Sonuç:** Üretilen JSON ve Markdown dosyaları, `gelistirme-istatistikleri.json` ve `.md` dosyalarının `7922934`
  commit'indeki sürümüyle **bayt bayt aynıdır** (`cmp` farksız).
- **Güncel sürüm (#148, `a66dd49`):** Geliştirme istatistikleri dondurulacak ürün `e40afd0` üzerinde yenilendi.
  - Koşular: mutasyon 52790413698, teşhis 52790391879; 5 uygulama, `qwen2.5-coder:1.5b`.
  - Güncel T-SEC/T-MUT/T-FP/T-MCN komutu:
    `python experiments/paper_stats/dev_stats.py --mutation <arşiv>/52790413698/mutation-mut6-*/mutation.json --diagnostic <arşiv>/52790391879/llm-diagnostic-cov-*/diagnostic.json --json <çıktı>.json --md <çıktı>.md`
    ([metrik tanımları §9](../evaluation/h10-02/metrik-tanimlari.md)).
  - Aynı kişi aynı gün arşivden yeniden hesapladı.
  - Markdown çıktısı `b176903`'teki `gelistirme-istatistikleri.md` ile **bayt bayt aynı**.
  - JSON çıktısında yalnızca iki bootstrap alt sınırı (`direct-v2-scientific`, `f1_ci95[0]`) son basamakta farklı:
    `0.935064935064935` / `0.9350649350649352`, fark < 1e-15. Kaynak, kayan nokta hesabının platforma bağlı
    yuvarlamasıdır; yayımlanan üç ondalıklı değerler aynıdır.
  - Yukarıdaki `7922934` kaydı o sürüm için geçerli kalır.

Diğer satırlar yeniden koşulmadı. Bu satırlardaki komutlar ilgili belgelerden alınmıştır.

## 3. Nihai bağımsız değerlendirme (#71)

Satırlar dondurma manifestinden alınır ([nihai küme protokolü §5](../audit/week-01-07/nihai-kume-protokolu.md)).

### Koşu

| Alan | Değer |
|---|---|
| Koşu | CI koşusu 52833939609 (`h10-02-nihai-kosu.yml`, `mod=nihai`, 2026-12-30T20:29:42Z–21:06:00Z) |
| Sonuç | 27/27 iş başarılı: hazırlık, 25 üretim, puanlama |
| Commit | Main `77d247f`: dondurma `c7d1a0b` (`v1.0-rc1`) ve yalnızca arşiv eklemesi (#153) |
| Mühür | 27 doğrulama kaydının (`muhur-dogrulama.json`) hepsinde `ok: true`, 88/88 dosya, `archive_ok: true` |
| Model özetleri | Manifestteki özetlerle aynı: 3B `f72c60ca…`, 1.5B `d7372fd8…` |
| Sandbox imajı | `sha256:d3361253…`, `testkalkan-sandbox:h7-02` |

### Tablolar

| ID | Tablo | Komut | Dondurma commit'i | CI koşusu | Ham dosya | Beklenen çıktı | Bağımsız yeniden hesap (#74) |
|---|---|---|---|---|---|---|---|
| F-SEC | Nihai güvenlik tespiti (türden bağımsız ve tür eşleşmeli F1, McNemar + Holm) | `python experiments/final_eval/final_stats.py --set <küme>/nihai-kume --diagnostic <arşiv>/52833939609/nihai-*/diagnostic.json --kind final --json <çıktı>.json --md <çıktı>.md` | `c7d1a0b` | 52833939609 | Arşiv `52833939609/nihai-*/diagnostic.json` (25 dosya) | `nihai-sonuclar-52833939609/sonuclar.{json,md}` | Aynı (2026-12-31, muhafız): JSON'da 0 fark (tolerans 1e-12), Markdown aynı |
| F-FP | Nihai doğru sonuç ve ilk geçiş, ham ve aktör düzeltmeli | aynı | `c7d1a0b` | 52833939609 | aynı | aynı | Aynı |
| F-MUT | Nihai mutasyon skoru | — | — | — | — | Uygulanmadı: nihai kümede tek varyant (metrik tanımları §2.1) | — |
| F-SET | Küme mührü `nihai-kume-hash.json` | — | `cfa8fa4` (birleştirme `bac2be3`) | — | — | Hash nihai koşudan önce commit'lendi; arşiv SHA-256 `725aa0f3…` | Yeniden hesapta kullanılan 66 uygulama dosyası mühürle birebir |

**Yeniden hesap kökü.** Etiketler ürüne hiçbir zaman verilmez. Yeniden hesap, muhafızın yerel kaynak kümesinden
kurulan bir kökle yapıldı. Bu kökteki 66 uygulama dosyası, mühürdeki SHA-256 değerleriyle tek tek eşleşti. Parola
kullanılmadı.

## 4. Sonradan iyileştirme koşusu (H10-07; bağımsız değil)

Bu koşu §3'ün yerine geçmez. Statü ve yorum kuralları: `docs/evaluation/h10-07/iyilestirme-protokolu.md`.

| Öğe | Değer |
|---|---|
| Koşu | CI 52858892128 (`h10-02-nihai-kosu.yml`, `mod=iyilestirme`, dal `fix/h10-07-v1-teknik-duzeltmeler`) |
| Commit | `826d9f6` (protokol bu commit'te koşudan önce sabitlendi) |
| Küme | `docs/evaluation/h10-02/nihai-kume` (açık); mühür doğrulaması 88/88 |
| Artefaktlar | 155 dosya; özetler `docs/evaluation/h10-07/iyilestirme-sonuclari/ci-arsiv-SHA256SUMS.txt` |

| Tablo | Komut | Çıktı |
|---|---|---|
| P-SEC, P-FP (ön kayıtlı metrikler, `post_fix`) | `python experiments/final_eval/final_stats.py --set docs/evaluation/h10-02/nihai-kume --diagnostic <arşiv>/52858892128/nihai-*/diagnostic.json --kind post_fix --json <çıktı>.json --md <çıktı>.md` | `iyilestirme-sonuclari/sonuclar.{json,md}` |
| P-SEN (senaryo tablosu, kapsam duyarlılığı) | `python experiments/final_analysis/senaryo_tablosu.py --set docs/evaluation/h10-02/nihai-kume --diagnostic <arşiv>/52858892128/nihai-*/diagnostic.json --out <klasör>` (araç PR #155'te) | `iyilestirme-sonuclari/senaryo-tablosu-v1.csv`, `senaryo-analizi-v1.md` |
| P-KAR (rc1 ↔ v1 karşılaştırması) | `python docs/evaluation/h10-07/karsilastir.py --once <rc1 sonuclar.json> <rc1 senaryo-tablosu.json> --sonra <v1 sonuclar.json> <v1 senaryo-tablosu.json> --json <çıktı>.json --md <çıktı>.md` | `iyilestirme-sonuclari/karsilastirma.{json,md}` |
