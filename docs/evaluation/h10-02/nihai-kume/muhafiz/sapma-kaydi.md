# Sapma kaydı

Kılavuz Sürüm 2 §7.1 ve nihai küme protokolü gereği tutulur. Kapsam:
- hazırlık sırasında onaylı tasarımdan ve kılavuzdan sapmalar,
- atlanan senaryolar,
- altyapı kaynaklı tekrar koşular,
- çapraz kontrol sonrası etiket değişiklikleri.

Nihai koşudan sonra etiket değişmez. Bu dosyaya yalnızca kayıt eklenir; mevcut kayıt silinmez.

| # | Tarih | Tür | Açıklama | Gerekçe | Onay |
|---|---|---|---|---|---|
| S1 | 2026-12-30 | Tasarım | Uygulama 1'de ilk öneride yer alan kategori ayrıntı ucu (`/api/kategoriler/{id}/`) kaldırıldı; yerine `/api/beyanlar/{id}/gonder/` geldi. Kategori silme senaryosu (önerilen BFLA) yerine `ozet` (BFLA) ve `gonder` (BOLA) senaryoları kondu. | Uç nokta kotası (uygulama başına 4–6); iş akışının gerçekçiliği | Muhafız, T3 (2026-12-30) |
| S2 | 2026-12-30 | Kılavuz §7 | Değerlendirme girdileri ve gizli etiketler iki ayrı şifreli arşivde tutulacak; ikisi aynı köke açılınca §7.1 yapısı oluşur. | Prompt gereği fiziksel ayrım | Muhafız, Ç1-b |
| S3 | 2026-12-30 | Kılavuz §7.3 | Depoya eklenecek hash dosyasında nötr klasör adları, arşiv hash'leri ve proje ağaç hash'leri bulunacak; dosya başına manifest arşivin içinde kalacak. | Uygulama ve modül adlarının geliştirme tarafına açılmaması | Muhafız, Ç2-b |
| S4 | 2026-12-30 | Kılavuz §7.3 | Hash dosyasını depoya muhafız ekleyecek; ajanın depoya erişimi yok. | İzolasyon | Muhafız, Ç3 |
| S5 | 2026-12-30 | Kılavuz Sürüm 2 | Sürüm 2'nin ek kuralları (beşli benzersizliği, tek birincil tür, §6.6 tekrar kontrolü, sapma kaydı, applicable tanımı) mevcut tasarıma uygulandı. Düzeltme gerektiren senaryo çıkmadı; birincil tür gerekçeleri `kusur-listesi.md` dosyasına yazıldı. | Kılavuz güncellemesi | Tasarım değişmedi; ek onay gerekmedi |

| S6 | 2026-12-30 | Kalite kontrol düzeneği | Hazırlık sırasında çalıştırılan kontrolde (93 kontrolün 91'i geçti) iki hata çıktı. (a) Uygulama 2 yoklamasında gerçek HTTP kanalında `WinError 10053` oluştu. Neden: Windows'ta wsgiref, gövde okunmadan dönen 401/403 yanıtlarında soketi sıfırlıyordu. Çözüm: yoklama sunucusu gövdeyi uygulamaya iletmeden önce tamamen okuyor. (b) Uygulama 3 tekrarlanabilirlik karşılaştırmasında fark çıktı. Neden: yeni eklenen satırların `timezone.now` ile yazılan `olusturulma`/`kayit_tarihi` zaman damgası. Çözüm: yalnızca bu iki zaman damgası alanı karşılaştırma dışında bırakıldı. Uygulama kodu, senaryolar ve etiketler değişmedi. Regresyon koşusunda 100 kontrolün 100'ü geçti. | Düzenek hatası; etiketlerle ilgisi yok | Gerekmedi (etiket ve tasarım değişmedi) |
| S7 | 2026-12-30 | Kılavuz §3.8 / §9 | Muhafız, 45 senaryonun doğrulamasının ajan tarafından yapılmasını ve "yapay zekâ destekli doğrulama" olarak kaydedilmesini istedi. Bu kayıt `inceleme/yz-dogrulama.csv` dosyasında tutuluyor (45/45 tutarlı) ve **insan onayı değildir**. Kılavuz her etiketin muhafızca onaylanmasını şart koşuyor. Bu şart değişmedikçe ya da muhafız `onaylar.csv` dosyasını kaydetmedikçe nihai mühürleme kilitli kalır (`muhurle.ps1` onaysız çalışmaz). Arşiv içeriği ve mühür öncesi kontroller onaysız hazırlık kipinde tamamlandı. | Muhafız talebi; insan onayı uydurulmadı | Açık: muhafız onayı ya da ekip kararı |
| S8 | 2026-12-30 | Protokol (kılavuz §3.8 / §9) | Ekip (Reyyan ve Merve) protokol değişikliğini onayladı: senaryo başına insan etiket onayı yerine yapay zekâ destekli doğrulama yapılacak; insan doğrulaması Merve'nin dondurma sonrası ≥ %25 çapraz kontrolü olacak. Yapay zekâ doğrulaması 45/45 tutarlı, değiştirilen etiket 0. İnsan etiket onayı kaydı (`onaylar.csv`) oluşturulmadı. Mühürleme, ekip onaylı yapay zekâ doğrulama kipinde yapılır. | Ekip kararı | Reyyan ve Merve (muhafızın oturumdaki bildirimi), `protokol-degisikligi.md` |
| S9 | 2026-12-30 | Paketleme (S2 ve S3'ün yerine geçer) | Ekibin nihai iş akışı kuralları (Merve) gereği: nihai koşuda tek `nihai-kume.7z` arşivi kullanılır; her uygulama klasöründe `proje/` (`manage.py`), `gereksinim.md`, `reference.json`, `ground_truth.json` bulunur. `nihai-kume-hash.json`, arşivdeki bütün dosyaları `yol` ve `sha256` kayıtlarıyla kapsar (kontrol raporu, yapay zekâ doğrulama raporu ve sapma kaydı dahil); arşivde manifest dışı dosya bulunmaz. Ç1-b (iki arşiv) ve Ç2-b (nötr dış manifest) kararlarının yerini alır. **Bilinen sonuç:** dosya yolları (Django proje ve uygulama klasör adları dahil) depoya eklenecek manifestte görünür. Dosya içerikleri, uç noktalar ve etiketler görünmez. Senaryo, uygulama davranışı ve etiket değişmedi. | Ekip kararı | Muhafızın oturumdaki bildirimi (Merve'nin kuralları) |
| S10 | 2026-12-30 | Mühürleme düzeneği (altyapı) | İlk mühürleme denemesinde arşiv oluştu, ancak doğrulama adımı "Cannot open encrypted archive. Wrong password?" hatasıyla (7-Zip çıkış kodu 2) durdu. Hash dosyası oluşmadı. Neden: `muhurle.ps1` açma adımında `7z x -p` kullanıyordu; 7-Zip 23.01'de değersiz `-p` boş parola anlamına gelir ve parola sormaz. Doğrulanmamış arşiv silindi; hazırlık klasörü ve içeriği değişmedi. Düzeltme: betik parolayı kendisi iki kez gizli olarak soruyor ve 7-Zip'e oluşturma ve açma adımlarında standart girdiden veriyor (komut satırına, dosyaya veya günlüğe yazılmıyor). Ayrıca parolasız listelemenin reddedildiğini denetliyor ve herhangi bir hata olursa doğrulanmamış arşivi kendisi siliyor. AES-256 ve `-mhe=on` korunuyor. Atılacak bir parolayla yalıtılmış kopyada sınandı: 88/88 dosya eşleşti; yanlış ve boş parola reddedildi; kısa parola ve değiştirilmiş dosya durumunda arşiv bırakılmadı. Senaryo, etiket ve uygulama dosyaları değişmedi. | Düzenek hatası; nihai koşu öncesi | Gerekmedi (içerik ve etiket değişmedi) |

## Atlanan senaryolar

Yok. 45 senaryonun tamamı `applicable: true` (hepsi HTTP isteğiyle gözlemlenebilir).

## Altyapı kaynaklı tekrar koşular

Henüz nihai koşu yapılmadı.

## Çapraz kontrol sonrası etiket değişiklikleri

Henüz çapraz kontrol yapılmadı.
