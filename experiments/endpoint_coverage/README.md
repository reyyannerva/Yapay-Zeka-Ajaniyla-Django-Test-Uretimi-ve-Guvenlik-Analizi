# Endpoint kapsamı (`endpoint_coverage_v1`)

Öneri formu tanımı: **en az bir geçerli testle kapsanan / keşfedilen desteklenen endpoint**. Payda ürün AST'inin
keşfettiği işlemlerdir (yol şablonu × metot; çerçevenin ürettiği API kökü hariç). Pay, yürütmede PASS ya da FAIL
(anlamlı sonuç) veren en az bir testin hedeflediği işlemlerdir; ERROR/TIMEOUT/NOT_EXECUTED kapsamaz. Yedek kural
testleri LLM kapsamına katılmaz (`endpoint_coverage_llm_only`).

```
python experiments/endpoint_coverage/coverage.py <diagnostic.json> [...] > results_dev.json
```

## Geliştirme sonuçları (`results_dev.json`; qwen2.5-coder:1.5b)

| varyant | koşu | kapsanan / işlem | kapsam | yalnız LLM |
|---|---|---|---|---|
| direct-v2 | 49648818575 (destek, ekipman, rota) | 16/19 | 0,842 | 0,842 |
| direct-v2 bilimsel | 49648818575 | 17/19 | 0,895 | 0,895 |
| hybrid-v2 | 49648818575 | 17/19 | 0,895 | 0,842 |
| scaffold-v5 | 49648818575 | 17/19 | 0,895 | 0,895 |
| rule-based | 49653848406 (siparis, kurs) | 16/16 | 1,000 | — |
| direct-v2 / bilimsel / hybrid-v2 | 49653848406 | 14/16 | 0,875 | 0,875 |
| scaffold-v5 | 49653848406 | 15/16 | 0,938 | 0,938 |

- Kapsanmayan işlemler, o işlemdeki tüm testlerin ERROR verdiği ya da yürütülmediği yerlerdir; tek tek
  `uncovered` alanında listelenir.
- `tests_outside_discovered_ops`: keşfedilmiş bir işlemi hedeflemeyen negatif senaryolar (ör. DST-09 koleksiyon
  ucunda PUT → 405); kapsamı artırmaz.
- `47406266425` yapıtları referansı içermediği için ölçülemez (`NO_REFERENCE_IN_ARTIFACT`).
- Diagnostic yapıtları depoya eklenmez (GitHub Actions saklama süresi sınırlıdır); sonuç dosyası koşu
  kimliklerini ve commit'leri içerir.
