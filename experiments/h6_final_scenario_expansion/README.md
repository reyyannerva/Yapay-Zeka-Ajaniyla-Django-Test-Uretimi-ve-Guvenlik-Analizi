# Katman C — 48 ek senaryo ile 103 benzersiz senaryo (Hafta 6 nihai denetimi, H6-05 / #49 genişlemesi)

H6-02 §5.2 planındaki (`docs/integration/h6-02/test-kapsami-ve-senaryo-sayilari.md`) 48 senaryo, kontrollü
`benchmarks/drf_fixtures/sample_app` üzerinde ayrı ve sürümlü bir katman olarak uygulanmıştır. Mevcut H3/H5/H6-05
sonuçları değiştirilmemiştir; mühürlü H3-03 test kümesi açılmamıştır.

| Adım | Komut (depo kökünden) | Kanıt |
|---|---|---|
| Veri yazımı (tek seferlik) | `python experiments/h6_final_scenario_expansion/build_dataset.py` | `layer_c/{scenarios,ground_truth,split}.json` |
| Tekillik | `python experiments/h6_final_scenario_expansion/dedup.py` | 103/103 benzersiz (tam + anlamsal anahtar) |
| Kehanet (üretimden önce) | `python experiments/h6_final_scenario_expansion/oracle.py` | `layer_c/oracle_verification.json` (48/48) |
| Dondurma / doğrulama | `python -m experiments.h6_final_scenario_expansion.run {freeze,verify}` | `layer_c/FROZEN.json` (+ `FROZEN_v1.0.0.json` tarihçe) |
| Kural tabanlı üretim (48) | `python -m experiments.h6_final_scenario_expansion.run generate` | `layer_c/generated/rule_based/` |
| Groq LLM (alt küme, 8) | `GROQ_API_KEY=<proxy/ortam> python -m experiments.h6_final_scenario_expansion.run llm` | `layer_c/generated/llm/` (istem + ham yanıt) |
| Doğrulama + gerçek yürütme | `python -m experiments.h6_final_scenario_expansion.run evaluate` | `results/evaluation.json`, `results/logs/C/<yöntem>/<senaryo>/` |
| Bütünlük testleri | `python -m pytest -q -p no:cacheprovider experiments/h6_final_scenario_expansion/tests` | 7 test |

**Ayrım:** aile bazlı — dev `IDV, MAS, TOK, ADM, CFG` (33), mühürlü test `OBJ, STA, HTB` (15). LLM/hibrit alt
kümesi sonuç görülmeden her aileden bir senaryo olarak seçildi (`split.json`).

**Etiket sızıntısı:** üreticiler yalnızca `layer_c/generator_inputs/` (H5-05 `reference` maskesi) görür;
`is_known_flaw`, `security_finding`, `flaw_explanation` ve gözlenen kusurlu kod maskelenir.

**Sonuç (gerçek yürütme, kontrollü çalıştırıcı):** kural tabanlı 48/48 yürütüldü, TP 5 / FP 0 / FN 1 / TN 42,
F1 0.909; LLM 7/8 yürütüldü (1 `NoReverseMatch`), F1 1.000; hibrit 8/8, F1 1.000. Statik doğrulama (64/64
`VALID`) yürütme başarısı olarak sayılmaz. Ayrıntı: `docs/integration/week-06-final/`.
