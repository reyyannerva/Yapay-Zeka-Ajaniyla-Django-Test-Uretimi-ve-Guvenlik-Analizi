# PDQ-4B — Mutasyon yönlendirmeli ek geliştirme senaryoları

Mutasyon koşusunda (`experiments/pdq_mutation`, koşu `tam-3a6a732`) hiçbir yöntemin öldüremediği mutantların çoğu,
referanslarda **hiç senaryosu olmayan** davranışlardaydı. Bu klasör o boşlukları kapatan ek ACCESS_RULE
gereksinimlerini içerir. Amaç: senaryo var olduğunda yöntemlerin (kural tabanlı, saf doğrudan, yapılandırılmış,
iskelet, hibrit) bu davranışı yakalayıp yakalamadığını ve LLM'in kural tabanlıya **ek** katkısını ölçmek.

## Veri bütünlüğü

- Yalnızca **geliştirme** fixture'larıdır. Mühürlü H3-03 kümesi ve gelecekteki nihai küme kullanılmaz; bu
  senaryolar nihai değerlendirmede kullanılmaz.
- Tarihsel referans dosyaları (`h7_03_surprise_inputs`, `phase2_dev_corpus`, `audit_llm_diag`) **değiştirilmez**;
  ek gereksinimler `diagnose.py`'ye `DIAG_EXTRA_REFERENCES` ile temel referansların ardından verilir.
- Senaryolar hayatta kalan mutantlara bakılarak **seçildi** (hedefli). Bu yüzden bu kümede ölçülen öldürme oranı
  genellenebilir bir başarı ölçüsü değildir; yalnızca yöntemleri aynı senaryolar üzerinde karşılaştırmak içindir.
- Beklenen durumlar uygulama kodundan değil, gereksinim cümlesinden ve projenin mevcut referans sözleşmesinden
  türetildi: anonim istek her projede 401; doğrulama sınırları mevcut gereksinimlerde (SIP-04/05/06, KRS-04/05)
  zaten tanımlı aralığın alt ucudur; toplu atamada salt okunur alanların yok sayılması DRF'nin `read_only_fields`
  sözleşmesidir.

## Senaryolar

| Kod | Gereksinim | Beklenti | Hedeflenen mutant sınıfı |
|---|---|---|---|
| DST-P1 | Sahip PATCH'te `durum`/`sahip` değiştiremez | sahip 200, alanlar yok sayılır | READ_ONLY_DROP |
| EKP-P1 | Aynısı (ekipman) | sahip 200 | READ_ONLY_DROP |
| EKP-P2 | Ekipman ayrıntısı giriş gerektirir | anonim 401 | PERM_DROP / PERM_WEAKEN |
| EKP-P3 | Bakım raporu giriş gerektirir | anonim 401 | PERM_DROP / PERM_WEAKEN |
| SIP-P1 | Sahip PATCH'te `durum` değiştiremez | sahip 200 | READ_ONLY_DROP |
| SIP-P2 | Adet alt sınırı 1 kabul edilir | kullanıcı 201 | BOUNDARY |
| KRS-P1 | Kontenjan alt sınırı 1 kabul edilir | personel 201 | BOUNDARY |
| KRS-P2 | Kurs silme giriş gerektirir | anonim 401 | PERM_WEAKEN |

**Bilinen ölçüm sınırı:** toplu atama senaryolarında güvenli ve bozuk uygulama aynı durum kodunu (200) döndürür.
Kural tabanlı yan etki kontrolü yalnızca yazılabilir alanların anlık görüntüsünü aldığından ve v6 istemi LLM'den tek
durum assert'i istediğinden, bu senaryolar mevcut kâhinle READ_ONLY_DROP mutantlarını **öldüremez**. Bu
beklenti ölçümle doğrulanır, varsayılmaz. `rota_api` sahiplik süzgeci (QUERYSET_UNSCOPE) için yanıt içeriği
doğrulaması gerekir; referans şeması bunu desteklemediği için senaryo eklenmedi.

## Koşu

```bash
PDQ_REPO=<depo> PDQ_OUT=<çıktı> experiments/pdq_4b/run_4b.sh
```
