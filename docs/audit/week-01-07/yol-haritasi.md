# Önceliklendirilmiş Yol Haritası ve Hafta 8–10 Bağımlılıkları

Bulgular: [bulgu-kaydi.csv](bulgu-kaydi.csv). Hiçbir issue açılmadı, kapatılmadı veya atanmadı.

## Aşamalar

| Aşama | İçerik | Bulgular | Efor (gün, tahmin) | Bağımlılık |
|---|---|---|---|---|
| A. Hemen (onayınla) | pytest_v2 birleştirme; rol bazlı tek beklenti istemi; kod güvenlik politikası | F-001, F-003, F-004 | 3–4 | — |
| B. Deney geçerliliği (Hafta 8 ile paralel) | Yeni nihai küme protokolü ve etiketleme; DIRECT tanımı kararı; senaryo puanlayıcısı | F-002, F-005, F-006, F-022 | 8–10 | Ekip kararı |
| C. Hafta 8 | Compose, canlı bağlantı, kilit dosyası, .env.example, sürüm kaydı, Gemini/Groq | F-010, F-013, F-014, F-015, F-021 | 7–8 | #58–#63 |
| D. Hafta 8–9 | Rapor: JSON, sonra seçilebilir PDF; kapsam ve metrik gösterimi | F-012, F-020 | 7 | Yeni issue |
| E. Hafta 9 | Mutasyon harness, PyGoat, güven sınırı, stres/kaynak | F-008, F-011, F-016, F-017, F-019, F-009 | 20 | B |
| F. Hafta 9–10 | Dondurulmuş tek nihai koşu; rapor, kılavuz, video, v1.0 | F-018 | 8+ | B, E |

**Kapasite uyarısı:** B–E toplamı, iki kişinin Hafta 8–10 mevcut görevlerine (H7-04 tahmini 27 ve 26 puan) ek
olarak kabaca 40 gün iştir. Hepsi sığmayabilir. Zorunlu sıra: B → rapor (D) → mutasyon (E) → PyGoat (E).
PyGoat uyumsuz çıkarsa sınırlılık olarak raporlanmalıdır.

## İş yükü dağılımı önerisi (atama değildir)

| Kişi | Ağırlık |
|---|---|
| Merve (AI/deney/arayüz görevleri: #59, #60, #63, #65, #67, #69, #71) | F-003 deneyi, F-005, F-006, F-014, nihai koşu, rapor arayüzü |
| Reyyan (backend/güvenlik/dağıtım: #58, #61, #62, #64, #66, #68) | F-004, F-010, F-013, F-019, rapor servisi, mutasyon harness |
| Ortak | F-002 protokolü: etiketleri yazan, istemi ayarlayan kişi olmamalı |

Ekibin S2 kararı: rapor görevi haftanın sorumlusu tarafından tamamlanır, kişi bazlı bölünmez.

## Sonraki kontrollü deneyler (onay gerektirir)

1. Aynı model, rol bazlı tek beklenti + tek istek (F-003). Küçük alt küme, sonra 34 vaka.
2. İsteğe yapılandırılmış sözleşme: rota (yapıldı), kullanıcı adı listesi, view türü, serializer alanları.
3. Daha güçlü model taraması (erişilebilirlik önce doğrulanır): Ollama'da daha büyük qwen2.5-coder boyutu (CI
   süre/bellek sınırı ölçülür); Groq açık ağırlıklı model (yetkili anahtar gerekir); Gemini (anahtar gerekir).
   Önce 10 vakalık eleme alt kümesi.
4. Düzeltme adımı: yalnızca teknik biçim hataları; kapsamı genişletmek ayrı karar.

Hedefler (taahhüt değil): doğrudan LLM ≥ %85, hibrit ≥ %95, ilk geçiş ≥ %90. Ölçüm geliştirme kümesinde yapılır;
nihai küme ayar için kullanılmaz.
