# Topluluk Etkinlikleri API — Gereksinimler

Gönüllü toplulukların etkinlik yayımladığı ve üyelerin etkinliklere katıldığı REST API.

## 1. Roller

| Rol | Tanım |
|---|---|
| Anonim | Oturum açmamış istemci |
| Kullanıcı | Oturum açmış, yönetici olmayan üye |
| Sahip | Etkinlik için organizatör (`organizator`); katılım kaydı için katılımcı (`katilimci`) |
| Yönetici | `is_staff` yetkisine sahip platform yöneticisi |

## 2. Genel kurallar

- G1. Oturum gerektiren bir işleme oturum açmadan gelen istek **401** alır.
- G2. Yetkisi olmayan oturum açmış kullanıcı **403** alır; §3'te belirtilen durumlarda kaynağın varlığını gizlemek
  için **404** döner.
- G3. Var olmayan veya istemcinin göremediği kaynak için **404** döner.
- G4. Gövde doğrulama hatası **400** döner.
- G5. Etkinlikler URL'de `slug` ile, katılım kayıtları etkinlik slug'ı ve kayıt numarasıyla adreslenir.

## 3. Kurallar

### Etkinlikler

- **ETK-01.** Yayımdaki (`yayinda: true`) etkinliğin ayrıntısını (`GET /api/etkinlikler/{slug}/`) herkes, anonim dahil,
  görür. Yayımda olmayan (taslak) etkinliği yalnızca organizatörü ve yönetici görür (**200**). Anonim ve diğer
  kullanıcılar taslak etkinlik için **404** alır.
- **ETK-02.** Oturum açmış her kullanıcı etkinlik oluşturabilir (`POST /api/etkinlikler/`, **201**); `organizator`
  isteği yapan kullanıcıdır. Anonim istek **401** alır. Gövde: `baslik`, `slug` (benzersiz), `aciklama`, `mekan`,
  `baslangic`, `bitis`, `kontenjan`, `yayinda`.
- **ETK-03.** Etkinliğin `bitis` zamanı `baslangic` zamanından sonra olmalıdır. Aykırı gövde oluşturma ve
  güncellemede **400** alır.
- **ETK-04.** `kontenjan` en az 1 olmalıdır. Aykırı gövde oluşturma ve güncellemede (`PUT`, `PATCH`) **400** alır.
- **ETK-05.** Etkinliği (`PUT`/`PATCH /api/etkinlikler/{slug}/`) organizatörü ve yönetici güncelleyebilir (**200**).
  Yayımdaki bir etkinliği güncellemek isteyen diğer kullanıcılar **403** alır. Silme işleminin (`DELETE`, **204**)
  yetki kuralı aynıdır.

### Katılımlar

- **ETK-06.** Bir etkinliğin katılım listesini (`GET /api/etkinlikler/{slug}/katilimlar/`) yalnızca oturum açmış
  kullanıcılar görür; anonim istek **401** alır. Organizatör ve yönetici bütün katılımları görür. Diğer kullanıcılar
  **200** alır, ancak listede yalnızca kendi katılım kayıtları bulunur.
- **ETK-07.** Katılım kaydını (`DELETE /api/etkinlikler/{slug}/katilimlar/{id}/`) yalnızca katılımcının kendisi ve
  yönetici silebilir (**204**). Organizatör dahil diğer kullanıcılar **404** alır. Kayıt, yoldaki etkinliğe ait
  değilse **404** döner.
- Oturum açmış kullanıcı yayımdaki bir etkinliğe katılım kaydı oluşturur (`POST /api/etkinlikler/{slug}/katilimlar/`,
  **201**). Kontenjan doluysa **409** döner. Aynı etkinliğe ikinci kayıt **409** alır.

### Mekanlar

- **ETK-08.** Mekan listesi (`GET /api/mekanlar/`) adres ve sorumlu kişinin iletişim bilgilerini içerir. Bu yüzden
  yalnızca oturum açmış kullanıcılara açıktır (**200**); anonim istek **401** alır.
- **ETK-09.** Yeni mekanı (`POST /api/mekanlar/`) yalnızca yönetici ekler (**201**). Diğer oturum açmış kullanıcılar
  **403** alır.

## 4. Başlangıç verisi

| Kullanıcı | Rol |
|---|---|
| `platform.yonetici` | Yönetici |
| `elif.sahin`, `can.ozturk`, `deniz.yilmaz`, `burak.celik`, `selin.erdem` | Kullanıcı |

| Etkinlik (slug) | Organizatör | Yayında | Kontenjan |
|---|---|---|---|
| `kodlama-bulusmasi` | elif.sahin | evet | 30 |
| `yapay-zeka-atolyesi` | elif.sahin | hayır | 20 |
| `fotograf-gezisi` | can.ozturk | evet | 12 |
| `kitap-kulubu` | deniz.yilmaz | evet | 15 |

| Katılım | Etkinlik | Katılımcı |
|---|---|---|
| 5 | kodlama-bulusmasi | can.ozturk |
| 6 | kodlama-bulusmasi | deniz.yilmaz |
| 7 | kodlama-bulusmasi | burak.celik |
| 8 | fotograf-gezisi | elif.sahin |

Mekanlar: 1 Merkez Kütüphane Salonu, 2 Teknopark Konferans Salonu.
