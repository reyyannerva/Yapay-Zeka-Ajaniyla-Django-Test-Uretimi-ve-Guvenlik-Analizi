# Gerçek Docker kanıtları (CI artifact'ı)

Kaynak: GitHub Actions `mvp-integration` → `integration` işi, run
[47130332432](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/actions/runs/47130332432).

- PR başı: `77ed63e77d96558776f16efe51d4eed88e047d7b`.
- JSON'lardaki `commit` alanı: `52dc7cfeef9cda067a8dbbf54794af4e1d4d9ca8`. Bu, `pull_request` olayının PR başı ile `main`'den ürettiği birleştirme commit'idir.
- Dosyalar artifact'tan **değiştirilmeden** kopyalandı.
- Kopyalamadan önce yapılan tarama: JWT, CI veritabanı parolası, kanarya değeri, host yolu ve demo SECRET_KEY değeri bulunmadı.

| Dosya | İçerik |
|---|---|
| `docker-info.json`, `sandbox-image.json` | Daemon (Docker 28.0.4, cgroup v2, seccomp/AppArmor) ve image (kullanıcı 10001) |
| `real-docker/isolation.json` | `docker inspect` özeti ve container içi prob sonuçları |
| `real-docker/result_categories.json` | PASS/FAIL/ERROR (call/setup/teardown)/TIMEOUT/SKIPPED, toplama hatası, sahte olay ve nonce sızıntısı probları |
| `real-docker/oom.json`, `real-docker/total_timeout.json` | Bellek sınırı (137, OOM) ve toplam süre sınırı (host kill) |
| `real-docker/check_deploy_sample_app.json` | Ağsız sandbox'ta gerçek `manage.py check --deploy` |
| `real-docker/live_progress.json` | Üretim yolu `execute_run`: zaman damgalı API anlık görüntüleri, ETA, PostgreSQL satırları, bulgular, ikinci kullanıcı 404 |
| `e2e-gercek-docker-sonuclari.json` | Tarayıcı E2E (12 adım) |
| `canli-ilerleme-anlik-goruntuleri.json` | E2E sırasında 200 ms aralıklı gerçek API anlık görüntüleri (demo, kutuphane, sample_app) |
| `api-ornekleri-gercek-docker.json` | Gerçek istek ve yanıt örnekleri (token redakte) |
| `cleanup.json` | Koşu sonunda yetim sandbox container'ı: 0 |
| `ekran-goruntuleri/` | 03 canlı ETA, 04 demo sonuçları, 05 demo bulguları, 06 sample_app PASS/FAIL, 07 davranışsal bulgu |
