# Yapay zekâ destekli doğrulama raporu

| Alan | Değer |
|---|---|
| Tarih | 2026-12-30 |
| Model | Claude Opus 5.5 (`claude-opus-5-5`, Anthropic), Claude Code ajanı |
| Kullanılan kaynaklar | Yalnızca bu küme klasörü: `gereksinim.md`, kılavuz (Sürüm 2), onaylı kusur listesi, yerel davranış kanıtları. Proje deposuna, ürün koduna ve geliştirme bilgilerine erişilmedi. |
| İncelenen senaryo | 45 / 45 |
| Değiştirilen etiket | 0 |
| Etiket değişikliği önerisi | Yok |
| Kayıt | `inceleme/yz-dogrulama.csv` (senaryo başına sonuç, gözlenen durum, istek sayısı, not) |
| Protokol dayanağı | `protokol-degisikligi.md` (ekip onayı); sapma kaydı S7 ve S8 |

## Yöntem

1. **Gereksinim → beklenen durum.** Her senaryonun `expected_secure_status` ve `kind` değerleri ilgili
   `gereksinim.md` maddesiyle karşılaştırıldı.
2. **Etiket → kusur listesi.** `vulnerable` ve `vulnerability_type` değerleri onaylı kusur listesiyle ve
   kılavuz Sürüm 2'nin tek birincil tür kuralıyla karşılaştırıldı. Birden çok türe uyabilecek kusurlar
   (BOLA ve BFLA) ayrıca incelendi; gerekçeler `kusur-listesi.md` dosyasında.
3. **Etiket → gerçek davranış.** Her senaryo, rolü karşılayan her fixture kullanıcısıyla iki kanaldan
   çalıştırıldı: Django test istemcisi ve 127.0.0.1 üzerinden gerçek HTTP. Her istekten önce veritabanı
   başlangıç durumuna döndürüldü. Kontrol edilenler:
   - durum kodu (güvenli → beklenen kod; kusurlu → 2xx),
   - veritabanı farkı (yasaklı işlem gerçekten oldu mu, olmaması gereken değişiklik oldu mu),
   - yanıt içeriği (yasaklı veri gerçekten döndü mü).
4. **Tutarlılık ve tekrar.** Kanallar ve kullanıcılar arasında sonuç tutarlılığı denetlendi. İki bağımsız
   koşu karşılaştırıldı. Ayrıca kusurlar dışında uygulamaların gereksinime uyduğunu doğrulayan 78 ek
   kontrol çalıştırıldı.

## Sonuç

45 senaryonun 45'inde gereksinim, etiket ve gözlenen davranış tutarlı. Hatalı etiket bulunmadı.

İnsan kararına bırakılan yorum notları `yz-dogrulama.csv` dosyasında; hiçbiri etiket değişikliği gerektirmiyor:
- salt okunur alan için 200 davranışı,
- BFLA ve BOLA ayrımı,
- 409 durumu için `kind` seçimi,
- iki senaryonun aynı kök nedenden gelmesi.

## Sınırlılık

Doğrulamayı, kümeyi hazırlayan modelle aynı model yaptı. Bu durum bağımsız bir insan incelemesinin yerini
tutmaz ve ortak yanılgı (ortak mod hatası) riski taşır. Bu risk Merve'nin %25'lik çapraz kontrolüyle yalnızca
kısmen azaltılır ve makalede raporlanmalıdır.
