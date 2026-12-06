# Deploy hazırlık kontrol listesi (Merve'nin dalları açısından)

Public deploy bu çalışmanın kapsamı dışındadır. Liste, bu çalışmadaki değişikliklerin deploy'a girmeden önce neyi
gerektirdiğini gösterir. "Doğrulandı" yalnızca gerçekten koşulmuş bir kontrolü ifade eder.

## Birleştirme sırası (her merge için ayrıca onay)

1. PR #120 (auth/cache) ve PR #121 (raporlama) — ikisi de main tabanlı, birbirinden bağımsız. Ortak dosya yalnızca
   `backend/config/settings.py`; ikinci birleşen dal main'i alıp tam regresyonu yeniden koşmalı.
2. PR #118 (Reyyan) → `improvement/merve-pdq-ai` → `improvement/merve-pdq-mutation`. AI dalı #118 birleşmeden main'e
   gidemez. H8-01 sonrası #118'de yalnızca `.gitignore` çakışması var.

## Yapılandırma

| Kontrol | Kaynak | Durum |
|---|---|---|
| `CACHE_URL` (`redis://`/`rediss://`) backend ve worker'da tanımlı; yoksa `DEBUG=False` iken `core.E001` başlatmayı durdurur | PR #120 | Compose'ta doğrulandı (4 worker) |
| `ALLOW_PROCESS_LOCAL_CACHE` üretimde ayarlı değil | PR #120 | Operatör kontrolü |
| `LOGIN_THROTTLE_RATE` üretimde E2E değeri (`200/min`) değil | PR #120 | Operatör kontrolü |
| `JWT_REFRESH_LOCK_TTL_SECONDS` / `JWT_REFRESH_LOCK_WAIT_SECONDS` varsayılanları (10 / 3) | PR #120 | Testlerle doğrulandı |
| Rapor dosyaları için kalıcı volume (`MEDIA_ROOT/reports/`) | PR #121 | Compose E2E'de doğrulandı (silmede dosya kalkıyor) |
| LLM sağlayıcı anahtarı yalnızca `.env`'de; depoda ve günlükte yok | genel | `.env.example` güncel |
| Sandbox imajı (`testkalkan-sandbox:h7-02`) sunucuda inşa edilmiş; ağsız, root olmayan | H7-02 | Mevcut; bu çalışmada değişmedi |
| Deneyde kullanılan `testkalkan-sandbox:pdq-cov` imajı **deploy edilmez** | Aşama F | Yalnızca `experiments/` |
| `manage.py check --deploy` üretim ayarlarıyla | genel | Bu çalışmada koşulmadı; #62 (Reyyan) kapsamında |

## Davranış değişiklikleri (sürüm notu için)

- Redis erişilemezse refresh `503 service_unavailable` döner (kilitsiz rotasyona düşülmez); hazırlık ucu önbelleği de
  denetler.
- Giriş ve şifre sıfırlama uçları artık gerçekten hız sınırlıdır.
- Üretilen test politikası `generated_code_policy_v2`: önceki sürümün kabul ettiği bazı kaynaklar artık `INVALID`
  olur (585 gerçek kaynakta yeni red 0).
- İskelet destekli istemde (`pytest_v5_scaffold`) modelin tek assert satırı iskelete yerleştirilir; kayıtta
  `scaffold_assembled` alanı.
- Ürün varsayılan istemi/modeli değişmedi; Groq birincil sağlayıcı.

## Regresyon kanıtı (son ölçümler)

| Dal | Backend (Linux, Py 3.12, PostgreSQL) | Diğer |
|---|---|---|
| PR #120 | 1132 passed / 12 skipped / 0 failed (gerçek Redis 7) | Compose duman testi 5/5 |
| PR #121 | 1135 passed / 12 skipped / 0 failed | agent 279; vitest 320 + 23; tarayıcı E2E 12/12 |
| `improvement/merve-pdq-ai` | hedefli: generation + h6_02 43 passed / 2 skipped | agent 410 passed; tam regresyon PR öncesi koşulacak |

Atlananlar: isteğe bağlı gerçek Docker sandbox testleri (`TK_REAL_DOCKER`) ve Groq anahtarı gerektiren canlı LLM
testleri. CI'da Redis servisi olmadığından gerçek Redis testleri CI'da SKIP olur.
