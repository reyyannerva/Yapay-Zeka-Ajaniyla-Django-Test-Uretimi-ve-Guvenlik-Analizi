# H7-03 Sürpriz Girdi Değerlendirmesi — Kısa Rapor

## 1. Amaç

MVP'nin geliştirme örnekleri dışında, daha önce kullanılmamış kontrollü Django/DRF projeleri ve beklenmeyen
girdiler karşısındaki davranışını ölçmek. Ölçülen aşamalar: proje yükleme, AST analizi, test üretimi, doğrulama,
sandbox yürütmesi ve güvenlik analizi. Tespit edilen sorunları tekrarlanabilir kanıtlarla kaydetmek.

## 2. Deney tasarımı

- **Birim:** Benzersiz senaryo (90). Her senaryoda bağımsız beklenen hedef davranışı, beklenen MVP davranışı ve dondurulmuş bir değerlendirme yöntemi (`judge`) vardır.
- **Sistem:** Gerçek MVP (Django/DRF API, Celery, Redis, PostgreSQL, Docker sandbox). Düzenek yalnızca API çağırır ve ham gözlem kaydeder; karar ayrı puanlama betiğindedir.
- **Durumlar:** SUCCESS, FAILURE, BLOCKED ve NOT_APPLICABLE. Bunlar Pytest durumlarından ayrıdır: kontrollü bir açığı doğru FAIL ile yakalayan test, değerlendirmede SUCCESS sayılabilir.

## 3. Veri ayrımı ve bütünlük

- **Yeni havuz:** 4 aile ve 2 gözlem fixture'ı; sentetik veri. Alanlar ve yapılar önceki fixture'lardan farklıdır (sample_app, kütüphane, mağaza, django_lab, drf_lab).
- **Mühürlü küme:** H3-03 test kümesi açılmadı. Yalnızca bayt özeti `INTEGRITY.txt` ile karşılaştırıldı; değerlendirme öncesi, her CI işinde ve sonrasında eşleşti.
- **Meşru referans ile gizli etiketin ayrımı:**
  - Üreticiye giden referans, rol başına beklenen HTTP durumudur.
  - Kontrollü açık etiketleri ayrı bir dosyadadır ve üreticiye/LLM istemine verilmez.
  - Sızıntı testi bunu denetler.
- **Kehanet:** Hedeflerin kendi davranışı (gizli açıklar dahil), MVP'den bağımsız olarak doğrulandı; 64 rol kontrolünde 0 uyuşmazlık.

## 4. Sürpriz projeler

| Aile | Proje | Öne çıkan yapılar | Kontrollü açık |
|---|---|---|---|
| A | randevu | `@api_view`, düz Django view, `re_path`, iç içe `include` | Liste anonim açık (API2) |
| B | ekipman | APIView, generic view, zorunlu alanlı serializer, güvenli üretim ayarları | Bakım raporu herkese açık (BFLA, API5) |
| C | destek | ModelViewSet, DefaultRouter, liste/ayrıntı `@action`, ortama bağlı DEBUG | PATCH'te sahiplik yok (BOLA, API1) |
| D | etkinlik | `include(list)`, Django CBV, dinamik yol, dinamik izin, AllowAny ile kayıt | Yok (bilerek açık kayıt ucu) |

## 5. Senaryo dağılımı

| Kategori | Sayı |
|---|---|
| Uç/metot/girdi doğrulama | 22 |
| Kimlik/yetki/sahiplik | 11 |
| AST | 4 |
| Geçersiz girdi | 15 |
| LLM/sağlayıcı/onarım | 14 |
| Sandbox | 8 |
| Sonuç/durum tutarlılığı | 7 |
| Güvenlik bulgusu | 7 |
| Platform sahipliği | 2 |

Polarite: 34 pozitif, 34 negatif, 22 karma. Metot: GET 21, POST 7, PUT 5, PATCH 4, DELETE 4.

Önerilen yaklaşık 60 senaryonun aşılma gerekçesi: dört ailenin 33 referans kuralının her biri ayrı bir
uç/metot/amaç taşıyor; yinelenen senaryo yok.

## 6. Bağımsız beklenen davranış

Beklentiler ilk koşudan önce dondu (`70146d4`). Sonradan bulunan iki kurgu hatası v1.1'de sürümlü olarak
düzeltildi ve ayrı raporlandı; v1.0 değişmedi. Sözleşme sınırları beklentiye önceden yazıldı. Örneğin zorunlu
alanlı PUT'ta referans gövde taşımaz; bu durumda beklenen `MISSING_SCENARIO_DATA` atlamasıdır.

## 7. Ortam

GitHub Actions `ubuntu-24.04`, Docker 28, PostgreSQL 16, Redis, Celery, Chromium, Ollama 0.9.0
(`qwen2.5-coder:1.5b`). Nihai koşu: 47174330029 (`0a479da`).

## 8. AST

| Aile | F1 | Not |
|---|---|---|
| B | 1,00 | |
| D | 1,00 | Dinamik yol belirsizlik olarak raporlandı |
| A | 0,933 | Düz Django fonksiyon view'ı kaçtı (D05) |
| C | 0,941 | Kurgu hatası: router kökü gerçek bir uç; v1.1'de 1,00 |

## 9. Yöntem karşılaştırması

Ortak alt küme 34 vakadır. Doğru sonuç sayıları:

| Yöntem | Doğru sonuç (34) |
|---|---|
| Kural tabanlı | 32 |
| DIRECT_LLM | 16 |
| HYBRID | 16 |

- LLM'in 30 çağrısının 30'u başarılı.
- LLM testlerinin 12'si UNVERIFIABLE oldu ve yürütülmedi; 4'ü `NoReverseMatch` ile ERROR verdi.
- Hibrit politika UNVERIFIABLE testleri değiştirmediği için hibrit, doğrudan LLM ile aynı sonucu verdi (D08).
- Kontrollü BOLA açığını üç yöntem de gerçek FAIL olarak yakaladı.
- Tek bir küçük model ve küçük bir alt küme kullanıldığından bu sonuç yöntem üstünlüğü olarak genellenmez.

## 10. Sağlayıcı erişilebilirliği

| Sağlayıcı | Durum |
|---|---|
| Ollama | Gerçek; başarı, olmayan model, gerçek zaman aşımı ve erişilemez adres sınandı |
| Groq, Gemini | Anahtar yok. Yapılandırma hatası, fallback açık/kapalı ve 503 sınandı; başarılı gerçek çağrı yapılamadı |
| Hız sınırı | Kontrollü sağlayıcı çiftiyle sınandı |

## 11. Geçersiz girdiler

15 senaryonun 12'si başarılı:
- Bozuk ZIP, düz metin, giriş noktası olmayan arşiv ve yol aşımı: 400.
- Referanssız analiz, biçimsiz referans ve izinsiz model: 400.
- Bilinmeyen rol, olmayan uç ve şablon yol: gerekçeli atlama.
- Sözdizimi hatası: `AST_NO_ENDPOINTS`.
- Eksik bağımlılık: yalnızca ERROR; PASS/FAIL uydurulmadı.
- manage.py yok: `WORKSPACE_ERROR`.

Başarısız 3 senaryo:
- Fixture'sız proje tamamen düştü (D01).
- Bozuk fixture yanlış köke atfedildi (D06).
- SSL yönlendirmesi tüm testleri FAIL yaptı (D03).

## 12. Sandbox

- **v1.0:** Probların hiçbiri üretime ulaşamadı. Fonksiyon view'larda üretim düşüyor (D01); v1.1'deki modelsiz APIView/fonksiyon uçları desteklenmiyor (D04, D07).
- **v1.2 kontrollü ölçüm:** Aynı problar ve aynı beklentilerle, gerçek yürütme yolunda (`execute_run` + Docker + PostgreSQL) 9/9 başarılı:
  - ağ yok, proje salt okunur, ortamda izin dışı değişken yok, Docker soketi yok, root değil;
  - 30 sn'de TIMEOUT;
  - sahte olay ERROR/PROTOCOL + `tamper_suspected`;
  - 768 MiB sınırında OOM → FAILED/EXECUTION_ERROR.

## 13. Sonuç sınıflandırması

- Kural akışında yürütme dağılımı: 134 PASS, 12 FAIL, 17 ERROR, 5 NOT_RUN.
- SKIPPED ve TIMEOUT gerçek Docker + PostgreSQL'de kalıcı. Bu, H7-02'deki eksiği kapatıyor.
- Gerçek hedef FAIL'i çalışmayı teknik başarısızlığa çevirmedi (RES-01).
- Teknik hatalar PASS veya FAIL olarak raporlanmadı.

## 14. Güvenlik

- **Etiketli alt küme:** Kesinlik 1,00, duyarlılık 0,50, F1 0,667 (TP 4, FP 0, FN 4).
- **Doğrulanan sınıflar:** POSSIBLE (B105 + checklist tek kayıt; B602, OWASP yok; AllowAny), UNCERTAIN (DEBUG ortama bağlı) ve gerçek `check --deploy` kaynaklı VERIFIED bulgular. B'nin güvenli ayarlarında yanlış pozitif yok.
- **Kaçırılanlar:** Davranışsal VERIFIED bulgu proje referansı yolunda hiç üretilmiyor (D02). DST-04'teki BOLA test tarafından yakalandı ama bulguya dönüşmedi. Kalan iki davranışsal açık zincirleme etkilendi (D01, D04).

## 15. Canlı ilerleme ve ETA

- **v1.2:** 63 canlı görüntü alındı. ETA yetersiz veride null, ardından gerçek sürelerden 1 sn, uçta null. Yüzde ancak uç durumda 100 oldu.
- **OOM'da:** Çalışma COMPLETED gösterilmedi ve açıklayıcı mesaj verildi.

## 16. Nicel sonuç

| Görünüm | Sonuç |
|---|---|
| v1.0 (birincil) | 90 planlanan → 60 SUCCESS, 29 FAILURE, 0 BLOCKED, 1 NA. Değerlendirilen başarı %67,42; uygulanabilir kapsam %100 |
| v1.1 düzeltilmiş görünüm | %69,66 (birincil değildir) |
| v1.2 kontrollü sandbox | 9/9 |

## 17. Kusur analizi

9 yeni ürün kusuru bulundu:

| Önem | Kayıtlar |
|---|---|
| Yüksek (2) | D01 (modelsiz projede üretim yok), D02 (davranışsal bulgu yok) |
| Orta (3) | D03 (SSL yönlendirmesi), D04 (modelsiz APIView/CBV desteklenmiyor), D08 (hibrit/UNVERIFIABLE) |
| Düşük (4) | D05, D06, D07, D09 |

Ayrıca 6 düzenek hatası düzeltildi ve 2 kurgu hatası sürümlü olarak düzeltildi. 29 FAILURE'ın büyük kısmı D01
ve D02'nin zincirleme etkisidir.

## 18. Sınırlılıklar

- Kontrollü ve yeni kurulmuş bir değerlendirmedir; dış benchmark değildir ve evrensel Django uyumluluğu iddia etmez.
- Tek LLM modeli kullanıldı (küçük, CPU). Groq ve Gemini için başarılı çağrı yok.
- Sandbox kısıtları kontrollü test koduyla ölçüldü (v1.2); üretilmiş testlerle ölçülemedi.
- Sonuç protokolü kurcalamaya karşı tam korumalı değildir: yalnızca tespit ve sınıf düşürme var.
- İlerleme çubuğu ile liste arasındaki eşzamanlılık sorunu bu turda yeniden üretilemedi.

## 19. H7-05 devri

D01–D09 kayıtları önem sırasıyla devredildi (#56; [devir-notlari.md](devir-notlari.md)). Önceki devir maddeleri korunuyor.

## 20. Sonuç

MVP:
- ViewSet, generic ve karma DRF yapılarında genelleşiyor (B, C ve D aileleri 24/28 SUCCESS).
- Geçersiz girdilerde sözleşmesini koruyor.
- Sandbox kısıtlarını koruyor.

Buna karşılık:
- Modeli çıkarılamayan (fonksiyon view tabanlı) projelerde akışın tamamı düşüyor.
- Kullanıcı projelerinde test FAIL'i güvenlik bulgusuna dönüşmüyor.

Bu iki yüksek önemli kusur, sürpriz değerlendirmenin en önemli bulgusudur.
