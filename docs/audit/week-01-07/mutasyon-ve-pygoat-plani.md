# Mutasyon Testi ve PyGoat Planı (mutasyon uygulandı; PyGoat uyumluluk taraması yapıldı)

## Mutasyon (hedef ≥ %50)

- **Hedef modüller:** kontrollü fixture'ların view ve permission modülleri (destek, ekipman, sample_app).
- **Mutant işleçleri (erişim odaklı):** izin sınıfını kaldır/zayıflat; sahiplik koşulunu tersine çevir;
  `get_queryset` filtresini kaldır; durum kodunu değiştir; `is_staff` kontrolünü düşür; doğrulama zorunluluğunu
  kaldır. Küçük, kendi yazdığımız AST dönüştürücüsü; genel araç (mutmut) isteğe bağlı karşılaştırma.
- **Eşdeğer mutant ayıklama:** her mutant için "gözlemlenebilir HTTP davranışı değişiyor mu" elle işaretlenir;
  gerekçe kaydedilir.
- **Ölçüm:** özgün projede PASS olan testler mutanta karşı çalıştırılır; en az biri FAIL → öldürüldü. ERROR
  öldürme sayılmaz.
- **Yürütme:** mevcut Docker sandbox; her mutant ayrı proje kopyası; CI'da matris.
- **Raporlama:** yöntem bazında (RB, LLM, hibrit) öldürülen/eşdeğer olmayan.
- **Çaba:** harness 3–4 gün; mutant etiketleme 2 gün.

## PyGoat

- **Sabitleme:** belirli commit; depoya kopyalanmaz (CI'da klonlanır), lisans korunur.
- **Uyumluluk riski:** PyGoat şablon tabanlı Django view'ları kullanır; ürün DRF/HTTP durum kodu odaklıdır.
  Sandbox yalnızca sabit bağımlılık kümesi içerir. İlk adım: AST ve sandbox'ta **uyumluluk taraması** (analiz,
  yükleme, toplama) — senaryo yazmadan önce.
- **Senaryo seçimi:** erişim kontrolü ve kimlik doğrulama laboratuvarlarından durum koduyla gözlemlenebilenler.
  Gözlemlenemeyenler kapsam dışı olarak raporlanır.
- **Etiketleme:** nihai protokole uygun; PyGoat modüllerinin bir kısmı geliştirmede, bir kısmı yalnızca nihai
  değerlendirmede.
- **Güvenlik:** yalnızca izole sandbox/CI; ağ kapalı.
- **Çaba:** uyumluluk taraması 1–2 gün; senaryo ve etiketler 3 gün.

## PyGoat uyumluluk taraması (Faz D, yapıldı — yalnızca statik)

- **Sabitleme:** `adeyosemanputra/pygoat` @ `2aa4cc14f251e4a780e94e200aed6b36a5b15c21` (MIT). Kaynak depoya
  kopyalanmadı; yalnızca denetim makinesinde D: üzerine sığ alındı. **Hiçbir kod çalıştırılmadı.** Ürünün AST
  analizi hedefi import etmez (`ast.parse`).
- **AST (ürünün `analyze_files`'ı, 340 dosya):** ayar modülü `pygoat.settings`, kök URLconf `pygoat.urls` gözlendi;
  durum `partial`. 38 uç nokta / 41 işlem (GET 34, POST 5, PUT 1, DELETE 1); 37 Django fonksiyon görünümü, 1 sınıf
  görünümü, DRF yok. 5 çözümlenemeyen (allauth, admin ve `django.contrib.auth` URL'leri). Kimlik/yetki kanıtı 41
  işlemin 38'inde `unknown` (yetki görünüm içinde koşullu denetleniyor; dekoratör/permission sınıfı yok).
- **Engeller (ürünü değiştirmeden çalıştırma):**
  1. Sandbox imajı yalnızca Django 5.2.19, DRF 3.18.3, pytest; PyGoat `INSTALLED_APPS` içinde `crispy_forms`,
     `crispy_bootstrap4`, `allauth` ister ve Django 4.2'ye sabitlidir → sandbox'ta `django.setup()` başarısız olur,
     her test toplama hatası verir.
  2. Fixture verisi yok → ürün rol senaryosu kullanıcısını seçemez (`MISSING_SCENARIO_DATA`).
  3. Yanıtlar çoğunlukla HTML/yönlendirme (200/302); güvenlik davranışı durum koduyla kısmen gözlemlenir.
- **Kontrollü değerlendirme için gereken sapmalar (hedef kodu değiştirmeden):** (a) yalnızca deney için türetilmiş,
  çalışma anında yine ağsız sandbox imajı (PyGoat'ın sabit sürümlü bağımlılıkları); (b) dışarıdan sağlanan,
  hash'i kaydedilen kullanıcı fixture'ı (yalnızca veri); (c) oturum tabanlı görünümler için referans beklentileri
  (302/200/403) lab açıklamalarından, hedef gözlemlenmeden yazılır. Her sapma koşu kaydına yazılır.
- **Durum:** ~20 senaryoluk kontrollü PyGoat koşusu bu denetimde **yapılmadı**. Tahmini çaba: imaj ve fixture
  1 gün, etiketleme 2 gün. PyGoat modüllerinin bir kısmı nihai küme için ayrılmalıdır
  ([nihai-kume-protokolu.md](nihai-kume-protokolu.md)); geliştirmede kullanılan modüller nihai kümeye giremez.
