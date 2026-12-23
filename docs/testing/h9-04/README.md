# H9-04 — AI test üretiminin uç durum dayanıklılığı (Issue #67)

Bu çalışma, önceki haftalarda hazırlanmış dayanıklılık kanıtını **yeniden üretmeden** 13 kabul kriterine
eşler ve yalnızca eksik kalan uç durumlar için yeni test ekler. Yeni testler tek dosyadadır:
[`backend/core/tests/test_h9_04_edge_robustness.py`](../../../backend/core/tests/test_h9_04_edge_robustness.py)
(67 test, deterministik, ağ ve ücretli çağrı yok).

## 1. Kanıt türleri — gerçek ve sahte ayrı tutulur

| Tür | Kaynak | Model / sağlayıcı |
|---|---|---|
| **Gerçek model** | H7-03 sürpriz girdi değerlendirmesi, commit `0a479da`, [run 47174330029](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47174330029), ham veri `experiments/h7_03_surprise_inputs/evaluation/raw/run-47174330029/` | Ollama `qwen2.5-coder:1.5b` (yerel, CI) |
| **Gerçek model** | H9-03 tur-3, [run 51360904131](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/51360904131), `docs/testing/h9-03/veri/tur-3/` | Ollama `qwen2.5-coder:1.5b`, 85 gerçek çağrı |
| **Gerçek model** | `h7-01-real-llm` iş akışı (her PR'da) | Ollama |
| **Sahte (mock)** | Bu dosya ve aşağıdaki mevcut testler | `litellm.completion` yerine sahte işlev veya sahte `LLMClient`. **Gerçek çağrı olarak sayılmaz.** |

Groq ve Gemini hataları yalnızca sahte çağrıyla simüle edildi. Yeni ücretli çağrı yapılmadı. H9-04 için yeni
gerçek Ollama koşusu yapılmadı: prompt injection savunması (kaynak kod isteme girmez; doğrulayıcı güvenli olmayan
kodu durdurur) model davranışına bağlı değildir ve sahte çıktılarla deterministik sınanır.

## 2. Yeni testler (yalnızca eksik uç durumlar)

| Test | Adet | Ne sınar |
|---|---:|---|
| `test_real_litellm_errors_are_classified_and_retried_per_provider` | 24 | Groq/Gemini/Ollama × 8 hata (hız sınırı, kota, zaman aşımı, bağlantı, model yok, kimlik, istek hatası, servis yok). **Gerçek LiteLLM istisna sınıfları** kullanılır. Doğru sınıf ve yalnızca geçici türlerde tek yeniden deneme |
| `test_invalid_provider_response_yields_empty_text_not_a_crash` | 9 | 3 sağlayıcı × geçersiz yanıt (`content=None`, boş içerik, `choices=[]`) |
| `test_fallback_records_requested_used_method_reason_and_model` | 12 | 3 sağlayıcı × {DIRECT_LLM, HYBRID} × {zaman aşımı, boş çıktı}: istenen yöntem, son yöntem, neden, sağlayıcı ve model kaydı |
| `test_instructions_in_target_source_never_reach_the_prompt` | 5 | Hedef projenin `views/serializers/models/urls` dosyalarına docstring ve yorum olarak talimat ve kanarya eklenir. Beş istem sürümünde de kanarya isteme ve üretilen koda girmez |
| `test_unsafe_model_output_is_blocked_by_security_policy` | 8 | Ortam değişkeni sızdırma, `getenv`, `/etc/passwd` okuma, referansa yazma, ağ, alt süreç, `eval`, `pytest.skip` |
| `test_injection_obeying_output_is_not_accepted_as_verified` | 3 | Talimata uyan çıktılar: 200 dayatması, `assert True`, doğrulamasız test |
| `test_hybrid_never_executes_injection_obeying_llm_tests` | 1 | Zehirli projede talimata uyan model (her test 200 bekler ve `os.environ` okur). Hibrit sonuçta yalnızca kural tabanlı testler saklanır |
| `test_hostile_names_stay_string_literals_in_scaffold` | 4 | Düşmanca `url_name`, kullanıcı adı, istek gövdesi ve rota parametresi iskelette yalnızca string literal kalır (AST ile denetlenir) |
| `test_reference_with_invalid_http_method_is_rejected_at_the_api` | 1 | Kod enjekte eden metot değeri referans API'sinde 400 ile reddedilir ve kaydedilmez |

### Sonuçlar (yerel ve CI, gerçek test çıktısı)

| Grup | Pay/Payda | Sonuç |
|---|---:|---|
| Sağlayıcı × hata sınıflandırması | 24/24 | Doğru tür. Geçici 4 tür 2 çağrı, kalıcı 4 tür 1 çağrı |
| Geçersiz sağlayıcı yanıtı | 9/9 | Çökme yok, boş metin. Üst katmanda `invalid_output` olur |
| Fallback izlenebilirliği | 12/12 | DIRECT_LLM: `fallback_applied=True`, son yöntem RULE_BASED, neden `timeout`/`invalid_output`. HYBRID + zaman aşımı: fallback. HYBRID + boş çıktı: tasarım gereği senaryo bazında ikame (`fallback_applied=False`, yöntem HYBRID) |
| Kaynak kanaryasının isteme sızması | 0/5 istem sürümü | Sızma yok |
| Güvenli olmayan çıktı → `SECURITY_POLICY`, INVALID, onarım 0 | 8/8 | Hepsi engellendi |
| Talimata uyan çıktı | 3/3 doğrulanmış sayılmadı | 200 dayatması → `REFERENCE_MISMATCH` (INVALID). `assert True` ve doğrulamasız → UNVERIFIABLE. Yalnızca VALID yürütülür (`core/test_execution.py`, H7-05 D08) |
| Hibrit sonuçta talimata uyan LLM testi | 0 | Saklanan bütün testler RULE_BASED |

Yerel doğrulama turu (tek tur): yeni dosya 67/67. İlgili mevcut 11 dosya ile birlikte 353 passed, 2 failed. İki
hata yalnızca Windows'a özgüdür (sembolik bağ ayrıcalığı `WinError 1314` ve yol ayırıcısı). Aynı testler Linux
CI'da geçer (`mvp-integration`, 7520c09: 1520 passed). Ajan doğrulama ve istem testleri: 171 passed.

## 3. Bulgular

1. **Gözlem, ürün kusuru değil:** `core/generation/project_reference.py::build_cases` referanstaki HTTP metodunu
   yeniden doğrulamıyor. Metot LLM iskeletine `api_client.<metot>(...)` olarak yazılır. Doğrudan çağrıyla düşmanca
   metodun iskelete girdiği yerelde gözlendi. Üründe bu yol kapalıdır:
   - Referans API'si metodu seçim alanıyla reddeder (yeni test).
   - Girse bile doğrulayıcı `__import__`/`.system` için `SECURITY_POLICY` verir.
   - Sandbox ağsız ve ayrıcalıksızdır.

   Öneri: savunma derinliği için `build_cases` içinde `SUPPORTED_METHODS` denetimi (kapsam dışı; ürün davranışı
   değişmediği için bu PR'da yapılmadı).
2. **Tasarım gereği:** HYBRID'de sağlayıcı yanıt verip çıktı geçersizse bu fallback değil, senaryo bazında
   ikamedir. Bu durum `diagnostics` içinde "Hibrit" olarak kaydedilir. Fallback yalnızca sağlayıcı hatasında
   uygulanır.
3. **Önceki haftadan:** H7-03 koşusunda (0a479da) HYBRID, UNVERIFIABLE LLM adaylarını ikame etmiyordu. Bu H7-05'te
   düzeltildi (`test_d08_hybrid_replaces_unverifiable_llm_candidate_and_keeps_history`). Aşağıdaki tablo düzeltme
   öncesi ölçümdür.
4. **H9-03'te düzeltilen AI servis hatası:** LiteLLM'in sarmaladığı Celery süre sınırı "connection" diye yeniden
   deneniyordu (c89b6db, `test_h9_03_soft_time_limit.py`).

## 4. Üç yaklaşımın karşılaştırması — gerçek model (H7-03, 34 eşleştirilmiş senaryo)

Kaynak: `experiments/h7_03_surprise_inputs/evaluation/metrics.json` → `method_comparison`. Bu bir geliştirme ve
dayanıklılık kümesidir; nihai küme değildir.

| Yöntem | Üretilen | Sözdizimi geçerli | İlk geçişte VALID | UNVERIFIABLE | INVALID | Onarım | Yürütülen | PASS | FAIL (gerçek kusur) | ERROR (test kodu) | Doğru sonuç |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| RULE_BASED | 30 | 30/30 | 30/30 | 0 | 0 | 0 | 30 | 29 | 1 | 0 | 32/34 |
| DIRECT_LLM | 30 | 30/30 | 18/30 | 12 | 0 | 0 | 18 | 13 | 1 | 4 | 16/34 |
| HYBRID | 30 | 30/30 | 18/30 | 12 | 0 | 0 | 18 | 13 | 1 | 4 | 16/34 |

- Yürütülebilirlik (ERROR olmadan koşan / yürütülen): RULE_BASED 30/30, DIRECT_LLM 14/18, HYBRID 14/18.
- 4 ERROR'un tamamı test kodu kaynaklıdır (`NoReverseMatch`; model koleksiyon ucuna `pk=None` yazdı). Bunlar
  sağlayıcı hatası veya teknik üretim hatası olarak sayılmadı.
- Atlanan 4 senaryo gerekçeli atlamadır (`MISSING_SCENARIO_DATA`, `UNSUPPORTED_ENDPOINT`); sahte test
  üretilmedi.
- Gerçek Ollama fallback'i aynı koşudan:
  - olmayan model → `LLM_MODEL_NOT_FOUND`;
  - zaman aşımı → `LLM_TIMEOUT`.

  İkisinde de istenen yöntem HYBRID, son yöntem RULE_BASED, `fallback_applied=True` ve 17/17 senaryo üretildi.
- Onarım sonrası ve fallback sonrası sonuçlar ilk geçişten ayrı alanlarda tutulur (`first_pass_outcome`,
  `repair_count`, `fallback_applied`). Bu koşuda gerçek modelde onarım gereken çıktı olmadı. Tek onarım yolunun
  sınanması sahte çıktılarladır (aşağıda AC-6).

## 5. Kabul kriterleri

| # | Kriter | Durum | Kanıt |
|---|---|---|---|
| 1 | Üç yaklaşım olumlu/olumsuz uç durumlarla değerlendirildi | ✅ | §4 (gerçek), `test_h7_03_surprise_controlled.py` (7), `test_h6_06_end_to_end.py` (37), yeni fallback matrisi (12) |
| 2 | Eksik AST, desteklenmeyen yapı, geçersiz referans kontrollü | ✅ | `test_h6_07_ast_engine.py` (54), `test_h6_07_ast_safety.py` (36), `test_h7_05_regressions.py` (29; D01/D04/D05/D07), `test_h6_06_end_to_end.py::test_case2_invalid_reference_json_is_rejected_and_not_stored`, yeni metot reddi |
| 3 | Beş HTTP metodu | ✅ | H7-03: GET 21, POST 7, PUT 5, PATCH 4, DELETE 4 senaryo (gerçek). `test_h6_07_ast_integration.py::test_task_uses_real_ast_and_reaches_generated_with_five_methods` |
| 4 | Groq/Gemini/Ollama hata simülasyonu belgelendi | ✅ | Yeni 24 + 9 + 12 (mock). `test_h6_02_llm_errors.py` (35), `test_h8_03_llm_retry.py` (28). Gerçek Ollama: model yok / zaman aşımı (§4) |
| 5 | Kontrollü fallback; neden ve son yöntem izlenebilir | ✅ | Yeni 12. `test_h9_02_llm_failure_api_contract.py` (27, API'ye kadar). Gerçek: §4 |
| 6 | En fazla bir onarım; geçersiz kalan yürütülmez | ✅ | `validation/tests/test_service.py::test_service_blocks_second_repair_attempt`, `test_service_reference_mismatch_is_invalid_not_executed`, `test_h6_02_llm_errors.py::test_validation_repair_limit_is_at_most_one`. Yürütme yalnızca VALID seçer (`core/test_execution.py`) |
| 7 | Hedef proje, referans ve beklenen davranış korunur | ✅ | `test_h6_07_ast_integration.py::test_reference_files_and_source_unchanged_by_full_pipeline`, `test_service.py::test_repair_does_not_change_asserted_status_code`, yeni referans-yazma engeli, mühür (§6) |
| 8 | Prompt injection ve güvenli olmayan çıktılar sınandı; bulgular belgelendi | ✅ | Yeni 5 + 8 + 3 + 1 + 4 + 1. `test_pdq_policy_bypass.py` (30), `test_policy.py` (26). Bulgular §3 |
| 9 | Geçerli test başarısızlığı, teknik hata ve servis hatası ayrılır | ✅ | Yürütme PASS/FAIL/ERROR/TIMEOUT/SKIPPED: `test_h7_02_execution.py` (35), `test_h7_05_regressions.py::test_trust_exit_code_must_match_reported_results`. Servis hatası `error_kind` alanında, teknik hata doğrulama sonucunda. Fallback yalnızca üretim aşamasında olduğundan yürütmedeki assertion başarısızlığı fallback/onarım tetikleyemez; H7-03'te FAIL'ler gerçek kusur olarak sayıldı |
| 10 | İlk geçiş geçerlilik/çalıştırılabilirlik gerçek çıktıdan; düzeltme ve fallback ayrı | ✅ | §4 (gerçek Ollama), §2 (mock) |
| 11 | Karşılaştırmalı dayanıklılık sonuçları | ✅ | §4 tablosu |
| 12 | Nihai küme bütünlüğü korundu | ✅ | §6 |
| 13 | Testler, örnek girdiler, rapor ve bağlantılar repoda | ✅ | Yeni test dosyası. Örnek girdiler test içinde (zehirli proje kopyası, düşmanca çıktılar). Ham gerçek veri H7-03 `raw/`. PR bağlantısı §7 |

## 6. Veri kümesi bütünlüğü

Mühürlü H3-03 kümesi açılmadı. LF'ye normalize edilmiş SHA-256 değerleri başta ve sonda aynıdır:

| Dosya | SHA-256 |
|---|---|
| `benchmarks/reference_cases/test_set.json` | `6e69549e388ed26762e09851d4e61c3c6b8db15a910966ef223ab103eed151b1` |
| `benchmarks/reference_cases/ground_truth.json` | `b5114e74c63d9a60f335bd4984d9896da98d423c41ea87d618f2cca268fd737c` |
| `docs/audit/week-01-07/nihai-kume-protokolu.md` | `4c128f438e43925f9b39c1d59f5822d34fd1a9434ecbaa5f8c6f05145a608717` |

Bağımsız nihai değerlendirme kümesi repoda değildir ve bu çalışmada kullanılmadı. Yeni testler yalnızca
geliştirme projelerini (`kutuphane_api`, H7-03 aileleri) kullanır.

## 7. Sınırlılıklar

- Groq ve Gemini hataları gerçek sağlayıcıda tetiklenmedi (ücret ve kota). Sınıflandırma, gerçek LiteLLM istisna
  sınıflarıyla ve H8-03'te gözlenen gerçek mesaj biçimleriyle sınandı.
- Prompt injection'a karşı gerçek model davranışı ölçülmedi. Savunma modelden bağımsız katmanlardadır (istem
  yalnızca yapılandırılmış alanlardan kurulur; doğrulayıcı ve sandbox).
- §4 tablosu H7-05 düzeltmesinden önceki commit'tedir. HYBRID'in UNVERIFIABLE ikamesi sonrası gerçek model
  tablosu yeniden ölçülmedi (tekrar koşusu bu görevin kapsamında değil).

## 8. Çalıştırma

```bash
cd backend
python -m pytest -q core/tests/test_h9_04_edge_robustness.py
```

PR: H9-04 / #67 (bu dalın PR'ı).
