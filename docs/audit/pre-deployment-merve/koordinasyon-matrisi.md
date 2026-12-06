# Koordinasyon matrisi (Merve ↔ Reyyan)

Reyyan'ın dallarına push yapılmadı, PR'ları birleştirilmedi. Her birleştirme için ayrıca onay gerekir.

| Alan | Durum | Dal / PR | Sorumlu | Kanıt | Eksik | Çakışma riski | Bu çalışmanın katkısı |
|---|---|---|---|---|---|---|---|
| H1–H7 geriye dönük denetim | Açık taslak | #118 `docs/week-01-07-retrospective-audit` | Reyyan | PR belgeleri | Faz B matris sonuçları raporlanmamış; `.gitignore` çakışması | AI dalı bunun üstünde | 13 maddelik inceleme notu ([yorum olarak gönderildi](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/pull/118#pullrequestreview-6212485604)) |
| JWT yarışı, paylaşılan önbellek, giriş hız sınırı | Tamam, taslak | #120 `improvement/merve-pdq-auth-cache` | Merve | Linux 1132 / 0 failed; Compose 5/5 | CI'da Redis servisi | #62 (H8-05, Reyyan) dağıtım yapılandırması | Tamamı |
| Raporlama (İST-09) | Tamam, taslak | #121 `improvement/merve-pdq-reporting` | Merve | Linux 1135 / 0 failed; E2E 12/12 | — | `settings.py` (#120 ile) | Tamamı |
| AI: istem v6, aktör sözleşmesi, politika v2, iskelet birleştirme, güvenlik bulgusu, Groq hız sınırı | Push edildi, PR yok | `improvement/merve-pdq-ai` (#118 üstü) | Merve | PROGRESS ölçüm tabloları | Tam regresyon PR öncesi | #118 dosyaları: `prompt.py`, `validation/*`, `inputs.py`, `scenario_scoring.py`, `diagnose.py`, `score_corpus.py`; H7-02: `security_analysis.py`; H6-02: `providers.py`; `engines.py` | Tamamı |
| Senaryo envanteri doğrulaması | Push edildi | `improvement/merve-pdq-ai` | Merve (envanter toplayıcısı Reyyan) | `validation_pdq.json` | Boşluk analizi, yeni aile | `inventory.py` değiştirilmedi | Doğrulama betiği |
| Ürün kalitesi (hata sınırı, erişilebilirlik, yazı tipleri) | Tamam, taslak | #122 `improvement/merve-pdq-product-quality` | Merve | axe 22 → 0; vitest 382 (+#121 ile 393) | 500'de "tekrar dene" yok | #121 ile 3 ortak frontend dosyası (otomatik birleşiyor) | Tamamı |
| Mutasyon + kapsam | Push edildi | `improvement/merve-pdq-mutation` (AI dalı üstü) | Merve | `mutasyon-ve-kapsam.md` | İnsan incelemesi (19 + 6) | Yalnızca `experiments/pdq_mutation/` | Tamamı |
| PyGoat uyumluluk taraması | — | — | Reyyan | — | — | — | Yok |
| Nihai küme protokolü + bağımsız etiketleme | — | — | Reyyan (etiket yazarı istemi ayarlayan kişi olmamalı) | — | — | — | Yok; geliştirme kümesinin tavanda olduğu bulgusu (M-014) girdi |
| Sandbox güven sınırı | Açık | #114 / #68 | Reyyan | — | — | Politika v2 derinlemesine savunma | Politika bulguları (M-004) |
| Dağıtım güvenliği (H8-05) | Başlamadı | #62 | Reyyan | — | — | `CACHE_URL`, `core.E001` | Yok |

## Reyyan'a iletilecekler

1. #118 inceleme notu — gönderildi.
2. Entegrasyon sırası: #118 → `merve-pdq-ai` → `merve-pdq-mutation`. #118'e yeni commit gelirse AI dalına `merge`
   ile alınır (rebase/force yok).
3. #62'de `CACHE_URL`/Redis parolası ve `core.E001` davranışı korunmalı.
4. Nihai küme protokolü için: geliştirme kümesi yöntemleri ayırt etmiyor; zor senaryo sınıfları (toplu atama, sınır
   değeri, durum kodunu değiştirmeyen sızıntı) mutasyonda tüm yöntemlerin kör noktası.
