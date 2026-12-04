# Hafta 7 Teslim Özeti

**Önemli ayrım:**
- Issue tamamlanması ≠ ister gerçekleşmesi (16 isterin 7'si tamamlandı, 9'u kısmen; H7-04).
- MVP hazırlığı ≠ projenin tamamlanması (PDF rapor, Docker Compose ve nihai değerlendirme Hafta 8–10).

| Issue | Başlık | PR | Birleştirme | Durum | Kabul kriterleri | Kalan eylem |
|---|---|---|---|---|---|---|
| #52 | H7-01 Frontend–Backend–AI uçtan uca MVP entegrasyonu | #109, #111 | `0e09ef2`, `279469a` | Kapalı | Karşılandı (gerçek Ollama ile AC05 dahil) | — |
| #53 | H7-02 Güvenlik analizi ve test yürütme | #110 | `bfa865b` | Kapalı | Karşılandı | Güven sınırı → #114 (Hafta 9) |
| #54 | H7-03 Sürpriz girdi testleri | #112 | `b3b57ac` | Kapalı | Karşılandı (60/89; 9 kusur kaydı) | — |
| #55 | H7-04 İster gerçekleşme ve kanıt tablosu | #115 | `0d089f4` | Kapalı | AC01–AC11 karşılandı (AC11: [mervecaloglu incelemesi](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/pull/115#pullrequestreview-6193315560)) | — |
| #56 | H7-05 Entegrasyon hatalarının giderilmesi | #113 | `04b235f` | Kapalı | Karşılandı (83/89; 0 gerileme) | — |
| #57 | H7-06 Canlı demo, MVP doğrulama ve teslim | #116 | `a948b72` | Kapalı | AC01–AC10 karşılandı; ekip onayı ([mervecaloglu](https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi/pull/116#pullrequestreview-6193316046)) | — |

**MVP hazırlığı:** Ana akış gerçek bileşenlerle her PR'da prova edilir ve canlı gösterime teknik olarak hazırdır.
Sunum makinesi gereksinimi için bkz. [alternatif-demo-akislari.md](alternatif-demo-akislari.md).
