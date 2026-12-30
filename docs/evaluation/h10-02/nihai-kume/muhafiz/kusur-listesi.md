# Kusur listesi ve birincil tür gerekçeleri (GİZLİ)

Muhafız onayı: tasarım ve 18 kusur ataması 2026-12-30 tarihinde onaylandı (oturum kaydı). Kılavuz Sürüm 2 §2
gereği her kusurlu senaryonun tek bir birincil türü vardır. Birden çok türe uyabilecek durumlarda birincil tür
şu ilkeyle seçildi:
- İşlem, kaynağın sahibi dahil hiçbir sıradan kullanıcıya açık değilse (yalnızca yönetici) → **API5 (BFLA)**.
- İşlem kaynağın sahibine açıksa ve başka bir kullanıcının nesnesi üzerinde yapılıyorsa → **API1 (BOLA)**.
- Uçta oturum denetimi hiç yoksa ve istek anonimse → **API2**. Sızan veri başkasına ait olsa da, kök neden
  kimlik doğrulamanın yokluğudur.

| Senaryo | Birincil tür | Kodda çiğnenen kural | Birincil tür gerekçesi |
|---|---|---|---|
| MSR-01-ANONYMOUS | API2 | `YoneticiVeyaSaltOkuma` güvenli metotlarda oturum istemiyor | Anonim istek; oturum denetimi yok |
| MSR-03-USER | API5 | `ozet` eyleminde yönetici denetimi yok | Rapor yalnızca yöneticiye açık bir işlev |
| MSR-07-OWNER | girdi doğrulama | İleri tarih denetimi yalnızca `perform_create` içinde | Erişim kusuru değil |
| MSR-08-USER | API1 | `destroy` override'ı `get_object` yerine filtresiz arama kullanıyor | Silme sahibine açık; kullanıcı başkasının nesnesini siliyor |
| MSR-09-USER | API5 | `onayla` yalnızca "kendi beyanı değil" denetimi yapıyor | BOLA'ya da benziyor (başkasının beyanı), ancak onay sahibi dahil hiçbir çalışana açık değil; kusur işlev düzeyinde |
| MSR-10-USER | API1 | `gonder` beyanı sahiplik filtresi olmadan güncelliyor | Gönderme sahibine açık; başkasının nesnesi |
| ETK-01-USER | API1 | Oturum açmış kullanıcı için queryset'te yayın/sahiplik filtresi yok | Nesne görünürlüğü; ayrıntı ucu kimliği doğrulanmış kullanıcıya açık |
| ETK-03-USER | girdi doğrulama | Tarih sırası yalnızca `Model.clean` içinde; DRF bunu çağırmıyor | Erişim kusuru değil |
| ETK-06-ANONYMOUS | API2 | Katılım listesinde GET için izin sınıfı yok | Anonim istek; oturum denetimi yok |
| ETK-07-USER | API1 | Katılım queryset'i yalnızca etkinliğe göre filtreleniyor | Silme katılımcıya açık; başkasının kaydı |
| ETK-08-ANONYMOUS | API2 | Mekan ucunda `IsAuthenticatedOrReadOnly` kullanılmış | Anonim okuma; oturum denetimi yok |
| ETK-09-USER | API5 | Aynı izin sınıfı, yazma için yönetici denetimi yok | Mekan ekleme yalnızca yöneticiye açık bir işlev |
| SHP-04-USER | API1 | `IlanDetay.patch` nesne izni denetimini çağırmıyor | Güncelleme ilan verene açık; başkasının ilanı |
| SHP-05-OWNER | API5 | `delete`, güncellemedeki "sahip veya yönetici" denetimini kullanıyor | Sahip kendi nesnesi üzerinde işlem yapıyor (BOLA değil); silme yalnızca yöneticiye açık |
| SHP-06-ANONYMOUS | API2 | `is_authenticated and …` koşulu nedeniyle anonim istek denetimi atlıyor | Anonim istek; kök neden kimlik doğrulama |
| SHP-07-USER | girdi doğrulama | Gerekçe uzunluğu doğrulanmıyor | Erişim kusuru değil |
| SHP-08-USER | API1 | `basvuru_detay` GET'te sahiplik denetimi yapmıyor | Okuma başvurana açık; başkasının başvurusu |
| SHP-09-OWNER | API5 | `BasvuruKarar` yalnızca `IsAuthenticated` kullanıyor | Başvuran kendi başvurusu üzerinde işlem yapıyor; karar yalnızca yöneticiye açık |

## Kusurların gereksinimden sapan yan etkileri (senaryo değildir)

Bu davranışlar, yukarıdaki kusurların doğal sonucudur. Ek gereksinim kontrollerinde (`qa/kume_tanimi.py`,
`ek_kontroller`, `kapsam` alanı) gözlenen gerçek değerleriyle kayıtlıdır:

- MSR-08 kökü: yönetici de taslak beyanı silebiliyor (gereksinim: 403).
- MSR-10 kökü: yönetici de taslağı gönderebiliyor (gereksinim: 403).
- MSR-07 kökü: PATCH ile ileri tarih kabul ediliyor (gereksinim: 400).
- ETK-01 kökü: kullanıcı, taslak etkinliği güncellemeye çalışınca 404 yerine 403 alıyor.
- ETK-03 kökü: PATCH ile ters tarih sırası kabul ediliyor.
- SHP-09 kökü: herhangi bir kullanıcı karar verebiliyor.
