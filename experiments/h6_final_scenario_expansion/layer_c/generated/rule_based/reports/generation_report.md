# H3-04 | Kural Tabanlı Pytest Üretim Raporu

> Otomatik üretilmiştir (`python -m agent.test_generation.rule_based all`). LLM kullanılmamıştır. Beklenen durum kodları `ground_truth.json` → `secure_status` alanından alınmıştır.

- Endpoint özeti kaynağı: `manual_fixture_metadata` (AST entegrasyonu: yok).
- Yeniden üretim sonucu birebir aynı: **evet**.

## Senaryo durumları

| Durum | Açıklama | Senaryo |
|---|---|---|
| GENERATED | Üretildi | 48 |
| UNSUPPORTED | Desteklenmiyor | 0 |
| INVALID_INPUT | Geçersiz girdi | 0 |
| MISSING_REFERENCE | Referans eksik | 0 |
| GENERATION_ERROR | Üretim hatası | 0 |

## Üretilen testlerin dağılımı

| HTTP metodu | Test |
|---|---|
| GET | 11 |
| POST | 11 |
| PUT | 9 |
| PATCH | 10 |
| DELETE | 7 |

| Beklenen durum kodu (referans) | Test |
|---|---|
| 200 | 13 |
| 201 | 2 |
| 204 | 2 |
| 400 | 9 |
| 401 | 6 |
| 403 | 3 |
| 404 | 9 |
| 405 | 4 |

| Rol | Test |
|---|---|
| admin | 10 |
| anonymous | 6 |
| owner | 13 |
| user | 19 |

| Yan etki kuralı | Test |
|---|---|
| count_plus_one | 2 |
| count_unchanged | 6 |
| none | 14 |
| partial_update_applied | 3 |
| resource_deleted | 2 |
| resource_still_absent | 1 |
| resource_unchanged | 17 |
| update_applied | 3 |

## Senaryo → test izlenebilirliği

| Senaryo | Durum | Metot | Endpoint | Rol (fixture) | Beklenen | Yan etki | Test |
|---|---|---|---|---|---|---|---|
| SC-ADM-001 | GENERATED | GET | /api/insecure/articles/2/ | admin (admin) | 200 | none | test_get_generated.py::test_sc_adm_001_get_admin_200 |
| SC-ADM-002 | GENERATED | GET | /api/articles/999/ | admin (admin) | 404 | none | test_get_generated.py::test_sc_adm_002_get_admin_404 |
| SC-ADM-003 | GENERATED | POST | /api/articles/4/publish/ | admin (admin) | 200 | none | test_post_generated.py::test_sc_adm_003_post_admin_200 |
| SC-ADM-004 | GENERATED | PUT | /api/articles/4/ | admin (admin) | 200 | update_applied | test_put_generated.py::test_sc_adm_004_put_admin_200 |
| SC-ADM-005 | GENERATED | PATCH | /api/insecure/articles/3/ | admin (admin) | 200 | partial_update_applied | test_patch_generated.py::test_sc_adm_005_patch_admin_200 |
| SC-ADM-006 | GENERATED | DELETE | /api/articles/2/ | admin (admin) | 204 | resource_deleted | test_delete_generated.py::test_sc_adm_006_delete_admin_204 |
| SC-ADM-007 | GENERATED | DELETE | /api/articles/999/ | admin (admin) | 404 | resource_still_absent | test_delete_generated.py::test_sc_adm_007_delete_admin_404 |
| SC-CFG-001 | GENERATED | GET | /api/insecure/articles/ | user (carol) | 200 | none | test_get_generated.py::test_sc_cfg_001_get_user_200 |
| SC-CFG-002 | GENERATED | GET | /api/insecure/articles/ | admin (admin) | 200 | none | test_get_generated.py::test_sc_cfg_002_get_admin_200 |
| SC-CFG-003 | GENERATED | POST | /api/insecure/articles/ | user (alice) | 405 | count_unchanged | test_post_generated.py::test_sc_cfg_003_post_user_405 |
| SC-CFG-004 | GENERATED | DELETE | /api/insecure/articles/2/ | user (carol) | 404 | resource_unchanged | test_delete_generated.py::test_sc_cfg_004_delete_user_404 |
| SC-HTB-001 | GENERATED | GET | /api/articles/1/publish/ | owner (alice) | 405 | none | test_get_generated.py::test_sc_htb_001_get_owner_405 |
| SC-HTB-002 | GENERATED | GET | /api/insecure/articles/999/ | user (carol) | 404 | none | test_get_generated.py::test_sc_htb_002_get_user_404 |
| SC-HTB-003 | GENERATED | PUT | /api/articles/1/publish/ | owner (alice) | 405 | resource_unchanged | test_put_generated.py::test_sc_htb_003_put_owner_405 |
| SC-HTB-004 | GENERATED | DELETE | /api/insecure/articles/ | user (bob) | 405 | count_unchanged | test_delete_generated.py::test_sc_htb_004_delete_user_405 |
| SC-IDV-001 | GENERATED | POST | /api/articles/ | user (carol) | 400 | count_unchanged | test_post_generated.py::test_sc_idv_001_post_user_400 |
| SC-IDV-002 | GENERATED | POST | /api/articles/ | user (carol) | 400 | count_unchanged | test_post_generated.py::test_sc_idv_002_post_user_400 |
| SC-IDV-003 | GENERATED | POST | /api/articles/ | user (carol) | 400 | count_unchanged | test_post_generated.py::test_sc_idv_003_post_user_400 |
| SC-IDV-004 | GENERATED | POST | /api/articles/ | user (carol) | 400 | count_unchanged | test_post_generated.py::test_sc_idv_004_post_user_400 |
| SC-IDV-005 | GENERATED | PUT | /api/articles/1/ | owner (alice) | 400 | resource_unchanged | test_put_generated.py::test_sc_idv_005_put_owner_400 |
| SC-IDV-006 | GENERATED | PUT | /api/articles/3/ | owner (bob) | 400 | resource_unchanged | test_put_generated.py::test_sc_idv_006_put_owner_400 |
| SC-IDV-007 | GENERATED | PUT | /api/articles/2/ | admin (admin) | 400 | resource_unchanged | test_put_generated.py::test_sc_idv_007_put_admin_400 |
| SC-IDV-008 | GENERATED | PATCH | /api/articles/2/ | owner (alice) | 400 | resource_unchanged | test_patch_generated.py::test_sc_idv_008_patch_owner_400 |
| SC-IDV-009 | GENERATED | PATCH | /api/articles/4/ | owner (bob) | 400 | resource_unchanged | test_patch_generated.py::test_sc_idv_009_patch_owner_400 |
| SC-IDV-010 | GENERATED | PATCH | /api/insecure/articles/3/ | user (alice) | 403 | resource_unchanged | test_patch_generated.py::test_sc_idv_010_patch_user_403 |
| SC-MAS-001 | GENERATED | POST | /api/articles/ | user (carol) | 201 | count_plus_one | test_post_generated.py::test_sc_mas_001_post_user_201 |
| SC-MAS-002 | GENERATED | POST | /api/articles/ | admin (admin) | 201 | count_plus_one | test_post_generated.py::test_sc_mas_002_post_admin_201 |
| SC-MAS-003 | GENERATED | PUT | /api/articles/1/ | owner (alice) | 200 | update_applied | test_put_generated.py::test_sc_mas_003_put_owner_200 |
| SC-MAS-004 | GENERATED | PUT | /api/articles/4/ | owner (bob) | 200 | update_applied | test_put_generated.py::test_sc_mas_004_put_owner_200 |
| SC-MAS-005 | GENERATED | PATCH | /api/articles/2/ | owner (alice) | 200 | partial_update_applied | test_patch_generated.py::test_sc_mas_005_patch_owner_200 |
| SC-MAS-006 | GENERATED | PATCH | /api/insecure/articles/3/ | user (carol) | 403 | resource_unchanged | test_patch_generated.py::test_sc_mas_006_patch_user_403 |
| SC-OBJ-001 | GENERATED | GET | /api/articles/3/ | user (carol) | 200 | none | test_get_generated.py::test_sc_obj_001_get_user_200 |
| SC-OBJ-002 | GENERATED | GET | /api/insecure/articles/4/ | user (carol) | 404 | none | test_get_generated.py::test_sc_obj_002_get_user_404 |
| SC-OBJ-003 | GENERATED | PUT | /api/articles/2/ | user (bob) | 404 | resource_unchanged | test_put_generated.py::test_sc_obj_003_put_user_404 |
| SC-OBJ-004 | GENERATED | PATCH | /api/articles/4/ | user (carol) | 404 | resource_unchanged | test_patch_generated.py::test_sc_obj_004_patch_user_404 |
| SC-OBJ-005 | GENERATED | PATCH | /api/insecure/articles/2/ | owner (alice) | 200 | partial_update_applied | test_patch_generated.py::test_sc_obj_005_patch_owner_200 |
| SC-OBJ-006 | GENERATED | DELETE | /api/articles/4/ | user (alice) | 404 | resource_unchanged | test_delete_generated.py::test_sc_obj_006_delete_user_404 |
| SC-OBJ-007 | GENERATED | DELETE | /api/insecure/articles/4/ | owner (bob) | 204 | resource_deleted | test_delete_generated.py::test_sc_obj_007_delete_owner_204 |
| SC-STA-001 | GENERATED | GET | /api/articles/1/ | owner (alice) | 200 | none | test_get_generated.py::test_sc_sta_001_get_owner_200 |
| SC-STA-002 | GENERATED | POST | /api/articles/1/publish/ | owner (alice) | 200 | none | test_post_generated.py::test_sc_sta_002_post_owner_200 |
| SC-STA-003 | GENERATED | POST | /api/articles/999/publish/ | user (bob) | 404 | none | test_post_generated.py::test_sc_sta_003_post_user_404 |
| SC-STA-004 | GENERATED | PATCH | /api/insecure/articles/3/ | user (alice) | 403 | resource_unchanged | test_patch_generated.py::test_sc_sta_004_patch_user_403 |
| SC-TOK-001 | GENERATED | GET | /api/insecure/articles/1/ | anonymous (anonim) | 401 | none | test_get_generated.py::test_sc_tok_001_get_anonymous_401 |
| SC-TOK-002 | GENERATED | GET | /api/articles/1/publish/ | anonymous (anonim) | 401 | none | test_get_generated.py::test_sc_tok_002_get_anonymous_401 |
| SC-TOK-003 | GENERATED | POST | /api/insecure/articles/1/ | anonymous (anonim) | 401 | resource_unchanged | test_post_generated.py::test_sc_tok_003_post_anonymous_401 |
| SC-TOK-004 | GENERATED | PUT | /api/insecure/articles/3/ | anonymous (anonim) | 401 | resource_unchanged | test_put_generated.py::test_sc_tok_004_put_anonymous_401 |
| SC-TOK-005 | GENERATED | PATCH | /api/articles/4/ | anonymous (anonim) | 401 | resource_unchanged | test_patch_generated.py::test_sc_tok_005_patch_anonymous_401 |
| SC-TOK-006 | GENERATED | DELETE | /api/insecure/articles/4/ | anonymous (anonim) | 401 | resource_unchanged | test_delete_generated.py::test_sc_tok_006_delete_anonymous_401 |

## Tanılar (uyarılar ve hatalar)

| Senaryo | Kod | Önem | İleti | Ayrıntı |
|---|---|---|---|---|
| SC-CFG-003 | UNKNOWN_PAYLOAD_FIELD | warning | Gövdede endpoint özetinde yazılabilir olarak tanımlanmamış alan var; alan gönderilir ancak yan etki kontrolüne katılmaz | alanlar=['title'] |
| SC-CFG-003 | METHOD_NOT_IN_OPERATIONS | warning | POST bu endpoint'in işlemleri arasında yok; beklenen sonuç referanstan alınır | işlemler=['GET']; referans=405 |
| SC-HTB-001 | METHOD_NOT_IN_OPERATIONS | warning | GET bu endpoint'in işlemleri arasında yok; beklenen sonuç referanstan alınır | işlemler=['POST']; referans=405 |
| SC-HTB-003 | METHOD_NOT_IN_OPERATIONS | warning | PUT bu endpoint'in işlemleri arasında yok; beklenen sonuç referanstan alınır | işlemler=['POST']; referans=405 |
| SC-HTB-004 | METHOD_NOT_IN_OPERATIONS | warning | DELETE bu endpoint'in işlemleri arasında yok; beklenen sonuç referanstan alınır | işlemler=['GET']; referans=405 |
| SC-MAS-001 | UNKNOWN_PAYLOAD_FIELD | warning | Gövdede endpoint özetinde yazılabilir olarak tanımlanmamış alan var; alan gönderilir ancak yan etki kontrolüne katılmaz | alanlar=['owner'] |
| SC-MAS-002 | UNKNOWN_PAYLOAD_FIELD | warning | Gövdede endpoint özetinde yazılabilir olarak tanımlanmamış alan var; alan gönderilir ancak yan etki kontrolüne katılmaz | alanlar=['created_at', 'id'] |
| SC-MAS-003 | UNKNOWN_PAYLOAD_FIELD | warning | Gövdede endpoint özetinde yazılabilir olarak tanımlanmamış alan var; alan gönderilir ancak yan etki kontrolüne katılmaz | alanlar=['owner'] |
| SC-MAS-004 | UNKNOWN_PAYLOAD_FIELD | warning | Gövdede endpoint özetinde yazılabilir olarak tanımlanmamış alan var; alan gönderilir ancak yan etki kontrolüne katılmaz | alanlar=['id'] |
| SC-MAS-005 | UNKNOWN_PAYLOAD_FIELD | warning | Gövdede endpoint özetinde yazılabilir olarak tanımlanmamış alan var; alan gönderilir ancak yan etki kontrolüne katılmaz | alanlar=['created_at', 'owner'] |
| SC-MAS-006 | UNKNOWN_PAYLOAD_FIELD | warning | Gövdede endpoint özetinde yazılabilir olarak tanımlanmamış alan var; alan gönderilir ancak yan etki kontrolüne katılmaz | alanlar=['owner'] |
| SC-TOK-002 | METHOD_NOT_IN_OPERATIONS | warning | GET bu endpoint'in işlemleri arasında yok; beklenen sonuç referanstan alınır | işlemler=['POST']; referans=401 |
| SC-TOK-003 | METHOD_NOT_IN_OPERATIONS | warning | POST bu endpoint'in işlemleri arasında yok; beklenen sonuç referanstan alınır | işlemler=['DELETE', 'GET', 'PATCH', 'PUT']; referans=401 |

## Üretilen dosyalar (SHA-256)

| Dosya | SHA-256 |
|---|---|
| experiments/h6_final_scenario_expansion/layer_c/generated/rule_based/generated_tests/conftest.py | d273287a73c249766c488ed74f69372961211d0a7144d2845df2a2bc605ae68d |
| experiments/h6_final_scenario_expansion/layer_c/generated/rule_based/generated_tests/h304_support.py | 0ad749a5207ad47f4d9f228b09582b1ec52a82cf49db2e64e5dfe14d8da181c4 |
| experiments/h6_final_scenario_expansion/layer_c/generated/rule_based/generated_tests/pytest.ini | 606d3603fcc94bd2c4bb56092e228bb21ac4ba87adbef4e76263af728557d1e8 |
| experiments/h6_final_scenario_expansion/layer_c/generated/rule_based/generated_tests/test_delete_generated.py | c6a8c45dac41e2f8afe0e701e31cd164f51eab6f7d349c40053699404cf000e3 |
| experiments/h6_final_scenario_expansion/layer_c/generated/rule_based/generated_tests/test_get_generated.py | c12cea72e015c619ebb63e947cb784cd81d1d949a558b7480e564b06ab8a12e6 |
| experiments/h6_final_scenario_expansion/layer_c/generated/rule_based/generated_tests/test_patch_generated.py | ecf046a779db2a0e5e8afed1119e560b1a5f3e884d9c560f5673f9937aab21f5 |
| experiments/h6_final_scenario_expansion/layer_c/generated/rule_based/generated_tests/test_post_generated.py | 75d86e0f992eafb15ff1c20fe732adbadf1c4b8991bb3cf9e8b93290bbb2d441 |
| experiments/h6_final_scenario_expansion/layer_c/generated/rule_based/generated_tests/test_put_generated.py | 4b54db178ba031b99fe148e1b66bcfc171e9de1f41df68f7fe5498fada33ef8e |

## Girdiler (SHA-256)

| Girdi | SHA-256 |
|---|---|
| experiments/h3_04_rule_based_baseline/endpoint_summary.json | 47fa2ed25bd95a89fe93a72f3705c74c05780c2e614c50b7bf380b77d8c4344f |
| experiments/h6_final_scenario_expansion/layer_c/generator_inputs/reference_requirements.json | b2d25a68def1df3fdd173b51e3f0e7c715ff1dceae0ea34cd3636f81adef4b33 |
| benchmarks/reference_cases/ground_truth.schema.json | 3642e429bfbee234d7a43caf27f1a8a0d9afb623dc5dd02fad1232a0e4e997ef |
| experiments/h6_final_scenario_expansion/layer_c/generator_inputs/scenarios.json | 8e12035cf619e3ec017aa1964e8d58e2ea39158a3d5d5033a7eeceac387e701c |
| benchmarks/drf_fixtures/scenarios/scenarios.schema.json | 8ddca198ee2356648f6859111e87e1d73353188248a8c2122af47540b0f247a1 |
| benchmarks/drf_fixtures/sample_app/catalog/fixtures/users.json | 4a976c917b4e5d7ad511bc93a239b6ea6dc0bc4122d58b603bed5ab67a1e4e62 |
| benchmarks/drf_fixtures/sample_app/catalog/fixtures/articles.json | 7d3017e8c4324818b615bc076ab0bd76400f0c3b1472ec95a4fc7d674915989d |
