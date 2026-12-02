# H3-05 | LLM Tabanlı Pytest Üretim Raporu

> Üretici: `agent.test_generation.llm` v1.0.0 · Prompt: `pytest_v1` · Model: `groq/openai/gpt-oss-120b`.
> Beklenen durum kodları bağımsız referanstan (`ground_truth.json` → `secure_status`) alınmıştır.
> Cevap anahtarı meta (is_known_flaw, gözlenen kod, dev/test ayrımı) prompt'a konulmamıştır.

## Üretim durumları
| Durum | Adet |
|---|---|
| GENERATED | 8 |
| INVALID_SYNTAX | 0 |
| EMPTY_OUTPUT | 0 |
| LLM_ERROR | 0 |

## Üretilen testlerin metot dağılımı (GENERATED)
| HTTP metodu | Adet |
|---|---|
| GET | 2 |
| POST | 2 |
| PUT | 1 |
| PATCH | 3 |
| DELETE | 0 |

## Kaynak tüketimi (İST-12)
| Ölçüt | Adet |
|---|---|
| Prompt token | 5307 |
| Completion token | 1986 |
| Toplam token | 7293 |
| Toplam süre (ms) | 8309 |
| Ortalama süre (ms) | 1038 |

## Senaryo → üretim izlenebilirliği
| Senaryo | Durum | Metot | Token (p/c) | Süre (ms) | Not |
|---|---|---|---|---|---|
| SC-IDV-010 | GENERATED | PATCH | 691/355 | 1828 |  |
| SC-MAS-003 | GENERATED | PUT | 689/232 | 873 |  |
| SC-TOK-005 | GENERATED | PATCH | 680/192 | 778 |  |
| SC-OBJ-002 | GENERATED | GET | 688/236 | 797 |  |
| SC-ADM-003 | GENERATED | POST | 622/211 | 858 |  |
| SC-STA-004 | GENERATED | PATCH | 689/326 | 1283 |  |
| SC-CFG-003 | GENERATED | POST | 622/234 | 1115 |  |
| SC-HTB-001 | GENERATED | GET | 626/200 | 777 |  |
