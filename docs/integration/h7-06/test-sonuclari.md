# Test Sonuçları (H7-06)

| İş akışı | Commit | Çalıştırma | Sonuç |
|---|---|---|---|
| mvp-integration (H7-06 PR) | `77df7f9` | [47345231947](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47345231947) | başarılı |
| mvp-integration (main, H7-04 birleştirmesi) | `0d089f4` | [47343616313](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47343616313) | başarılı |
| h7-01-real-llm (gerçek Ollama; H7-05) | `e3f1029` | [47307622119](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47307622119) | başarılı (yeniden çalıştırılmadı; ürün kodu değişmedi) |
| h7-03-surprise-evaluation (H7-05 son ölçüm) | `cec3124` | [47303947131](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47303947131) | başarılı; 83/89 |

## `77df7f9` ayrıntısı

| Paket | Geçti | Başarısız | Atlandı |
|---|---|---|---|
| Django `check`, migration tutarlılığı, OpenAPI (uyarısız) | ✔ | 0 | — |
| Backend pytest (PostgreSQL) | 1083 | 0 | 12 |
| Frontend Vitest | 40/40 dosya | 0 | — |
| TypeScript typecheck ve production build | ✔ | 0 | — |
| Gerçek Docker izolasyon ve yürütme testleri | 6 | 0 | **0** (atlama kabul edilmez) |
| H7-06 canlı demo provası | 13 adım | 0 | — |
| H7-02 gerçek Docker sandbox E2E | 13 | 0 | — |
| H7-02 sandbox kapalı E2E | 8 | 0 | — |
| H7-01 E2E (JWT-RACE dahil) | 21 | 0 | — |
| H5-03 E2E (kilit, SMTP sıfırlama) | 30 | 0 | — |
| H6-02 / H6-06 / H6-07 betikleri | 12/12 · 15/16 · 12/13 | 0 beklenmeyen | E-12, A-10 kasıtlı davranış değişikliği (H7-05 D01) |
| H7-04 matris doğrulaması (`test_h7_04_traceability.py`) | 8 | 0 | — |
| Artık sandbox container'ı | 0 | — | — |

**12 atlanan backend testi:** İsteğe bağlı gerçek Docker/LLM testleri, backend işinde Docker veya anahtar
olmadığı için atlanır. Gerçek Docker testleri aynı iş akışının entegrasyon işinde zorunlu olarak (atlamasız)
çalışır. Gerçek LLM ise ayrı `h7-01-real-llm` iş akışında çalışır.

**Ara tur:** H7-06 demo adımının ilk koşusu (`485205e`, çalıştırma 47343692239) ürün dışı bir nedenle başarısız oldu.
Önceki E2E adımının Redis süreci aynı portu tutuyordu ve betik güvenli biçimde başlamayı reddetti. Adıma ayrı port
verildi (`77df7f9`); diğer tüm işler o turda da başarılıydı.

## Mühürlü veri kümesi

Hash denetimi H7-06 öncesi ve sonrası ok ([evidence/sealed_integrity_before.json](evidence/sealed_integrity_before.json),
[evidence/sealed_integrity_after.json](evidence/sealed_integrity_after.json)). İçerik açılmadı; demo için kullanılmadı.
Hash bütünlüğü bilimsel bağımsızlığı tek başına göstermez (bkz. [metrik-ozeti.md](metrik-ozeti.md) §2).
