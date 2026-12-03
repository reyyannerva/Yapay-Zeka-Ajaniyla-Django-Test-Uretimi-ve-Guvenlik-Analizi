# H7-02 Devir Notları

## 1. Engelli kriterler: neden?

- Geliştirme konteynerinde Docker daemon yok (`/var/run/docker.sock` mevcut değil).
- `dockerd` başlatma girişimi izin denetimince reddedildi.
- Kullanıcı makinesine bağlanabilecek bir klasör de tanımlı değildi.

Şu yollara **bilinçli olarak** başvurulmadı:
- privileged container ile engeli aşmak;
- güvenilmeyen kodu host üzerinde çalıştırmak;
- izinsiz daemon kurmak.

Bu nedenle şu kriterler gerçek kanıt olmadan **açık** bırakıldı: AC01, AC02, AC03, AC05, AC19; ayrıca AC04, AC06, AC07, AC08, AC10 ve AC20'nin gerçek-Docker kısmı.

## 2. Docker bulunan bir ortamda doğrulama (sırayla)

```bash
docker build -t testkalkan-sandbox:h7-02 -f sandbox/Dockerfile sandbox
```

```bash
cd backend && TK_REAL_DOCKER=1 python -m pytest core/tests/test_h7_02_real_docker.py -v
```

Bu test şunları dener: ağ yok, uid 10001, salt okunur kök ve çalışma alanı, `/tmp` noexec, CapEff=0,
NoNewPrivs=1, socket yok, env temiz, PID sınırı, FAIL ve TIMEOUT sınıflandırması, container'ın silinmesi.

Uçtan uca gerçek yürütme için:

```bash
SANDBOX_ENABLED=true SANDBOX_IMAGE=testkalkan-sandbox:h7-02 bash e2e/h7-02/run.sh
```

> Mevcut E2E sandbox **kapalı** senaryoyu sınar. Sandbox açıkken H702-02, H702-04 ve H702-05 adımlarının
> beklentileri (UNAVAILABLE, 503) değişir. Gerçek yürütme senaryosu (EXECUTING → COMPLETED, test bazında
> satırlar, ETA, `check --deploy` VERIFIED bulguları) Docker ortamında E2E'ye eklenmelidir.

Ardından:
- izlenebilirlikteki ENGELLİ satırları güncellenir;
- Issue #53 yalnızca bu kanıtlarla kapatılır.

## 3. H7-05'e devredilen / bilinen sınırlılıklar

1. **Araçlar arası tekilleştirme boşluğu:** Bandit B105 (sabit parola dizgisi) ile checklist SECRET_KEY_HARDCODED
   aynı satırı (settings.py:7) gösterdiği hâlde ayrı bulgular olarak kalıyor. Anahtarları farklı. Satır düzeyinde
   bir eşleştirme kuralı eklenebilir.
2. **Migration uygulanmamış DB'de 500:** `findings/` ucu şema eksikliğinde 500 döndü. Yanıt gövdesi güvenli
   (H6-02 sözleşmesi, ayrıntı sızmıyor), ancak dağıtım betiğinde `migrate` adımı zorunlu tutulmalı.
3. **Projeye özgü bağımlılıklar:** Sandbox image'ı yalnızca sabit Django/DRF/pytest sürümlerini içerir; ağ
   kapalıdır. Ek paket isteyen projeler collection hatası verir ve bu açıkça raporlanır (sahte sonuç yok).
   Güvenli bağımlılık hazırlığı (çevrimdışı wheel önbelleği, allowlist) sonraki iş.
4. **Docker izolasyonu mutlak değil:** Üretimde ayrı bir host/VM ve gVisor/Kata önerilir. Docker'a erişen worker
   root eşdeğeri yetkiye sahiptir.
5. **Bandit stevedore uyarısı:** Worker logunda `Could not load 'sarif'` (`sarif_om` paketi yok). Yalnızca SARIF
   biçimlendiricisi etkilenir; JSON raporu çalışır. Zararsız.
6. **Rapor (PDF/JSON):** Yapılandırılmış veri hazır. Rapor üretimi H7-03 ve sonrasının kapsamı.

## 4. Operasyon

- Yetim kaynaklar: `python manage.py sandbox_cleanup` listeler; `--delete` siler. Yalnızca `testkalkan-run-<id>-*` container'larına ve `tk-run-*` dizinlerine dokunur; canlı çalışmalara dokunmaz.
- Bayat EXECUTING çalışmaları, `execute/` çağrısında `_expire_stale` ile FAILED (EXECUTION_INTERRUPTED) olarak kapatılır.
- Ayarlar:
  - `SANDBOX_ENABLED` (varsayılan false), `SANDBOX_AUTO_EXECUTE`, `SANDBOX_IMAGE`, `SANDBOX_WORK_ROOT`;
  - limit değişkenleri: yalnızca `HARD_CAPS` altına;
  - `SECURITY_STATIC_SCAN`.
