# H7-04 — Hafta 8–10 Tamamlama Planı ve İş Yükü Değerlendirmesi

Onaylı takvimdeki mevcut issue'lar (#58–#75) korunur. **Yeni görev numarası uydurulmaz:** mevcut bir issue'ya
uymayan iş "Öneri" olarak işaretlenmiştir. GitHub atamaları **değiştirilmedi**; aşağıdaki sorumlu önerileri ekip
kararına bırakılmıştır.

## 1. Eksikliklerin haftalık görevlere eşlenmesi

| Hafta | Görev (mevcut issue) | Atanan (mevcut) | İlgili isterler | Kalan iş (eksiklik) | Tamamlanma koşulu (öneri) |
|---|---|---|---|---|---|
| 8 | H8-01 #58 Backend ve veritabanı Docker dağıtımı | reyyannerva | İST-14 | G-03 | Compose ile backend + PostgreSQL + Redis + Celery ayağa kalkar, migration uygulanır |
| 8 | H8-02 #59 Frontend Docker dağıtımı | mervecaloglu | İST-14 | G-03 | Frontend aynı Compose ağında backend'e bağlanır |
| 8 | H8-03 #60 Dağıtımda AI servis doğrulaması | mervecaloglu | İST-05 | G-04 | Groq ve Gemini için sınırlı gerçek çağrı; istenen = kullanılan model |
| 8 | H8-04 #61 Loglama ve hata izleme | reyyannerva | İST-13, İST-05 | G-05 (öneri) | İstem sürümü ve çağrı ayarları çalışma bazında kaydedilir |
| 8 | H8-05 #62 Docker dağıtım güvenliği | reyyannerva | İST-10, İST-14 | G-03 | Gizli değerler yalnızca ortamda; minimum yetki |
| 8 | H8-06 #63 Docker E2E ve kurulum belgesi | mervecaloglu | İST-14 | G-03 | Temiz makinede belgeyle kurulum + E2E |
| 8–9 | **Öneri: yeni görev** — Analiz raporu ve seçilebilir PDF bölümleri | — | İST-09, İST-16 | G-01, G-02, G-16 | Seçilen bölümler dahil/seçilmeyenler hariç; gerçek veri; sahiplik denetimli indirme; E2E |
| 9 | H9-01 #64 Backend/DB birim testleri | reyyannerva | İST-15, İST-02 | G-13 (öneri) | Router kökü işlem listesinden ayrılır; AST metriği yinelenir |
| 9 | H9-02 #65 Entegrasyon testleri | mervecaloglu | İST-15 | — | — |
| 9 | H9-03 #66 Stres ve performans | reyyannerva | İST-12 | G-06 | Bellek/CPU/süre ölçümleri ve karşılaştırma raporu |
| 9 | H9-04 #67 AI uç durum ve dayanıklılık | mervecaloglu | İST-04 | G-10, G-12, G-14 (öneri) | Kararlar ve regresyonlar; geliştirme kümesi kullanılır |
| 9 | H9-05 #68 Uygulama ve runner güvenliği | reyyannerva | İST-07, İST-08, İST-11 | G-08 (#114), G-11, G-17, G-07 (öneri) | Süreç dışı gözlemci veya belgelenmiş karar; BOLA/BFLA regresyonu |
| 9 | H9-06 #69 Test sonuçları ve nihai değerlendirme | mervecaloglu | İST-04, İST-16 | G-09 | Dondurulmuş protokolle tek nihai koşu |
| 10 | H10-01 #70 Final raporu: mimari | reyyannerva | İST-11, İST-14 | G-07, G-15 | Veri paylaşım politikası bölümü; kanonik İST başlıkları |
| 10 | H10-02 #71 Final raporu: AI ve değerlendirme | mervecaloglu | İST-04, İST-16 | G-09 | F1 ve ilk geçiş sonuçları nihai protokolle |
| 10 | H10-03 #72 · H10-04 #73 · H10-05 #74 · H10-06 #75 | dağıtılmış | Tümü | — | Güncel ister tablosu ile belge, video, sürüm ve sunum |

## 2. İş yükü tahmini (yalnızca tahmindir)

Yöntem: her görev için efor puanı 1–5 (1: birkaç saat, 3: 1–2 gün, 5: bir haftalık yoğun iş); teknik zorluk,
entegrasyon sorumluluğu, test ve belgeleme yükü birlikte düşünülmüştür. Puanlar karar desteği içindir, ölçüm
değildir.

| Kişi | Mevcut Hafta 8–10 görevleri (puan) | Toplam | Eksiklik eklemeleri (öneri) | Önerilen toplam |
|---|---|---|---|---|
| Reyyan Erva Gökkaya (reyyannerva) | #58 (4), #61 (3), #62 (3), #64 (3), #66 (3), #68 (4), #70 (3), #72 (2), #74 (2) | 27 | G-05 (1), G-07 (1), G-08 ek (2), G-11 (1), G-13 (1), **G-01 backend (3)** | **36** |
| Merve Çaloğlu (mervecaloglu) | #59 (3), #60 (3), #63 (3), #65 (3), #67 (3), #69 (4), #71 (3), #73 (2), #75 (2) | 26 | G-04 (1), G-10 (2), G-12 (1), G-14 (2), **G-01 arayüz (2)** | **34** |

**Değerlendirme:** Mevcut atamalar dengelidir (27 / 26). Tek büyük atanmamış iş (G-01, PDF raporu) tek bir
kişiye verilirse fark 4–6 puana çıkar. Bu nedenle ikiye bölünmesi önerilir: backend rapor/PDF servisi ve
API reyyannerva'ya, bölüm seçimi arayüzü, indirme ve E2E mervecaloglu'ya (Hafta 2'de rapor ekranlarını
tasarlayan kişi, #25). Zor teknik işler (runner güven sınırı, dağıtım güvenliği, nihai değerlendirme) iki
kişiye dağılmış durumdadır. **Bu öneri ekip onayı gerektirir; atamalar değiştirilmemiştir.**

**Ekip kararı (2026-12-04, S2):** G-01 için yeni issue açılacak; haftalık çalışma modeli gereği kişi bazlı bölme
yapılmayacak, ilgili haftanın sorumlusu tamamlayacak. Yukarıdaki bölme önerisi bu kararla geçerliliğini yitirmiştir.

## 3. Nihai değerlendirme ilkesi

Model/istem ayarı ve hata düzeltme yalnızca geliştirme ve kontrollü kümelerle yapılır. Mühürlü küme
geliştirme veya ayar için kullanılmaz; nihai koşu ürün dondurulduktan sonra bir kez yapılır (#67 ve #69
issue metinleriyle uyumlu).
