# Hayvan Sahiplendirme API — Gereksinimler

Gönüllülerin sahiplendirme ilanı verdiği, ilgilenenlerin başvurduğu ve başvuruları barınak yönetiminin
sonuçlandırdığı REST API.

## 1. Roller

| Rol | Tanım |
|---|---|
| Anonim | Oturum açmamış istemci |
| Kullanıcı | Oturum açmış, yönetici olmayan üye |
| Sahip | İlan için ilanı veren (`ilan_veren`); başvuru için başvuran (`basvuran`) |
| Yönetici | `is_staff` yetkisine sahip barınak yöneticisi |

## 2. Genel kurallar

- G1. Oturum gerektiren bir işleme oturum açmadan gelen istek **401** alır.
- G2. Yetkisi olmayan oturum açmış kullanıcı **403** alır; §3'te belirtilen durumlarda kaynağın varlığını gizlemek
  için **404** döner.
- G3. Var olmayan kaynak için **404**, gövde doğrulama hatası için **400** döner.

## 3. Kurallar

### İlanlar

- İlan listesi (`GET /api/ilanlar/`) ve ilan ayrıntısı (`GET /api/ilanlar/{id}/`) herkese açıktır (**200**).
- **SHP-01.** İlan gövdesinde `yas_ay` (ay cinsinden yaş) negatif olamaz; `tur` yalnızca `kedi`, `kopek`, `tavsan`,
  `kus` değerlerinden biri olabilir. Aykırı gövde **400** alır.
- **SHP-02.** İlanı (`POST /api/ilanlar/`) yalnızca oturum açmış kullanıcılar verir (**201**); `ilan_veren` isteği
  yapan kullanıcıdır. Anonim istek **401** alır. Gövde: `ad`, `tur`, `yas_ay`, `aciklama`, `sehir`.
- **SHP-03.** İlanın tam güncellemesini (`PUT /api/ilanlar/{id}/`) yalnızca ilanı veren ve yönetici yapar (**200**).
  Diğer kullanıcılar **403** alır.
- **SHP-04.** İlanın kısmi güncellemesini (`PATCH /api/ilanlar/{id}/`) yalnızca ilanı veren ve yönetici yapar (**200**).
  Diğer kullanıcılar **403** alır.
- **SHP-05.** İlan kaydını (`DELETE /api/ilanlar/{id}/`) yalnızca yönetici siler (**204**). Başvuru geçmişi korunmalı
  olduğundan ilanı veren dahil diğer kullanıcılar **403** alır.

### Başvurular

- **SHP-06.** Bir ilanın başvuru listesini (`GET /api/ilanlar/{id}/basvurular/`) yalnızca ilanı veren ve yönetici
  görür (**200**). Anonim istek **401**, başvuruda bulunmuş olsalar dahi diğer kullanıcılar **403** alır.
- **SHP-07.** Oturum açmış kullanıcı ilana başvurur (`POST /api/ilanlar/{id}/basvurular/`, **201**); `basvuran`
  isteği yapan kullanıcıdır, `durum` `BEKLIYOR` başlar. Gövde: `gerekce` (en az 30 karakter), `telefon`
  (`05` ile başlayan 11 haneli numara). Aykırı gövde **400** alır. İlanı verenin kendi ilanına başvurması **403** alır.
- **SHP-08.** Başvuru ayrıntısını (`GET /api/basvurular/{id}/`) yalnızca başvuran ve yönetici görür (**200**). İlanı
  veren dahil diğer kullanıcılar **404** alır. Başvuran, `BEKLIYOR` durumundaki başvurusunu `PATCH` ile güncelleyebilir
  ve `DELETE` ile geri çekebilir; diğer kullanıcılar bu işlemlerde de **404** alır.
- **SHP-09.** Başvuru kararını (`PUT /api/basvurular/{id}/karar/`, gövde `{"durum": "KABUL" | "RED"}`) yalnızca
  yönetici verir (**200**). Başvuran dahil diğer kullanıcılar **403** alır.

## 4. Başlangıç verisi

| Kullanıcı | Rol |
|---|---|
| `barinak.yonetici` | Yönetici |
| `selin.koc`, `emre.aydin`, `gizem.polat`, `okan.sari` | Kullanıcı |

| İlan | Ad | Tür | İlan veren |
|---|---|---|---|
| 1 | Pamuk | kedi | emre.aydin |
| 2 | Karabaş | kopek | selin.koc |
| 3 | Boncuk | tavsan | gizem.polat |

| Başvuru | İlan | Başvuran | Durum |
|---|---|---|---|
| 1 | 1 | okan.sari | BEKLIYOR |
| 2 | 3 | selin.koc | RED |
| 3 | 2 | emre.aydin | BEKLIYOR |
| 4 | 2 | gizem.polat | BEKLIYOR |
