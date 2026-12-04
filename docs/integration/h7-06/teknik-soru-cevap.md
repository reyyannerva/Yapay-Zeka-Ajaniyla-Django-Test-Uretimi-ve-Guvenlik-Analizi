# Olası Sorular ve Yanıtlar (H7-06)

**S: Testlerin beklenen sonucu nereden geliyor? Uygulama hatalıysa test de hatalı davranışı doğru kabul etmez mi?**
Y: Beklenen sonuç kaynak koddan değil, projeye ayrı yüklenen bağımsız referans JSON'undan gelir (İST-03).
AST yalnızca uç noktayı ve yöntemi bulur; "hangi rol hangi yanıtı almalı" bilgisi referanstadır. Bu yüzden
DST-04'te uygulama başka kullanıcıya 200 dönerken test 403 bekler ve FAIL verir; bu gerçek bir kusurdur.

**S: AST analizi hedef kodu çalıştırıyor mu?**
Y: Hayır. Python `ast` ile statik çözümleme yapılır; `import`, `eval` veya `django.setup` yoktur (testle
denetlenir). Çözülemeyen yapılar belirsizlik koduyla raporlanır, tahmin edilmez.

**S: Üç yöntemin farkı ne, hangisi daha iyi?**
Y: Kural tabanlı yöntem deterministiktir. Doğrudan LLM, testi modele yazdırır. Hibrit yöntem LLM adayını kullanır;
aday yürütülemiyorsa kural tabanlı eşdeğerini koyar. Kontrollü 34 vakalık karşılaştırmada (H7-05 sonrası) sonuçlar
şöyledir: kural tabanlı 34/34, LLM 16/34 (küçük yerel model `qwen2.5-coder:1.5b`), hibrit 27/34. Bu küçük bir
geliştirme karşılaştırmasıdır; genel üstünlük iddiası değildir.

**S: LLM çalışmazsa ne olur?**
Y: Fallback açıksa kural tabanlı yönteme geçilir. İstenen yöntem, kullanılan yöntem ve hata nedeni kaydedilir ve
arayüzde açıkça gösterilir. Fallback kapalıysa analiz güvenli bir hata koduyla `FAILED` olur. Sahte LLM sonucu
üretilmez.

**S: Docker sandbox ne kadar güvenli?**
Y: Container ağsız, root olmayan kullanıcıyla ve salt okunur dosya sistemiyle çalışır. Yetkileri düşürülmüştür;
CPU, bellek, PID ve süre sınırları vardır. Docker soketi ve gizli değer aktarılmaz, iş bitince kaynaklar
temizlenir. Bunlar gerçek Docker testleriyle her PR'da doğrulanır. **Mutlak izolasyon iddia etmiyoruz.** Sonuç
protokolü test süreciyle aynı süreçte çalışır, bu yüzden kötü niyetli bir hedef sonucu bozmaya çalışabilir. Bunu
tutarlılık denetimleriyle kısmen yakalıyoruz; tam çözüm #114'te (Hafta 9).

**S: ETA nasıl hesaplanıyor?**
Y: Tamamlanan testlerin gerçek sürelerinden hesaplanır. Yeterli veri yokken "hesaplanamıyor" gösterilir.
Uydurulmuş bir animasyon yoktur.

**S: "Doğrulanmış" ve "olası" bulgu farkı ne?**
Y: Doğrulanmış (VERIFIED) bulgunun gerçek kanıtı vardır. Örnek: referans 403 beklerken izole yürütmede 2xx
gözlenmesi, ya da sandbox içinde `check --deploy` uyarısı. Statik araç uyarıları (Bandit, AST) olası veya belirsiz
kalır. Güven sınıfı önem derecesinden ayrıdır.

**S: F1 ≥ 0,80 hedefine ulaştınız mı?**
Y: MVP öncesi H3-06 baseline'ında F1 = 0,80 (n=18, 3 pozitif) ve geliştirme deneylerinde 1,00 ölçüldü.
**Nihai bağımsız değerlendirme henüz yapılmadı** (Hafta 9–10). H3-03 kümesi daha önce kullanıldığı ve içeriği
açık olduğu için nihai değerlendirmede temiz bir küme kullanılacak. H7-05'teki F1 = 1,00 bulgu düzeyinde ayrı bir
ölçümdür, hedefle aynı tanım değildir.

**S: Sürpriz girdi testleri neyi gösterdi?**
Y: Geliştirme projelerinde görünmeyen sorunları ortaya çıkardı. Örneğin fonksiyon view tabanlı projede hiç test
üretilmiyordu ve proje referansından güvenlik bulgusu çıkmıyordu. 90 senaryonun 89'u değerlendirildi; başarı
60/89'du (%67,42). H7-05 düzeltmelerinden sonra 83/89 oldu (%93,26), hiçbir senaryo gerilemedi.

**S: 16 isterin kaçı tamam?**
Y: Bağımsız teknik inceleme sonrası 7'si tamamlandı, 9'u kısmen tamamlandı; başlanmayan yok. Kısmen tamamlanan
isterlerde eksik kalanlar şunlar: PDF rapor, Docker Compose kurulumu, gövdeli girdi doğrulama senaryoları,
sağlayıcı çeşitliliği (Gemini) ve kayıt/ölçüm ayrıntıları. Tablo ekip tarafından gözden geçirilip
onaylandı (#55, AC11).

**S: PDF rapor indirebilir miyiz?**
Y: Hayır, henüz yok. Rapor sekmesi bunu açıkça söyler. DEMO ekranındaki JSON indirme yalnızca örnek veridir.
Seçilebilir bölümlü PDF rapor için Hafta 8–9 görevi önerildi.

**S: Herhangi bir Django projesini analiz edebilir mi?**
Y: Hayır. Desteklenen yapılar Django fonksiyon/sınıf view'ları, DRF APIView, generic view ve ViewSet'tir. Dinamik
URL, çalışma zamanında belirlenen izinler ve özel router davranışları sınırlıdır ve belirsiz olarak raporlanır.
Sandbox yalnızca sabit bir bağımlılık kümesi içerir.
