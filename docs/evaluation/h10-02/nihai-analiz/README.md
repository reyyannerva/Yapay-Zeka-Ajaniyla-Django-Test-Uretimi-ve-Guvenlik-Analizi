# H10-02 — Nihai koşunun senaryo düzeyi analizi (keşifsel)

**Bu klasördeki analizler keşifseldir ve ön kayıtta yoktur.** Ön kayıtlı birincil sonuçlar
[../nihai-sonuclar.md](../nihai-sonuclar.md) dosyasındadır. Bu dosya CI'ın ürettiği `sonuclar.md` ile bayt bayt
aynıdır; JSON hâli [../nihai-sonuclar.json](../nihai-sonuclar.json). Buradaki analizler o sonuçları değiştirmez.

## Kaynak

- Nihai koşu: CI 52833939609, commit `77d247f` (`v1.0-rc1` ile arasındaki tek fark şifreli küme arşivi).
- Girdi: 25 `diagnostic.json`. SHA-256 değerleri `nihai-sonuclar.md` dosyasının "Kaynaklar" tablosundadır.
- Etiketler: açık küme [../nihai-kume/](../nihai-kume/). 88 dosyanın tamamı mühürle (`nihai-kume-hash.json`)
  eşleşir.
- Puanlayıcı: nihai koşunun puanlayıcısı (`experiments/final_eval/score_final.py`) değiştirilmeden kullanılır.

## Doğrulama

- Resmî sonuçlar açık kümeden `final_stats.py` ile yeniden hesaplandı. `models` ve `mcnemar` blokları CI çıktısıyla
  aynıdır.
- Ortak tablonun koşu toplamları resmî sonuçlarla karşılaştırıldı; fark yoktur. Karşılaştırılan değerler TP, FP,
  FN, TN, denenmeyen, F1 (türden bağımsız ve tür eşleşmeli), doğru sonuç, uygulanabilir ve planlı senaryo sayısıdır.

## İçerik

| Dosya | İçerik |
|---|---|
| [senaryo-analizi.md](senaryo-analizi.md) | Senaryoların kaldığı aşama, kapsam duyarlılığı, kayıt düzeltmeli analiz, üretilmeme nedenleri ve betimsel maliyet |
| [senaryo-tablosu.csv](senaryo-tablosu.csv) | Ortak senaryo tablosu: her (model, yöntem, tekrar, uygulama, senaryo) için bir satır, 1125 satır |
| [uc-kapsami.md](uc-kapsami.md), [uc-kapsami.json](uc-kapsami.json) | Uç nokta kapsamı (`endpoint_coverage_v1`, betimsel); referansın hedeflediği işlem sayısı (tavan) ayrıca verilir |

## Analizler

- **Aşama**: Her senaryonun kaldığı yer şunlardan biridir:
  - `atlandi`: gerekçeli atlama;
  - `izsiz`: ne test ne gerekçe var;
  - `yurutulmedi`: doğrulamada elendi;
  - `yurutme_hatasi`: yürütme kanıtı yok;
  - `yurutuldu`: test yürütüldü.

  `yurutuldu`, puanlayıcının "denenmiş" tanımıyla aynıdır: PASS ya da gözlenen durumu kayıtlı FAIL.
- **Kapsam duyarlılığı**: Ön kayıtlı F1 denenmeyen senaryoları dışarıda bırakır. Duyarlılık F1'inde denenmeyen
  açıklı senaryolar FN sayılır.
- **Kayıt düzeltmeli analiz**: Ürün gözlenen durumu yalnızca davranışsal güvenlik bulgusu üretirken kaydeder.
  Gözlenen durumu boş FAIL'lerde durum, ürünün kendi ayrıştırma kuralıyla (`observed_from_failure` kopyası) hata
  mesajından okunur. Bulgular değiştirilmez; açığı gösteren ama ürünün bulgu üretmediği test FN olur.
- **Betimsel maliyet**: LLM süresi, token, çağrı sayısı ve teşhis adımı süresi. Ön kayıttaki gibi çıkarımsal test
  yapılmaz.
- **Uç nokta kapsamı**: Geliştirmedeki `endpoint_coverage_v1` betiği (`experiments/endpoint_coverage/coverage.py`)
  değiştirilmeden, proje eşlemesi nihai kümenin uygulama klasörleriyle değiştirilerek uygulanır. Payda AST'nin
  keşfettiği işlemlerdir (34). Referansın kuralla hedeflediği işlem sayısı (26) yalnızca okuma kolaylığı için verilir.

## Yeniden üretim

Depo kökünden çalıştırılır. Nihai koşu yapıtları (`nihai-*/diagnostic.json`) GitHub Actions'tan indirilmelidir.

```bash
python experiments/final_analysis/senaryo_tablosu.py --set docs/evaluation/h10-02/nihai-kume \
    --diagnostic <yapıtlar>/nihai-*/diagnostic.json --out docs/evaluation/h10-02/nihai-analiz
python experiments/final_analysis/uc_kapsami.py --set docs/evaluation/h10-02/nihai-kume \
    --diagnostic <yapıtlar>/nihai-*/diagnostic.json --out docs/evaluation/h10-02/nihai-analiz
python -m pytest experiments/final_analysis/tests -q -p no:cacheprovider
```

Betik ayrıca tam ayrıntılı bir `senaryo-tablosu.json` da üretir. Yaklaşık 1 MB olduğu için depoya eklenmez.
