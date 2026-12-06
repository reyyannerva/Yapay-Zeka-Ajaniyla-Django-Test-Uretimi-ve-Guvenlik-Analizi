# Deploy öncesi bağımsız kalite çalışması (Merve)

Resmi Hafta 8 görevlerinden (#59–#63) önce ürün kalitesi ve yapay zekâ performansını ölçmek ve düzeltmek için yapılan
çalışmanın belgeleri. Ölçülmemiş sonuç yazılmaz; her sayı bir koşuya ya da kanıt dosyasına bağlıdır.

| Belge | İçerik |
|---|---|
| [PROGRESS.md](PROGRESS.md) | Dallar, aşamalar, ölçüm tabloları (tek doğruluk kaynağı) |
| [bulgu-kaydi.md](bulgu-kaydi.md) | Yeni bulgular M-001…M-022: kök neden, öncelik, kanıt, düzeltme, durum |
| [urun-kalitesi-ve-erisilebilirlik.md](urun-kalitesi-ve-erisilebilirlik.md) | Gerçek tarayıcı turu, erişilebilirlik, N+1, yoklama, paket boyutu (önce/sonra) |
| [mutasyon-ve-kapsam.md](mutasyon-ve-kapsam.md) | Mutasyon testi (68 mutant, 10 varyant) ve kod/endpoint kapsamı |
| [koordinasyon-matrisi.md](koordinasyon-matrisi.md) | Dallar, PR'lar, Reyyan ile ortak dosyalar ve entegrasyon sırası |
| [deploy-hazirlik-checklist.md](deploy-hazirlik-checklist.md) | Birleştirme sırası, yapılandırma, davranış değişiklikleri, regresyon |
| [sinirliliklar.md](sinirliliklar.md) | Veri, model, mutasyon, güvenlik ve süreç sınırları |

## Dallar

| Dal | İçerik | PR |
|---|---|---|
| `improvement/merve-pdq-auth-cache` | JWT refresh yarışı, Redis önbellek, giriş hız sınırı | #120 (taslak) |
| `improvement/merve-pdq-reporting` | PDF/JSON rapor servisi ve arayüzü | #121 (taslak) |
| `improvement/merve-pdq-ai` | İstem v6, aktör sözleşmesi, politika v2, iskelet birleştirme, envanter doğrulaması | #118 birleşince |
| `improvement/merve-pdq-mutation` | Mutasyon ve kapsam deney altyapısı ve sonuçları | AI dalından sonra |
| `improvement/merve-pdq-product-quality` | Hata sınırı, erişilebilirlik, yerel yazı tipleri, N+1 testi, tarayıcı turu | #122 (taslak) |
| `improvement/merve-pre-deployment-quality` | Bu belgeler | — |

## Yöntem başlıkları

Sonuçlar dört LLM yöntemiyle ayrı raporlanır ve kural tabanlıyla karşılaştırılır:

- **Saf doğrudan:** aynı istem, ama referansa dayalı eleme kapalı (`GENERATION_DIRECT_LLM_REFERENCE_FILTER=false`,
  F-005); referans uyumu yalnızca kaydedilir, aday elenmez ya da değiştirilmez.
- **Yapılandırılmış bağlam:** referans filtresi ve aktör sözleşmesi açık; uyumsuz aday INVALID/UNVERIFIABLE olur.
- **İskelet destekli:** modelin katkısı yalnızca tek assert satırıdır; doğrudan LLM başarısı sayılmaz.
- **Hibrit:** kural tabanlı ikame ve LLM'e özgü senaryolar ayrı sayılır; ikame LLM başarısı değildir.

Ground truth etiketleri istemlere konmaz; mühürlü H3-03 kümesi açılmaz.
