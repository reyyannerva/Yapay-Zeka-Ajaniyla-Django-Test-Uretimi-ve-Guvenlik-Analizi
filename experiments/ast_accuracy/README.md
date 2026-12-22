# AST uç nokta keşfi doğruluğu (`ast_vs_runtime_url_resolver_v1`)

Ürünün statik AST çıktısı (`core.ast_analysis.analyze_files`; hedef kod içe aktarılmaz) ile **bağımsız** bir yer
gerçeği karşılaştırılır. Yer gerçeği, depodaki kontrollü geliştirme uygulamalarını ayrı bir süreçte içe aktarıp
Django URL çözümleyicisini gezerek elde edilir (`runtime_routes.py`; istek gönderilmez, bellek içi SQLite).

```
python experiments/ast_accuracy/score.py <hedef_ortam_pythonpath> > experiments/ast_accuracy/results.json
```

## Sonuç (15 uygulama; 2 statik laboratuvar fixture'ı çalıştırılamadığı için dışarıda)

| ölçüt | TP | FP | FN | P | R | F1 |
|---|---|---|---|---|---|---|
| yol şablonu | 63 | 0 | 2 | 1,000 | 0,969 | 0,984 |
| işlem (yol, metot) | 107 | 0 | 0 | 1,000 | 1,000 | 1,000 |

- İzin sınıfı kümesi (eşleşen DRF işlemleri): 100 karşılaştırma, 99 tam eşleşme, **0 yanlış**, 1 açık çekimser
  (`DYNAMIC_PERMISSION_CLASSES`, AST "bilinmiyor" dedi); `get_permissions` geçersiz kılınan 6 işlem karşılaştırma dışı.
- Kimlik doğrulama sınıfı kümesi: 106/106 tam eşleşme.
- Kaçırılan 2 yol (`etkinlik_api` `/hakkinda/`, `/iletisim/`) liste kavrayışıyla üretilen URL'ler; AST bunları
  `unresolved` içinde `DYNAMIC_ROUTE` olarak açıkça raporluyor (sessiz kayıp değil).

## Geçerlilik sınırları

- Uygulamaların çoğu ekip tarafından yazıldı; `kutuphane_api` ve `sample_app` AST geliştirilirken de kullanıldı. Bu
  nedenle sonuç **iyimser** bir üst sınırdır. H7-03 sürpriz girdileri AST'ye görülmeden tasarlanmıştı.
- Gerçek dünya karşılaştırması: PyGoat statik taramasında (bkz. `docs/audit/week-01-07/mutasyon-ve-pygoat-plani.md`)
  41 işlemin 38'inde kimlik doğrulama kanıtı "bilinmiyor", 5 URL girdisi çözümlenemedi. Düz Django fonksiyon
  görünümleri ve dekoratör tabanlı yetkilendirme, bu ölçümün kapsamadığı ana zayıflıktır.
- Düz Django fonksiyon görünümlerinde metot kümesi çalışma zamanında da belirsizdir (`ANY`); bu yollar işlem düzeyi
  ölçümün dışındadır (`paths_any_method`).
- Mühürlü H3-03 kümesi ve nihai küme kullanılmadı.
