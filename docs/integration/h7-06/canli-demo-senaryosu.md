# Canlı Demo Senaryosu ve Konuşma Notları (H7-06)

**Demo projesi:** `destek_api` (destek talepleri API'si; H7-03 kontrollü ailesi). Neden bu proje:
- beş HTTP metodu;
- anonim, kullanıcı, sahip ve yönetici rolleri;
- nesne sahipliği;
- kontrollü bir BOLA kusuru (DST-04: başka müşteri talebi güncelleyebiliyor);
- gerçek yapılandırma bulguları;
- kısa yürütme süresi.

Fixture ve bağımsız referans **salt okunur** kullanılır; mühürlü değerlendirme kümesi kullanılmaz.

Her adım CI'da `e2e/h7-06/run.sh` ile gerçek bileşenlerle prova edilmiştir (adım kimlikleri DEMO-xx; sonuçlar
[test-sonuclari.md](test-sonuclari.md), ekranlar `evidence/ekran-goruntuleri/`). Altyapı yoksa
[alternatif-demo-akislari.md](alternatif-demo-akislari.md).

## 1. Çekirdek demo (5–7 dakika)

| # | Ekran / rota | Eylem | Gözlenecek sonuç | Konuşma notu | Süre | Yedek |
|---|---|---|---|---|---|---|
| 1 | — | Problem ve amaç | — | "Django API'lerinde güvenlik testi yazmak zahmetli. Testin beklenen sonucu koddan alınırsa hatalı davranış doğru sanılır. TestKalkan beklenen davranışı bağımsız bir referanstan alıyor, testleri üretiyor ve izole Docker'da çalıştırıyor." | 30 sn | — |
| 2 | `/login` → `/dashboard` | Kontrollü hesapla giriş | Gösterge paneli (DEMO-01) | "Kimlik doğrulama JWT ile çalışıyor. Üç hatalı denemede hesap 15 dakika kilitleniyor." | 20 sn | Plan C: `01`, `02` |
| 3 | `/projects/new` | `destek_api` ZIP'ini yükle | Proje sayfası (DEMO-02) | "Yükleme sırasında hedef kod çalıştırılmaz; yalnızca arşiv doğrulanır." | 30 sn | `03` |
| 4 | Proje sayfası → **JSON yükle** | Referans JSON'u doğrula ve kaydet | DST-01…DST-09 kuralları; beş metot (DEMO-03) | "Beklenen sonuçlar buradan gelir; örneğin DST-04: başka müşteri PATCH → 403." | 40 sn | `04` |
| 5 | **Analiz başlat** formu | Yöntem: Kural tabanlı → başlat | Özet sekmesi: QUEUED → … → EXECUTING | "Analiz Celery kuyruğuna gider. Arayüz beklemez, durumu sorgular." | 20 sn | — |
| 6 | **Özet** | Canlı ilerlemeyi izle | Tamamlanan/toplam test, süreler, ETA (DEMO-04) | "ETA, biten testlerin gerçek sürelerinden hesaplanır. Veri yetersizken 'hesaplanamıyor' görünür." | 40 sn | `05-canli-ilerleme-*` |
| 7 | **Kaynak kod analizi** | Uç noktaları göster | GET/POST/PUT/PATCH/DELETE (DEMO-05) | "AST, kodu çalıştırmadan URL, view, metot ve izinleri çıkarır." | 30 sn | `06` |
| 8 | **Üretilen testler** | Bir testi aç | Pytest kodu, doğrulama sonucu, yöntem (DEMO-06) | "Her test yürütmeden önce sözdizimi, yapı ve referans uyumu açısından doğrulanır. Teknik hata için en fazla bir düzeltme yapılır." | 40 sn | `07` |
| 9 | **Test sonuçları** | Sonuçları göster | PASS ve FAIL; DST-04 sahip olmayan kullanıcı FAIL (DEMO-07) | "Bu FAIL test hatası değil, uygulamadaki gerçek bir kusur: 403 beklenirken 200 döndü." | 40 sn | `08` |
| 10 | **Güvenlik bulguları** | Bulguları göster | VERIFIED API1:2023 (BOLA) + yapılandırma bulguları + öneriler (DEMO-08) | "Doğrulanmış bulgu yürütme kanıtına dayanır; statik uyarılar 'olası' kalır." | 50 sn | `09` |
| 11 | — | Kapanış: sınırlılıklar | — | "PDF rapor ve Docker Compose kurulumu henüz yok. 16 isterin 7'si tamamlandı, 9'u kısmen tamamlandı; nihai bağımsız değerlendirme Hafta 9–10'da." | 30 sn | — |

## 2. Ayrıntılı teknik demo (10–15 dakika) — çekirdeğe ek olarak

| # | Konu | Gösterim | Kanıt |
|---|---|---|---|
| D1 | Kalıcılık | Özet sayfasını yenile; durum ve sonuçlar aynı | DEMO-09, `10` |
| D2 | Sahiplik | İkinci kullanıcıyla aynı analiz → 404; anonim → 401 | DEMO-10, `api-ornekleri.json` |
| D3 | Kontrollü fallback | Yöntem: Hibrit, sağlayıcı: Ollama (erişilemez), fallback açık → kural tabanlı yedek; neden ve kullanılan yöntem görünür | DEMO-11, `11` |
| D4 | Gerçek LLM | Kayıtlı gerçek Ollama ölçümü: aynı projede DIRECT_LLM/HYBRID sonuçları | H7-05 `evidence/h703-post/method_comparison.csv` |
| D5 | Sandbox | İzolasyon kanıtı: ağ yok, root değil, salt okunur, yetkiler düşürülmüş, sınırlar | H7-02 `real-docker/isolation.json` |
| D6 | Beş sonuç türü | PASS / FAIL / ERROR / TIMEOUT / SKIPPED | H7-02 `real-docker/result_categories.json` |
| D7 | Hesap kilidi ve şifre sıfırlama | Ayrı hesapla 3 hatalı deneme; yerel SMTP yakalayıcıyla sıfırlama | H5-03 E2E (LOCK-1…4, RESET-1…5) |
| D8 | Sürpriz girdiler ve düzeltmeler | 60/89 → 83/89; 23 düzelme, 0 gerileme | [metrik-ozeti.md](metrik-ozeti.md) |
| D9 | İster durumu | 7 tamamlandı / 9 kısmen (16); ek: 5 / 3 / 2 (10) | H7-04 matrisi |

## 3. Kısa yedek demo (2–3 dakika)

Altyapı yoksa: `evidence/demo-sonuclari.json` içindeki CI çalıştırma bağlantısı açılır, ardından `02`, `05`,
`08`, `09`, `11` numaralı ekranlar sırayla gösterilir. Her ekranda "kayıtlı gerçek kanıt, <commit>" denir.

## 4. Kesinlikle söylenmemesi gerekenler

- "Her Django projesini analiz eder."
- "Tüm açıkları bulur."
- "Sandbox tamamen güvenlidir."
- "Groq, Gemini ve Ollama şu an çalışıyor."
  Doğrusu: Ollama güncel olarak doğrulandı, Groq tarihsel, Gemini hiç doğrulanmadı.
- "F1 hedefini nihai olarak geçtik."
- "PDF rapor indirilebilir."
- DEMO rotasındaki (`/demo/...`) örnek verileri gerçek analiz gibi göstermek.
