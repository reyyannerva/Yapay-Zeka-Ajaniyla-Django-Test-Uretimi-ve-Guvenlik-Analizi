# v1.0 Kapanış Kontrol Listesi (#74)

Kabul kriterleri [#74](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/issues/74)
gövdesindendir. v1.0, nihai sonuçlar ve ekibin açık onayı olmadan yayımlanmaz. Durum tarihi: 2026-12-30, `main`
`e40afd0`.

İşaretler:

- ✅ yapıldı (kanıtı yanında);
- ⏳ bağımlılık bekliyor;
- ☐ yapılacak.

## 1. Önkoşullar

| Madde | Durum | Kanıt / bağımlılık |
|---|---|---|
| #72 teknik eksikler (G-07, G-11, G-14, G-18, G-19) `main`'de | ✅ | PR #142, #144, #145; K-62–K-64 |
| #72 kılavuzlar | ✅ | PR #146 (`82dea81`) |
| PA-01 ekip onayıyla commit'lendi (#73) | ✅ (bu PR) | [pa-01-protokol-degisikligi.md](../audit/week-01-07/pa-01-protokol-degisikligi.md) |
| Küme mührü `nihai-kume-hash.json`, dondurmadan önce `main`'de (#73) | ✅ | PR #150, `bac2be3` (2026-12-30T17:41Z), CI 52801562484. 88 dosya, 45 senaryo (18 açıklı, 27 güvenli). Birleştirme anında dondurma manifesti yoktu |
| Dondurma commit'i ve manifest (#71) | ✅ | `docs/evaluation/h10-02/nihai-kosu-manifest.json` (ürün commit'i `51527b8`); model Qwen2.5-Coder 3B ve 1.5B (yerel, Ollama) |
| `v1.0-rc1` etiketi dondurma commit'ine | ✅ | `v1.0-rc1` → `c7d1a0b`; 2026-12-31'de uzak depoda değişmediği doğrulandı |
| Nihai koşu: 45 senaryo × 3 tekrar (#71) | ✅ | CI 52833939609 (`77d247f`), 25 koşu; sonuçlar `docs/evaluation/h10-02/nihai-sonuclar.md` |
| Makale bölümleri (#70, #75) | ⏳ yazarlar | Makale yazımı ve akademik bütünleştirme; teknik bağımlılık kalmadı |

## 2. Bilimsel doğrulama (#74, koşuyu yapmayan kişi)

| Madde | Durum | Not |
|---|---|---|
| Geliştirme tabloları ham artefaktlardan bağımsız yeniden hesaplandı | ✅ | `gelistirme-istatistikleri.json/.md` ile bayt bayt aynı ([tekrarlanabilirlik §2](deney-tekrarlanabilirlik.md#doğrulama-kaydı)) |
| Ham CI artefaktları süreleri dolmadan arşivlendi | ✅ | 343 dosya, [SHA256SUMS](ci-arsiv-SHA256SUMS.txt). Kalıcı yeri ekip kararı (ör. Zenodo) |
| Nihai tablolar ham artefaktlardan, manifestteki puanlayıcıyla yeniden hesaplandı; farklar kayıtlı | ✅ | [Tekrarlanabilirlik §3](deney-tekrarlanabilirlik.md): JSON'da 0 fark (tolerans 1e-12), Markdown aynı. Ortak senaryo tablosu (PR #155) arşivden bayt bayt yeniden üretildi |
| Makaledeki her sayı için iddia–kanıt satırı | ⏳ yazarlar | Kaynaklar hazır: tekrarlanabilirlik §3–§4 ve [makale sonuç özeti](../evaluation/h10-07/merve-icin-sonuc-ozeti.md). Satırlar makale metni kesinleşince eklenir |
| Tekrarlanabilirlik kılavuzunun §3 satırları (F-*) dolduruldu | ✅ | §3 (nihai) ve §4 (sonradan iyileştirme koşusu 52858892128, bağımsız değil) |

## 3. Depo kontrolleri

| Madde | Durum | Sonuç |
|---|---|---|
| CI yeşil (`main`) | ✅ | 52786439589: dört iş başarılı. v1.0 commit'inde yeniden bakılır |
| Sır taraması: çalışma ağacı ve bütün git geçmişi | ✅ | 439 commit'te eklenen bütün satırlar tarandı. Taranan biçimler: Groq, Gemini, OpenAI, GitHub, AWS, Slack, JWT, özel anahtar ve değer atanmış `*_SECRET_KEY`, `*_PASSWORD`, `*_API_KEY`. Eşleşmelerin hepsi yer tutucu veya test verisi; gerçek sır yok. İzlenen `.env`, `.pem` veya `.key` dosyası yok |
| Kırık bağlantı (207 Markdown dosyası, göreli bağlantılar) | ✅ | 1 bulgu: `docs/superpowers/plans/2026-11-26-h5-04-uretim-deneyleri.md` içinde `](ids)`. Bu tarihsel bir plan belgesidir; düzeltme isteğe bağlıdır |
| Lisans | ☐ **ekip kararı** | Depoda `LICENSE` dosyası yok. Seçilen lisans eklenmeli. Üçüncü taraf: PyGoat MIT; bağımlılıkların lisansları `requirements`/`package.json` üzerinden listelenir |
| README Hafta 10 durumu ve makale bağlantıları | ⏳ yayından sonra | Durum bölümü PR #146'da güncellendi. Makale bağlantısı makale yayımlandıktan sonra eklenir |
| Hafta 1–8 milestone'ları kapalı | ✅ | 2026-12-30'da kapatıldı. İçlerinde açık issue yoktu |
| Merve'nin birleştirilmemiş dalları (`improvement/merve-*`) | ☐ **Merve'nin kararı** | PR açmak ya da etiketleyip arşivlemek. Dal silinmez. Makalede kullanılan sonuçlar commit'e sabitlenir |
| Açık İST issue'ları (#1–#16) ve #114 | ☐ **ekip kararı** | H7-04 matrisi: ana isterlerin 15'i tamam, 1'i (İST-04) nihai değerlendirmeye bağlı. #114 sınırlılık olarak açık kalabilir |

## 4. Sürüm

Bu adımlar yalnızca §1–§3 tamamlandıktan ve ekip açık onay verdikten sonra uygulanır:

1. Ekip kararı (2026-12-31): `v1.0-rc1` makalede değerlendirilen değişmez deney sürümüdür. `v1.0`, rc1'den sonraki
   teknik düzeltmeleri içeren teslim sürümüdür (PR #156, birleştirme `b7dab61`). Bu nedenle rc1'deki "v1.0 yalnızca
   belge değişikliği içerir" koşulu geçerli değildir. Bunun yerine şunlar denetlenir:
   - `v1.0-rc1` etiketi `c7d1a0b`'yi göstermeye devam eder;
   - mühür doğrulaması 88/88 geçer (`kume.py dogrula`);
   - mühür, arşiv ve manifest dosyaları rc1'den sonra değişmemiştir.
2. v1.0 commit'inde CI yeşil olmalıdır.
3. Yayımdan önce kalan tek karar: **LICENSE** (iki geliştiricinin ortak kararı). Lisans dosyası eklenir, CI yeşil
   olur, etiket o commit'e atılır.
4. Etiket: `git tag -a v1.0 <sha> -m "TestKalkan v1.0"` ve `git push origin v1.0`. Force push ve etiketin yeniden
   yazılması yasaktır.
5. GitHub Release: `gh release create v1.0 --title "TestKalkan v1.0" --notes-file docs/kilavuz/surum-notlari-v1.0.md`.
   Docker imajı `TK_APP_VERSION=1.0` ile derlenir, böylece analiz kayıtlarında sürüm görünür. Notlar şunları içerir:
   - tamamlanan özellikler;
   - ölçülen nihai metrikler, bağımsız küme ve geliştirme sonuçları ayrı ayrı;
   - [bilinen sınırlılıklar](bilinen-sinirliliklar.md);
   - ölçülemeyen metrikler;
   - dondurma commit'i, CI koşuları ve makale bağlantısı.

## 5. Nihai sonuçlar geldikten sonra (sırayla)

1. **#73:** Hash manifesti `main`'de (`bac2be3`); kanıt #73'e yazıldı. Kalan kabul kriterleri (kotalar, etiket doğrulama sonucu, kahin çelişkileri,
   üçüncü kişi incelemesi ya da sınırlılık kaydı) kanıtlarıyla işaretlenir ve issue kapatılır.
2. **Dondurmadan sonra:** `v1.0-rc1` etiketi dondurma commit'ine atılır (§1).
3. **Koşudan sonra:**
   - Nihai artefaktlar `gh run download <koşu> -D <arşiv>/<koşu>` ile indirilir ve `sha256sum` kaydı alınır.
   - Tablolar, manifestteki betikle (`experiments/final_eval/`) koşuyu yapmayan kişi tarafından yeniden hesaplanır.
   - Sonuçlar `cmp` ile karşılaştırılır; farklar #74'e yazılır.
4. **Belgeler:**
   - [Tekrarlanabilirlik kılavuzu](deney-tekrarlanabilirlik.md) §3'teki F-* satırları doldurulur.
   - Makale bilgi dosyasındaki [BEKLİYOR] alanları ham değerlerle değiştirilir.
   - İddia–kanıt satırları eklenir.
5. **#72:** §3 satırları dolunca kapatılır.
6. **#74:** §2 ve §3 tamamlanınca, ekip onayıyla §4'teki sürüm adımları uygulanır. Ardından #74 kapatılır.
