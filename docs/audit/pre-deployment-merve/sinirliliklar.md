# Sınırlılıklar

Bu çalışmanın sonuçları aşağıdaki sınırlar içinde okunmalıdır. Ölçülmemiş bir değer tahminle doldurulmadı.

## Veri

- Tüm yapay zekâ ve mutasyon ölçümleri **geliştirme** fixture'larındadır (`destek_api`, `ekipman_api`, `rota_api`,
  `kurs_api`, `siparis_api`). Mühürlü H3-03 kümesi açılmadı; gelecekteki nihai küme oluşturulmadı ve koşulmadı.
- Geliştirme kümesi tavandadır (v6 ile 34/34). Bu küme talimat izlemeyi ve derleme başarısını ölçer; modelin test
  tasarımı yeteneğini ölçmez. Yöntemler arası farkın genellenebilir kanıtı için bağımsız etiketlenmiş nihai küme
  gerekir (etiket yazarı istemi ayarlayan kişi olmamalı).
- Senaryo sayısı (217 tekil / 12 aile) mevcut referanslardan türetilmiş bir alt sınırdır; yeni aile yazılmadı ve
  eksen × aile boşluk analizi yapılmadı.

## Modeller

- Yeni model indirilmedi. Yerel: qwen2.5-coder 1.5b/7b, qwen2.5:3b, llama3.1:8b, qwen3:8b. Groq: API listesinde
  görünen modeller (ücretsiz katman). Gemini için anahtar olmadığından ölçüm yok.
- Model eleme (8 model) tek koşudur; 3 tekrar yalnızca seçilen yapılandırmalarda (1.5b CI, 7b ve Groq gpt-oss-120b)
  yapıldı. Sıcaklık 0'da bile 1.5b'de tekrarlar arası 1 senaryo fark görüldü.
- Gecikmeler yerel donanıma (RTX 4060) ve Groq'un o anki yüküne bağlıdır; karşılaştırmalı değil, gösterge niteliğindedir.

## Mutasyon ve kapsam

- 68 mutant, beş küçük uygulama (proje başına 8–18). İşleçler güvenlik ve doğrulama davranışına odaklıdır; genel
  amaçlı mutasyon aracı kullanılmadı.
- Testler yalnızca HTTP durum kodunu doğrular; durum kodunu değiştirmeyen bozulmalar (ör. listeye başkalarının
  kaydının girmesi) yakalanamaz.
- 19 eşdeğer aday ve 6 belirsiz mutant **insan incelemesi bekliyor**; eşdeğerlik iddia edilmedi. Skor bu yüzden alt ve
  üst sınırla verildi.
- Testler her yöntemin yalnızca ilk tekrarından alındı.
- Kod kapsamı yalnızca hedefin davranış dosyalarında (views, permissions, serializers, models) ölçüldü; endpoint
  kapsamının paydası ürünün AST analizinin keşfettiği işlemlerdir (keşfedilmeyen uç paydaya girmez).

## Güvenlik

- Politika v2 derinlemesine savunma katmanıdır, güven sınırı değildir. Bilinçli açık bırakılanlar `bulgu-kaydi.md`'de.
  Güven sınırı sandbox'tır (#114, Reyyan).
- Gerçek Redis testleri yerelde koşuldu; CI'da Redis servisi olmadığı için orada SKIP olur.

## Süreç

- AI ve mutasyon dalları PR #118'in üstündedir; #118 birleşmeden main'e gidemez.
- PR #118 inceleme notu kullanıcı onayıyla yorum olarak gönderildi (2026-12-06); onay ya da değişiklik talebi değildir.
- Tarayıcı turu yapıldı (PR #122), ama öneri formu İST-01…16 için madde madde delta denetimi yapılmadı; Reyyan'ın
  uyum matrisi (#118) bu konuda esas kaynaktır. Tur yükleme sürelerini geliştirme sunucusunda ölçtüğü için süreler
  karşılaştırılmadı.
- Windows geliştirme makinesindeki 29 backend FAIL ortamsaldır (POSIX sandbox yolu); bütün regresyonlar Linux
  konteynerinde koşuldu.
