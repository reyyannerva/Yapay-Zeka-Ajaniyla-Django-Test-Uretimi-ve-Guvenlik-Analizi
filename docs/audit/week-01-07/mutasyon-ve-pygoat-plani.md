# Mutasyon Testi ve PyGoat Planı (plan; uygulanmadı)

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
