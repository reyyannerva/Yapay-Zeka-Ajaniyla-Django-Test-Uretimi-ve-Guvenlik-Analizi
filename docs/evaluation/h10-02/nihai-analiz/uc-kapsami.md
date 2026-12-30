<!-- experiments/final_analysis/uc_kapsami.py tarafından üretilir; elle düzenlemeyin. -->

# H10-02 — Nihai koşu: uç nokta kapsamı (betimsel)

Tanım `endpoint_coverage_v1` (`experiments/endpoint_coverage/coverage.py`): AST'nin keşfettiği (yol, metot) işlemlerinden yürütmede anlamlı sonuç (PASS ya da FAIL) veren en az bir testle sınananların oranı. Yedek kural testleri LLM kapsamına katılmaz. Ön kayıt gereği yalnızca betimseldir.

Referansın en az bir erişim kuralıyla hedeflediği işlem sayısı: 26/34. Kuralı olmayan işlemler hiçbir yöntemle kapsanamaz (tavan); payda tanım gereği değişmez.

| Koşu | Kapsanan işlem | LLM testleriyle kapsanan |
|---|---|---|
| Kural tabanlı | 21/34 (0,618) | — |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r1 | 22/34 (0,647) | 22/34 (0,647) |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r2 | 22/34 (0,647) | 22/34 (0,647) |
| İskelet destekli LLM (v5) · `qwen2.5-coder:1.5b` · r3 | 22/34 (0,647) | 22/34 (0,647) |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r1 | 13/34 (0,382) | 13/34 (0,382) |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r2 | 13/34 (0,382) | 13/34 (0,382) |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:1.5b` · r3 | 13/34 (0,382) | 13/34 (0,382) |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r1 | 16/34 (0,471) | 16/34 (0,471) |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r2 | 15/34 (0,441) | 15/34 (0,441) |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:1.5b` · r3 | 16/34 (0,471) | 16/34 (0,471) |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r1 | 20/34 (0,588) | 13/34 (0,382) |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r2 | 20/34 (0,588) | 13/34 (0,382) |
| Hibrit (hybrid-v2) · `qwen2.5-coder:1.5b` · r3 | 20/34 (0,588) | 13/34 (0,382) |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r1 | 22/34 (0,647) | 22/34 (0,647) |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r2 | 22/34 (0,647) | 22/34 (0,647) |
| İskelet destekli LLM (v5) · `qwen2.5-coder:3b` · r3 | 22/34 (0,647) | 22/34 (0,647) |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r1 | 22/34 (0,647) | 22/34 (0,647) |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r2 | 22/34 (0,647) | 22/34 (0,647) |
| Doğrudan LLM (direct-v2) · `qwen2.5-coder:3b` · r3 | 22/34 (0,647) | 22/34 (0,647) |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r1 | 22/34 (0,647) | 22/34 (0,647) |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r2 | 22/34 (0,647) | 22/34 (0,647) |
| Doğrudan LLM, bilimsel protokol · `qwen2.5-coder:3b` · r3 | 22/34 (0,647) | 22/34 (0,647) |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r1 | 22/34 (0,647) | 22/34 (0,647) |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r2 | 22/34 (0,647) | 22/34 (0,647) |
| Hibrit (hybrid-v2) · `qwen2.5-coder:3b` · r3 | 22/34 (0,647) | 22/34 (0,647) |

## Uygulama başına işlemler (kural tabanlı koşu)

| Uygulama | AST işlemi | Referansın hedeflediği | Kapsanan | Kapsanmayan | Referansta kuralı yok |
|---|---:|---:|---:|---|---|
| uygulama_1 | 11 | 10 | 10 | `GET /api/beyanlar/` | `GET /api/beyanlar/` |
| uygulama_2 | 11 | 8 | 7 | `DELETE /api/etkinlikler/{slug}/`, `DELETE /api/etkinlikler/{slug}/katilimlar/{pk}/`, `GET /api/etkinlikler/`, `POST /api/etkinlikler/{slug}/katilimlar/` | `DELETE /api/etkinlikler/{slug}/`, `GET /api/etkinlikler/`, `POST /api/etkinlikler/{slug}/katilimlar/` |
| uygulama_3 | 12 | 8 | 4 | `DELETE /api/basvurular/{pk}/`, `GET /api/basvurular/{pk}/`, `GET /api/ilanlar/`, `GET /api/ilanlar/{pk}/`, `PATCH /api/basvurular/{pk}/`, `PATCH /api/ilanlar/{pk}/`, `POST /api/ilanlar/{ilan_id}/basvurular/`, `PUT /api/ilanlar/{pk}/` | `DELETE /api/basvurular/{pk}/`, `GET /api/ilanlar/`, `GET /api/ilanlar/{pk}/`, `PATCH /api/basvurular/{pk}/` |
