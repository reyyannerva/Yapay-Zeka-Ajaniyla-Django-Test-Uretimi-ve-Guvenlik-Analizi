# Bilimsel Yöntem, Metrikler ve Veri Bağımsızlığı

## 1. H3-03 kümesinin bağımsızlığı (içerik açılmadan, belgelerden)

- Küme 62a7929 ile oluşturuldu; içeriği o tarihten beri değişmedi (hash ok).
- `ground_truth.json` H3-04 ve H3-05'te üretici girdisiydi; H3-06'da resmî değerlendirmede kullanıldı.
- 18 senaryo kimliği, beklentiler ve 3 kusur etiketi `evaluation_manifest.json` ve `methodology.md` içinde açık.
- Ürün sample_app için `ground_truth.json`'u çalışma zamanında okur; CI `test_set.json`'u ayrıştırır.
- Ayar (tuning) için kullanıldığına dair kanıt yok.

**Sonuç:** Nihai bağımsız değerlendirme için kullanılamaz. Bu denetimde de açılmadı. H7-03 fixture'ları artık
geliştirme verisidir (bu denetimdeki istem düzeltmesi onların üzerinde yapıldı).

## 2. Önerilen nihai değerlendirme protokolü

1. **Ayrım:** geliştirme (mevcut fixture'lar, H7-03, `experiments/audit_llm_diag`), doğrulama (1 yeni proje
   ailesi), nihai (en az 2 yeni proje ailesi + sabitlenmiş PyGoat modülleri). Ayrım proje ailesi düzeyinde.
2. **Boyut:** 30–40 senaryo (form), pozitif ve negatif dengeli; her pozitifte endpoint, açıklık türü, beklenen
   davranış ve beklenen test kanıtı yazılı.
3. **Bağımsızlık:** beklentiler hedef gözlemlenmeden, gereksinimden yazılır; yazan kişi üretim istemini
   ayarlayan kişi olmaz; ikinci kişi çapraz kontrol eder.
4. **Gizlilik:** nihai küme ve etiketler ayar bitene dek depoya açık eklenmez (şifreli arşiv veya ayrı özel depo);
   yalnızca hash yayımlanır.
5. **Dondurma:** ürün commit'i, istem sürümü, model ve ayarlar, puanlama betiği koşudan önce sabitlenir.
6. **Tek koşu;** sonuç ne olursa olsun raporlanır; küme değiştirilmez (form risk planı).

## 3. Metrik doğruluğu

| Metrik | Doğru tanım | Mevcut sorun |
|---|---|---|
| İlk geçiş çalıştırılabilirlik | PASS/FAIL (düzeltmesiz) / tüm üretilen | MVP ölçümlerinde raporlanmıyordu; bu denetimde `compare.py` hesaplıyor |
| Düzeltme sonrası | Ayrı raporlanır | — |
| Senaryo başarısı (H7-03) | Beklenen davranışla uyum | Beklenen atlama da "başarılı" sayılıyor (34 vakada 2); üretim başarısından ayrı gösterilmeli |
| Senaryo F1 | Form: dört koşullu eşleşme, tekilleştirme | Uygulanmadı (F-006) |
| Bulgu F1 | Ayrı ölçüm | Form hedefi yerine kullanılmamalı |
| Test PASS oranı | Hedef kusuru FAIL olabilir | Başarı ölçütü değil |
| Mutasyon | Öldürülen / eşdeğer olmayan | Yok |
| Endpoint/kod kapsamı | Form tanımı | Yok |

Etiketsiz kullanıcı projelerinde F1 veya mutasyon skoru **gösterilmemelidir**; bunlar araştırma kümesi
ölçümleridir. İST-09'daki "başarı ölçümleri" ürün içinde çalıştırılabilirlik, kapsam ve yürütme sayıları olmalıdır.
