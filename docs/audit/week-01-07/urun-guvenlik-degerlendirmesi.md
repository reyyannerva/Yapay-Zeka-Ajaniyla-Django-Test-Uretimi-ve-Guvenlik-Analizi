# Ürün, Backend, Frontend, Güvenlik ve Dağıtım Değerlendirmesi

Yöntem: mevcut testler ve CI kanıtı (H7-04/H7-06) ile bu denetimdeki hedefli kod kontrolleri. Tam bir sızma
testi veya erişilebilirlik denetimi yapılmadı.

| Alan | Güçlü | Açık / risk |
|---|---|---|
| AST | Statik; beş metot; belirsizlik kodları | Router kökü; modelsiz sahiplik; slug rotalarında kaynak eşleme yalnızca `pk` ile (F-009) |
| Üretim | Üç yöntem; fallback atfı; kural tabanlı güçlü | LLM: rota hatası (düzeltildi), istemde tüm rolleri anlatan davranış metni (F-003), gövdeli senaryo yok |
| Doğrulama/düzeltme | Referans uyumu; tek düzeltme | Güvenlik politikası yok (F-004); `assert in [..]` biçimleri reddediliyor (doğru davranış) |
| Backend/DB | Sahiplik 404, kilit, JWT, SMTP, idempotentlik testleri; 1083+ test | Bağımlılıkların çoğu sürüm aralıklı (14 paketin 4'ü sabit) — tekrarlanabilirlik (F-010) |
| Yükleme güvenliği | Boyut, sıkıştırma oranı, derinlik, giriş sayısı sınırları | — |
| API sınırları | Giriş, yükleme, analiz için hız sınırı | — |
| Üretim ayarları | DEBUG varsayılan kapalı; güvenli çerez/HSTS üretimde açık | Compose yok |
| Sandbox | Ağsız, root olmayan, salt okunur, sınırlar, soket yok | Süreç içi sonuç protokolü (#114) |
| LLM güvenliği | Hedef kaynak kodu modele gitmez; yalnızca yapılandırılmış alanlar | Referans metni ve hedef alan adları isteme girer (dolaylı istem enjeksiyonu yüzeyi); üretilen kod politikasız yürütülür (F-004) |
| Veri gizliliği | Gizli değer maskeleme testleri | Politika belgesi yok (İST-11) |
| Frontend | Gerçek API ekranları; demo ayrı rotada; durum/hata ekranları; 4 genişlikte taşma testi | Rapor sekmesi boş; erişilebilirlik ölçülmedi; Figma rapor ekranları yok |
| Raporlama | — | PDF/JSON dışa aktarım, metrik gösterimi, kapsam bilgisi yok |
| İzlenebilirlik | Çalışma, model çağrısı, token, gecikme | Commit/sürüm yok; CPU/bellek yok |
| Dağıtım | CI tekrarlanabilir | Compose, canlı bağlantı, log altyapısı Hafta 8 |
| Depo hijyeni | — | `.pyc` dosyaları izleniyor; kök `.gitignore` yok (ekip kararıyla Hafta 8) |

## Ürün hazırlığı

Ana akış gösterilebilir ve test edilebilir durumda (H7-06). "Teslim edilebilir ürün" için eksikler: raporlama,
dağıtım, LLM yolunun güvenilirliği, nihai değerlendirme ve mutasyon ölçümü.
