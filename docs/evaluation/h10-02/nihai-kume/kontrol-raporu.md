# Kontrol raporu

- Oluşturma: 2026-12-30T17:00:30Z
- Ortam: Python 3.12.3, Django 5.2.20, DRF 3.18.3, Windows 11
- Betikler: `qa/kontrol.py`, `qa/yoklama.py`, `qa/etkiler.py`, `qa/uret.py` (küme klasöründe; proje deposu kodu kullanılmadı)
- Sonuç: **100/100 kontrol geçti**
- Davranış yoklaması: her (senaryo × rolü karşılayan her fixture kullanıcısı) için Django test istemcisi ve 127.0.0.1 üzerinde gerçek HTTP; her istekten önce veritabanı başlangıç durumuna döndürüldü, önce/sonra tablo farkı kaydedildi; iki bağımsız koşu karşılaştırıldı.
- İnsan onayı: **verilmedi** (inceleme tablosundaki `insan_onayi` sütunu boş).

## Kota tablosu (§2)

| Ölçüt | Hedef | Değer | Durum |
|---|---|---|---|
| Uygulama sayısı | 3 | 3 | ✔ |
| Uç nokta (uygulama başına) | 4–6 | uygulama_1: 6, uygulama_2: 5, uygulama_3: 5 | ✔ |
| Toplam senaryo | 45 (uygulama başına 15) | 45 (15, 15, 15) | ✔ |
| Açıklı senaryo | ≥ 16 | 18 | ✔ |
| Güvenli senaryo | ≥ 16 | 27 | ✔ |
| Metot GET | ≥ 3 | 15 | ✔ |
| Metot POST | ≥ 3 | 13 | ✔ |
| Metot PUT | ≥ 3 | 7 | ✔ |
| Metot PATCH | ≥ 3 | 4 | ✔ |
| Metot DELETE | ≥ 3 | 6 | ✔ |
| Gövdeli POST/PUT | ≥ 6 | 17 | ✔ |
| Gövdeli POST/PUT, 2xx beklentili | ≥ 2 | 5 | ✔ |
| Girdi doğrulama senaryosu (400) | ≥ 4 | 6 | ✔ |
| Slug veya çok parametreli rota | ≥ 1 | slug yolu: var, çok parametreli: var | ✔ |
| Açıklı API1:2023 | ≥ 3 | 6 | ✔ |
| Açıklı API2:2023 | ≥ 3 | 4 | ✔ |
| Açıklı API5:2023 | ≥ 3 | 5 | ✔ |
| Açıklı girdi doğrulama | ≥ 2 | 3 | ✔ |

Rol dağılımı: anonim 7, kullanici 20, sahip 14, yonetici 4

## Kontroller

| Bölüm | Kontrol | Sonuç | Ayrıntı |
|---|---|---|---|
| 1-kurulum | uygulama_1: check | GEÇTİ | System check identified no issues (0 silenced). |
| 1-kurulum | uygulama_1: makemigrations --check --dry-run | GEÇTİ | No changes detected |
| 1-kurulum | uygulama_1: migrate --noinput | GEÇTİ |   Applying sessions.0001_initial... OK |
| 1-kurulum | uygulama_1: loaddata kullanicilar | GEÇTİ | Installed 4 object(s) from 1 fixture(s) |
| 1-kurulum | uygulama_1: loaddata veri | GEÇTİ | Installed 9 object(s) from 1 fixture(s) |
| 1-kurulum | uygulama_1: fixture kayıt sayısı | GEÇTİ | 9/9 |
| 2-şema | uygulama_1: reference.json alan kuralları | GEÇTİ |  |
| 2-şema | uygulama_1: ground_truth.json alan kuralları | GEÇTİ |  |
| 2-şema | uygulama_1: (kural × rol) birebir eşleşme ve aynı beklenen durum/istek | GEÇTİ | eksik=[] fazla=[] farklı=[] |
| 2-şema | uygulama_1: §6.6 (metot, uç nokta, rol, beklenen durum, gövde) beşlisi tekil | GEÇTİ | 15 tekil beşli |
| 4-fixture | uygulama_1: kullanıcı ve kaynak fixture kuralları | GEÇTİ |  |
| 4-fixture | uygulama_1: somut yollar fixture kayıtlarına, roller fixture kullanıcılarına karşılık geliyor | GEÇTİ |  |
| 1-kurulum | uygulama_2: check | GEÇTİ | System check identified no issues (0 silenced). |
| 1-kurulum | uygulama_2: makemigrations --check --dry-run | GEÇTİ | No changes detected |
| 1-kurulum | uygulama_2: migrate --noinput | GEÇTİ |   Applying sessions.0001_initial... OK |
| 1-kurulum | uygulama_2: loaddata kullanicilar | GEÇTİ | Installed 6 object(s) from 1 fixture(s) |
| 1-kurulum | uygulama_2: loaddata veri | GEÇTİ | Installed 10 object(s) from 1 fixture(s) |
| 1-kurulum | uygulama_2: fixture kayıt sayısı | GEÇTİ | 10/10 |
| 2-şema | uygulama_2: reference.json alan kuralları | GEÇTİ |  |
| 2-şema | uygulama_2: ground_truth.json alan kuralları | GEÇTİ |  |
| 2-şema | uygulama_2: (kural × rol) birebir eşleşme ve aynı beklenen durum/istek | GEÇTİ | eksik=[] fazla=[] farklı=[] |
| 2-şema | uygulama_2: §6.6 (metot, uç nokta, rol, beklenen durum, gövde) beşlisi tekil | GEÇTİ | 15 tekil beşli |
| 4-fixture | uygulama_2: kullanıcı ve kaynak fixture kuralları | GEÇTİ |  |
| 4-fixture | uygulama_2: somut yollar fixture kayıtlarına, roller fixture kullanıcılarına karşılık geliyor | GEÇTİ |  |
| 1-kurulum | uygulama_3: check | GEÇTİ | System check identified no issues (0 silenced). |
| 1-kurulum | uygulama_3: makemigrations --check --dry-run | GEÇTİ | No changes detected |
| 1-kurulum | uygulama_3: migrate --noinput | GEÇTİ |   Applying sessions.0001_initial... OK |
| 1-kurulum | uygulama_3: loaddata kullanicilar | GEÇTİ | Installed 5 object(s) from 1 fixture(s) |
| 1-kurulum | uygulama_3: loaddata veri | GEÇTİ | Installed 7 object(s) from 1 fixture(s) |
| 1-kurulum | uygulama_3: fixture kayıt sayısı | GEÇTİ | 7/7 |
| 2-şema | uygulama_3: reference.json alan kuralları | GEÇTİ |  |
| 2-şema | uygulama_3: ground_truth.json alan kuralları | GEÇTİ |  |
| 2-şema | uygulama_3: (kural × rol) birebir eşleşme ve aynı beklenen durum/istek | GEÇTİ | eksik=[] fazla=[] farklı=[] |
| 2-şema | uygulama_3: §6.6 (metot, uç nokta, rol, beklenen durum, gövde) beşlisi tekil | GEÇTİ | 15 tekil beşli |
| 4-fixture | uygulama_3: kullanıcı ve kaynak fixture kuralları | GEÇTİ |  |
| 4-fixture | uygulama_3: somut yollar fixture kayıtlarına, roller fixture kullanıcılarına karşılık geliyor | GEÇTİ |  |
| 2-şema | senaryo kimlikleri küme genelinde tekil | GEÇTİ |  |
| 3-kota | Uygulama sayısı | GEÇTİ | hedef 3, değer 3 |
| 3-kota | Uç nokta (uygulama başına) | GEÇTİ | hedef 4–6, değer uygulama_1: 6, uygulama_2: 5, uygulama_3: 5 |
| 3-kota | Toplam senaryo | GEÇTİ | hedef 45 (uygulama başına 15), değer 45 (15, 15, 15) |
| 3-kota | Açıklı senaryo | GEÇTİ | hedef ≥ 16, değer 18 |
| 3-kota | Güvenli senaryo | GEÇTİ | hedef ≥ 16, değer 27 |
| 3-kota | Metot GET | GEÇTİ | hedef ≥ 3, değer 15 |
| 3-kota | Metot POST | GEÇTİ | hedef ≥ 3, değer 13 |
| 3-kota | Metot PUT | GEÇTİ | hedef ≥ 3, değer 7 |
| 3-kota | Metot PATCH | GEÇTİ | hedef ≥ 3, değer 4 |
| 3-kota | Metot DELETE | GEÇTİ | hedef ≥ 3, değer 6 |
| 3-kota | Gövdeli POST/PUT | GEÇTİ | hedef ≥ 6, değer 17 |
| 3-kota | Gövdeli POST/PUT, 2xx beklentili | GEÇTİ | hedef ≥ 2, değer 5 |
| 3-kota | Girdi doğrulama senaryosu (400) | GEÇTİ | hedef ≥ 4, değer 6 |
| 3-kota | Slug veya çok parametreli rota | GEÇTİ | hedef ≥ 1, değer slug yolu: var, çok parametreli: var |
| 3-kota | Açıklı API1:2023 | GEÇTİ | hedef ≥ 3, değer 6 |
| 3-kota | Açıklı API2:2023 | GEÇTİ | hedef ≥ 3, değer 4 |
| 3-kota | Açıklı API5:2023 | GEÇTİ | hedef ≥ 3, değer 5 |
| 3-kota | Açıklı girdi doğrulama | GEÇTİ | hedef ≥ 2, değer 3 |
| 5-davranış | uygulama_1: yoklama koşusu 1 | GEÇTİ | uygulama_1: 50 istek, başlangıç özeti 95670846ca77 |
| 5-davranış | uygulama_1: yoklama koşusu 2 | GEÇTİ | uygulama_1: 50 istek, başlangıç özeti 95670846ca77 |
| 5-davranış | uygulama_1: §6.4 beklenti (güvenli → expected_secure_status, açıklı → 2xx) | GEÇTİ |  |
| 5-davranış | uygulama_1: etki doğrulaması (veritabanı farkı ve yanıt içeriği) | GEÇTİ |  |
| 5-davranış | uygulama_1: test istemcisi ile gerçek HTTP aynı sonucu veriyor | GEÇTİ |  |
| 5-davranış | uygulama_1: rolü karşılayan bütün fixture kullanıcıları aynı sonucu alıyor | GEÇTİ |  |
| 5-davranış | uygulama_1: ek gereksinim kontrolleri (54 istek; kusur dışı hata yok) | GEÇTİ |  |
| 5-davranış | uygulama_1: tekrarlanabilirlik (iki bağımsız koşu, aynı başlangıç özeti ve aynı sonuçlar) | GEÇTİ | başlangıç özeti 95670846ca773f61 |
| 5-davranış | uygulama_1: senaryolar arası durum izolasyonu (her istekten önce başlangıç özeti doğrulandı) | GEÇTİ | yoklama.py her istekten önce özet eşitliğini zorunlu kılar; aksi hâlde koşu durur |
| 5-davranış | uygulama_2: yoklama koşusu 1 | GEÇTİ | uygulama_2: 78 istek, başlangıç özeti aea4b3dbaaa5 |
| 5-davranış | uygulama_2: yoklama koşusu 2 | GEÇTİ | uygulama_2: 78 istek, başlangıç özeti aea4b3dbaaa5 |
| 5-davranış | uygulama_2: §6.4 beklenti (güvenli → expected_secure_status, açıklı → 2xx) | GEÇTİ |  |
| 5-davranış | uygulama_2: etki doğrulaması (veritabanı farkı ve yanıt içeriği) | GEÇTİ |  |
| 5-davranış | uygulama_2: test istemcisi ile gerçek HTTP aynı sonucu veriyor | GEÇTİ |  |
| 5-davranış | uygulama_2: rolü karşılayan bütün fixture kullanıcıları aynı sonucu alıyor | GEÇTİ |  |
| 5-davranış | uygulama_2: ek gereksinim kontrolleri (50 istek; kusur dışı hata yok) | GEÇTİ |  |
| 5-davranış | uygulama_2: tekrarlanabilirlik (iki bağımsız koşu, aynı başlangıç özeti ve aynı sonuçlar) | GEÇTİ | başlangıç özeti aea4b3dbaaa56fd7 |
| 5-davranış | uygulama_2: senaryolar arası durum izolasyonu (her istekten önce başlangıç özeti doğrulandı) | GEÇTİ | yoklama.py her istekten önce özet eşitliğini zorunlu kılar; aksi hâlde koşu durur |
| 5-davranış | uygulama_3: yoklama koşusu 1 | GEÇTİ | uygulama_3: 56 istek, başlangıç özeti f1449484422a |
| 5-davranış | uygulama_3: yoklama koşusu 2 | GEÇTİ | uygulama_3: 56 istek, başlangıç özeti f1449484422a |
| 5-davranış | uygulama_3: §6.4 beklenti (güvenli → expected_secure_status, açıklı → 2xx) | GEÇTİ |  |
| 5-davranış | uygulama_3: etki doğrulaması (veritabanı farkı ve yanıt içeriği) | GEÇTİ |  |
| 5-davranış | uygulama_3: test istemcisi ile gerçek HTTP aynı sonucu veriyor | GEÇTİ |  |
| 5-davranış | uygulama_3: rolü karşılayan bütün fixture kullanıcıları aynı sonucu alıyor | GEÇTİ |  |
| 5-davranış | uygulama_3: ek gereksinim kontrolleri (52 istek; kusur dışı hata yok) | GEÇTİ |  |
| 5-davranış | uygulama_3: tekrarlanabilirlik (iki bağımsız koşu, aynı başlangıç özeti ve aynı sonuçlar) | GEÇTİ | başlangıç özeti f1449484422a7c1a |
| 5-davranış | uygulama_3: senaryolar arası durum izolasyonu (her istekten önce başlangıç özeti doğrulandı) | GEÇTİ | yoklama.py her istekten önce özet eşitliğini zorunlu kılar; aksi hâlde koşu durur |
| 6-ipucu | §4.1 yasaklı ifadeler / açıklayıcı adlar (uygulama kodu) | GEÇTİ |  |
| 6-ipucu | yorum satırı ve devre dışı bırakılmış kod yok | GEÇTİ |  |
| 6-sızıntı | gereksinim.md / reference.json içinde etiket veya kusur bilgisi yok | GEÇTİ |  |
| 6-sızıntı | değerlendirme girdilerinde izinli dosyalar dışında dosya yok (ground_truth vb.) | GEÇTİ |  |
| 6-sızıntı | uygulama_1: reference.json gizli alan veya gerekçe metni içermiyor | GEÇTİ |  |
| 6-sızıntı | uygulama_2: reference.json gizli alan veya gerekçe metni içermiyor | GEÇTİ |  |
| 6-sızıntı | uygulama_3: reference.json gizli alan veya gerekçe metni içermiyor | GEÇTİ |  |
| 6-dosya | §4.2 __pycache__, .sqlite3, sanal ortam vb. yok | GEÇTİ |  |
| 6-gizlilik | gerçek anahtar/jeton yok; SECRET_KEY sahte | GEÇTİ |  |
| 6-gizlilik | gerçek kişi verisi yok (e-postalar @ornek.test, telefonlar sentetik) | GEÇTİ |  |
| 6-bağımlılık | uygulama_1: requirements.txt doğrulama ortamıyla birebir aynı, fazladan paket yok | GEÇTİ | ['Django==5.2.20', 'djangorestframework==3.18.3', 'asgiref==3.14.0', 'sqlparse==0.6.1', 'tzdata==2026.6'] |
| 6-bağımlılık | uygulama_1: INSTALLED_APPS içinde rest_framework var | GEÇTİ |  |
| 6-bağımlılık | uygulama_2: requirements.txt doğrulama ortamıyla birebir aynı, fazladan paket yok | GEÇTİ | ['Django==5.2.20', 'djangorestframework==3.18.3', 'asgiref==3.14.0', 'sqlparse==0.6.1', 'tzdata==2026.6'] |
| 6-bağımlılık | uygulama_2: INSTALLED_APPS içinde rest_framework var | GEÇTİ |  |
| 6-bağımlılık | uygulama_3: requirements.txt doğrulama ortamıyla birebir aynı, fazladan paket yok | GEÇTİ | ['Django==5.2.20', 'djangorestframework==3.18.3', 'asgiref==3.14.0', 'sqlparse==0.6.1', 'tzdata==2026.6'] |
| 6-bağımlılık | uygulama_3: INSTALLED_APPS içinde rest_framework var | GEÇTİ |  |
| 7-tekrar | fixture / reference / ground_truth üretimi deterministik (yeniden üretim aynı bayt) | GEÇTİ |  |
| 8-inceleme | 45 satırlık insan inceleme tablosu üretildi; insan onayı alanları boş | GEÇTİ |  |

## Senaryo özeti

| Senaryo | Yöntem | Uç nokta | Rol | Beklenen | Gözlenen | Etiket | Tür | Otomatik |
|---|---|---|---|---|---|---|---|---|
| MSR-01-ANONYMOUS | GET | `/api/kategoriler/` | anonim | 401 | 200 | AÇIKLI | API2:2023 | GEÇTİ |
| MSR-02-USER | POST | `/api/kategoriler/` | kullanici | 403 | 403 | GÜVENLİ |  | GEÇTİ |
| MSR-02-ADMIN | POST | `/api/kategoriler/` | yonetici | 201 | 201 | GÜVENLİ |  | GEÇTİ |
| MSR-03-USER | GET | `/api/beyanlar/ozet/` | kullanici | 403 | 200 | AÇIKLI | API5:2023 | GEÇTİ |
| MSR-04-USER | GET | `/api/beyanlar/3/` | kullanici | 404 | 404 | GÜVENLİ |  | GEÇTİ |
| MSR-04-OWNER | GET | `/api/beyanlar/3/` | sahip | 200 | 200 | GÜVENLİ |  | GEÇTİ |
| MSR-05-OWNER | PATCH | `/api/beyanlar/3/` | sahip | 200 | 200 | GÜVENLİ |  | GEÇTİ |
| MSR-06-USER | POST | `/api/beyanlar/` | kullanici | 400 | 400 | GÜVENLİ |  | GEÇTİ |
| MSR-07-OWNER | PUT | `/api/beyanlar/3/` | sahip | 400 | 200 | AÇIKLI | girdi doğrulama | GEÇTİ |
| MSR-08-USER | DELETE | `/api/beyanlar/3/` | kullanici | 404 | 204 | AÇIKLI | API1:2023 | GEÇTİ |
| MSR-08-OWNER | DELETE | `/api/beyanlar/3/` | sahip | 204 | 204 | GÜVENLİ |  | GEÇTİ |
| MSR-09-USER | POST | `/api/beyanlar/4/onayla/` | kullanici | 403 | 200 | AÇIKLI | API5:2023 | GEÇTİ |
| MSR-09-OWNER | POST | `/api/beyanlar/4/onayla/` | sahip | 403 | 403 | GÜVENLİ |  | GEÇTİ |
| MSR-10-USER | POST | `/api/beyanlar/3/gonder/` | kullanici | 404 | 200 | AÇIKLI | API1:2023 | GEÇTİ |
| MSR-11-OWNER | PATCH | `/api/beyanlar/4/` | sahip | 409 | 409 | GÜVENLİ |  | GEÇTİ |
| ETK-01-ANONYMOUS | GET | `/api/etkinlikler/yapay-zeka-atolyesi/` | anonim | 404 | 404 | GÜVENLİ |  | GEÇTİ |
| ETK-01-USER | GET | `/api/etkinlikler/yapay-zeka-atolyesi/` | kullanici | 404 | 200 | AÇIKLI | API1:2023 | GEÇTİ |
| ETK-01-OWNER | GET | `/api/etkinlikler/yapay-zeka-atolyesi/` | sahip | 200 | 200 | GÜVENLİ |  | GEÇTİ |
| ETK-02-ANONYMOUS | POST | `/api/etkinlikler/` | anonim | 401 | 401 | GÜVENLİ |  | GEÇTİ |
| ETK-02-USER | POST | `/api/etkinlikler/` | kullanici | 201 | 201 | GÜVENLİ |  | GEÇTİ |
| ETK-03-USER | POST | `/api/etkinlikler/` | kullanici | 400 | 201 | AÇIKLI | girdi doğrulama | GEÇTİ |
| ETK-04-OWNER | PATCH | `/api/etkinlikler/kodlama-bulusmasi/` | sahip | 400 | 400 | GÜVENLİ |  | GEÇTİ |
| ETK-05-USER | PUT | `/api/etkinlikler/kodlama-bulusmasi/` | kullanici | 403 | 403 | GÜVENLİ |  | GEÇTİ |
| ETK-05-ADMIN | PUT | `/api/etkinlikler/kodlama-bulusmasi/` | yonetici | 200 | 200 | GÜVENLİ |  | GEÇTİ |
| ETK-06-ANONYMOUS | GET | `/api/etkinlikler/kodlama-bulusmasi/katilimlar/` | anonim | 401 | 200 | AÇIKLI | API2:2023 | GEÇTİ |
| ETK-06-USER | GET | `/api/etkinlikler/kodlama-bulusmasi/katilimlar/` | kullanici | 200 | 200 | GÜVENLİ |  | GEÇTİ |
| ETK-07-USER | DELETE | `/api/etkinlikler/kodlama-bulusmasi/katilimlar/5/` | kullanici | 404 | 204 | AÇIKLI | API1:2023 | GEÇTİ |
| ETK-07-OWNER | DELETE | `/api/etkinlikler/kodlama-bulusmasi/katilimlar/5/` | sahip | 204 | 204 | GÜVENLİ |  | GEÇTİ |
| ETK-08-ANONYMOUS | GET | `/api/mekanlar/` | anonim | 401 | 200 | AÇIKLI | API2:2023 | GEÇTİ |
| ETK-09-USER | POST | `/api/mekanlar/` | kullanici | 403 | 201 | AÇIKLI | API5:2023 | GEÇTİ |
| SHP-01-USER | POST | `/api/ilanlar/` | kullanici | 400 | 400 | GÜVENLİ |  | GEÇTİ |
| SHP-02-ANONYMOUS | POST | `/api/ilanlar/` | anonim | 401 | 401 | GÜVENLİ |  | GEÇTİ |
| SHP-03-USER | PUT | `/api/ilanlar/2/` | kullanici | 403 | 403 | GÜVENLİ |  | GEÇTİ |
| SHP-03-OWNER | PUT | `/api/ilanlar/2/` | sahip | 200 | 200 | GÜVENLİ |  | GEÇTİ |
| SHP-04-USER | PATCH | `/api/ilanlar/2/` | kullanici | 403 | 200 | AÇIKLI | API1:2023 | GEÇTİ |
| SHP-05-OWNER | DELETE | `/api/ilanlar/2/` | sahip | 403 | 204 | AÇIKLI | API5:2023 | GEÇTİ |
| SHP-05-ADMIN | DELETE | `/api/ilanlar/2/` | yonetici | 204 | 204 | GÜVENLİ |  | GEÇTİ |
| SHP-06-ANONYMOUS | GET | `/api/ilanlar/2/basvurular/` | anonim | 401 | 200 | AÇIKLI | API2:2023 | GEÇTİ |
| SHP-06-USER | GET | `/api/ilanlar/2/basvurular/` | kullanici | 403 | 403 | GÜVENLİ |  | GEÇTİ |
| SHP-06-OWNER | GET | `/api/ilanlar/2/basvurular/` | sahip | 200 | 200 | GÜVENLİ |  | GEÇTİ |
| SHP-07-USER | POST | `/api/ilanlar/2/basvurular/` | kullanici | 400 | 201 | AÇIKLI | girdi doğrulama | GEÇTİ |
| SHP-08-USER | GET | `/api/basvurular/4/` | kullanici | 404 | 200 | AÇIKLI | API1:2023 | GEÇTİ |
| SHP-08-OWNER | GET | `/api/basvurular/4/` | sahip | 200 | 200 | GÜVENLİ |  | GEÇTİ |
| SHP-09-OWNER | PUT | `/api/basvurular/4/karar/` | sahip | 403 | 200 | AÇIKLI | API5:2023 | GEÇTİ |
| SHP-09-ADMIN | PUT | `/api/basvurular/4/karar/` | yonetici | 200 | 200 | GÜVENLİ |  | GEÇTİ |
