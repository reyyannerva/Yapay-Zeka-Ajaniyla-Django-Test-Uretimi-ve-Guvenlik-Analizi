# Hafta 8–10 Devir Notları (H7-06)

Kanonik eksiklik listesi ve iş yükü önerisi H7-04'tedir ve burada tekrarlanmaz:
[eksiklik-listesi.md](../h7-04/eksiklik-listesi.md) (G-01…G-17),
[hafta-8-10-tamamlama-plani.md](../h7-04/hafta-8-10-tamamlama-plani.md). GitHub atamaları değiştirilmedi.

| Konu | Eksiklik | Hedef | Issue |
|---|---|---|---|
| Seçilebilir PDF rapor, JSON dışa aktarma, ürün içi metrik gösterimi, raporda kapsam bilgisi | G-01, G-02, G-16 | Hafta 8–9 | **Öneri: yeni görev** (mevcut issue'larda geliştirme görevi yok) |
| Docker Compose ile bütünleşik kurulum; `.env.example` güncellemesi | G-03 | Hafta 8 | #58, #59, #62, #63 |
| Gemini canlı doğrulaması; Groq'un güncel doğrulaması | G-04 | Hafta 8 | #60 |
| İstem sürümü ve çağrı ayarlarının kaydı | G-05 | Hafta 8 | #61 (öneri) |
| CPU/bellek ölçümü ve karşılaştırma | G-06 | Hafta 9 | #66 |
| Veri paylaşım politikası | G-07 | Hafta 9–10 | #68, #70 |
| Sonuç protokolü güven sınırı | G-08 | Hafta 9 | #114, #68 |
| Nihai bağımsız değerlendirme (temiz küme kararı) | G-09 | Hafta 9–10 | #69, #71 |
| Modelsiz sahiplik (H7-03 RDV-03…06), hibrit ERROR ikamesi, referansta istek gövdesi | G-10, G-12, G-14 | Hafta 9 | #67 (öneri) |
| BOLA/BFLA ayrımı; katalog dışı bulgulara özel öneri | G-11, G-17 | Hafta 9 | #68 (öneri) |
| AST router kökü | G-13 | Hafta 9 | #64 (öneri) |
| Eski belgelerde İST başlık uyuşmazlıkları | G-15 | Hafta 10 | #70, #71 |
| DIRECT_LLM üretim kalitesi (küçük yerel model) | D-07 | Hafta 9 | #67 |
| Mutasyon skoru; PyGoat kapsam tutarsızlığı | D-04, D-05 | Hafta 9–10 | #69 (karar) |

## Geriye dönük denetim birikimine H7-06 eklemeleri

H7-04 birikimi (D-01…D-14, [devir-notlari.md](../h7-04/devir-notlari.md)) korunur. H7-06'da eklenenler:

| # | Konu |
|---|---|
| D-15 | `.env.example` sandbox, izin listesi ve `CELERY_RESULT_BACKEND` değişkenlerini içermiyor |
| D-16 | Kısa yürütmeli projelerde yürütme ortasında pozitif ETA gözlenemez; ETA görünürlüğü için arayüz anlatımı |
| D-17 | Ardışık E2E adımlarının sabit Redis portları (CI'da port çakışması yaşandı; adım bazında ayrı port verildi) |
| D-18 | Sunum makinesinde Docker/WSL2 yok; canlı demo ortamı hazırlığı |
