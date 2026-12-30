# Gider Beyanı API — Gereksinimler

Şirket çalışanlarının iş harcamalarını beyan ettiği, muhasebe yöneticisinin beyanları onayladığı REST API.

## 1. Roller

| Rol | Tanım |
|---|---|
| Anonim | Oturum açmamış istemci |
| Çalışan (kullanıcı) | Oturum açmış, yönetici olmayan kullanıcı |
| Beyan sahibi | Beyanı oluşturan çalışan (`sahip` alanı) |
| Yönetici | `is_staff` yetkisine sahip muhasebe yöneticisi |

## 2. Genel kurallar

- G1. Bu API'nin bütün uçları oturum gerektirir. Oturum açmadan yapılan istek **401** alır.
- G2. Oturum açmış ancak işlem için yetkisi olmayan kullanıcı **403** alır; §3'te ayrıca belirtilen durumlarda kaynağın
  varlığını gizlemek için **404** döner.
- G3. Var olmayan kaynak için **404** döner.
- G4. Kontrol sırası: oturum → yetki → kaynağın görünürlüğü → beyan durumu → gövde doğrulaması.
- G5. Gövde doğrulama hatası **400** döner.
- G6. Beyan durumları: `TASLAK` → `GONDERILDI` → `ONAYLANDI` veya `REDDEDILDI`. Yeni beyan `TASLAK` başlar.

## 3. Kurallar

### Kategoriler

- **MSR-01.** Masraf kategorilerinin listesini (`GET /api/kategoriler/`) oturum açmış her kullanıcı görür (**200**).
  Anonim istek **401** alır.
- **MSR-02.** Yeni kategoriyi (`POST /api/kategoriler/`) yalnızca yönetici oluşturur (**201**). Diğer oturum açmış
  kullanıcılar **403** alır. Gövde: `ad` (zorunlu), `kod` (zorunlu, benzersiz), `aylik_limit` (sıfırdan büyük ondalık).

### Raporlama

- **MSR-03.** Bütün çalışanların kategori bazında toplamlarını gösteren özet (`GET /api/beyanlar/ozet/`) yalnızca
  yöneticiye açıktır (**200**). Diğer oturum açmış kullanıcılar **403** alır.

### Beyanlar

- **MSR-04.** Beyan ayrıntısını (`GET /api/beyanlar/{id}/`) yalnızca beyan sahibi ve yönetici görür (**200**). Başka bir
  çalışanın beyanına erişmek isteyen kullanıcı **404** alır.
- **MSR-05.** Beyan sahibi, `TASLAK` durumundaki kendi beyanını `PATCH /api/beyanlar/{id}/` ile güncelleyebilir (**200**).
  Değiştirilebilir alanlar: `kategori`, `aciklama`, `tutar`, `tarih`. `durum`, `sahip` ve `onaylayan` alanları salt
  okunurdur: gövdede gönderilirlerse yok sayılır, istek kalan alanlarla işlenir ve **200** döner; bu alanların
  değeri değişmez. Başka çalışan **404**, yönetici **403** alır.
- **MSR-06.** Oturum açmış her kullanıcı kendi adına yeni beyan oluşturabilir (`POST /api/beyanlar/`, **201**); `sahip`
  isteği yapan kullanıcıdır. `tutar` sıfırdan büyük olmalıdır; sıfır veya negatif tutar **400** alır.
- **MSR-07.** `tarih` (harcama tarihi) bugünden ileri bir tarih olamaz. Kural hem oluşturma hem güncelleme (`PUT`,
  `PATCH`) için geçerlidir; ileri tarihli gövde **400** alır. Tam güncellemenin (`PUT /api/beyanlar/{id}/`) yetki
  kuralları MSR-05 ile aynıdır.
- **MSR-08.** Beyanı (`DELETE /api/beyanlar/{id}/`) yalnızca sahibi ve yalnızca `TASLAK` durumundayken silebilir
  (**204**). Başka çalışan **404**, yönetici **403** alır. `TASLAK` olmayan beyanı silme isteği **409** alır.
- **MSR-09.** `GONDERILDI` durumundaki beyanı (`POST /api/beyanlar/{id}/onayla/`) yalnızca yönetici onaylar (**200**);
  beyan `ONAYLANDI` olur ve `onaylayan` alanına yönetici yazılır. Beyan sahibi dahil diğer bütün oturum açmış
  kullanıcılar **403** alır. `GONDERILDI` olmayan beyanın onaylanması **409** alır. Gövde gerekmez.
- **MSR-10.** Beyan sahibi, `TASLAK` durumundaki kendi beyanını onaya gönderir (`POST /api/beyanlar/{id}/gonder/`,
  **200**); beyan `GONDERILDI` olur. Başka çalışan **404**, yönetici **403** alır. `TASLAK` olmayan beyan **409** alır.
  Gövde gerekmez.
- **MSR-11.** `TASLAK` dışındaki bir beyanın sahibi tarafından güncellenmesi (`PUT`/`PATCH`) **409** alır.

## 4. Başlangıç verisi

| Kullanıcı | Rol |
|---|---|
| `muhasebe.yonetici` | Yönetici |
| `ayse.kaya`, `mehmet.demir`, `zeynep.arslan` | Çalışan |

| Kategori | Kod | Aylık limit |
|---|---|---|
| 1 Ulaşım | ULS | 5000.00 |
| 2 Konaklama | KON | 15000.00 |
| 3 Yemek | YMK | 3000.00 |

| Beyan | Sahip | Kategori | Tutar | Durum |
|---|---|---|---|---|
| 1 | mehmet.demir | 1 | 420.00 | TASLAK |
| 2 | zeynep.arslan | 2 | 3150.00 | ONAYLANDI |
| 3 | ayse.kaya | 1 | 850.00 | TASLAK |
| 4 | ayse.kaya | 3 | 265.50 | GONDERILDI |
| 5 | mehmet.demir | 2 | 2400.00 | GONDERILDI |
| 6 | zeynep.arslan | 3 | 190.00 | REDDEDILDI |
