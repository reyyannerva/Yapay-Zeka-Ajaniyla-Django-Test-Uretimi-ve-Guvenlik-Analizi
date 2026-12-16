# Gece Çalışması — Sabah Raporu

Dal: `docs/week-01-07-retrospective-audit` (taslak PR #118). `main`'e doğrudan commit, birleştirme veya zorla itme
yapılmadı. Tüm sayılar **geliştirme** verisidir. Ayrıntılı kayıt: [PROGRESS.md](PROGRESS.md).

## A. Özet
- İskelet destekli istem (v5) artık yanıtı iskelete deterministik olarak yerleştiriyor (`125433c`): 1.5B, 3B ve 7B
  modellerde üretilen testlerin **tamamı** yürütüldü (95/95), en düşük token ve sürede.
- Mutasyon skoru (56 eşdeğer olmayan mutant): kural tabanlı, v5, bilimsel direct-v2 ve hibrit **0,964**; direct-v2
  **0,929** (hedef ≥ 0,50; esneme hedefi ≥ 0,70).
- Doğrulayıcı tanımsız adları yakalıyor (F-024); AST keşif doğruluğu ve endpoint kapsamı ilk kez ölçüldü.

## B. Bütünlük
- Mühürlü H3-03 kümesi: yalnızca karma denetimi (`freeze.py sealed`) — değişmedi, içerik açılmadı.
- H7-03 dondurulmuş girdiler: 74 dosya, değişiklik yok (`freeze.py verify`).
- Nihai küme erişilmedi; yalnızca protokol yazıldı ([nihai-kume-protokolu.md](nihai-kume-protokolu.md)).

## C. CI
- `mvp-integration`, `h7-01-real-llm`, `h3-04-rule-based`: F-024 dahil son commit'lerde başarılı.
- Yerel: doğrulayıcı + LLM + mutasyon operatör testleri 143/143; gözlenen durum testleri 11/11. Postgres gerektiren
  backend testleri yalnızca CI'da koşuldu.

## D. Model ve istem taraması (qwen2.5-coder, Ollama, CPU çalıştırıcı)

| model / istem | yürütülen | PASS / FAIL | tamamlama tokenı | LLM süresi |
|---|---|---|---|---|
| 1.5B v5 (3 koşu) | 85/85, 95/95, 95/95 | aynı | 6934–7817 | 880–1008 s |
| 3B v5 (3 koşu) | 95/95 ×3 | 91 / 4 ×3 | 2468–2780 | 711–1211 s |
| 3B direct-v2 | 85/85 | 81 / 4 | 11280 | 3278 s |
| 7B v5 | 95/95 | 91 / 4 | 1425 | 2177 s |
| 7B direct-v2 / v3 / v4 / bilimsel / hibrit | 85/85 her biri | 81 / 4 | 7976–8809 | 4868–6403 s |

- 1.5B'de v3 (15/34 doğru) ve v4 (0/36 yürütülebilir) başarısızdı; 7B'de tüm istemler sorunsuz → istem duyarlılığı
  küçük model sınırı.
- 4 FAIL her koşuda aynı bilinen yetkilendirme kusurları (DST-04, EKP-07, SIP-16, KRS-12) → VERIFIED bulgu.
- 7B ve diğer istemler tek koşu; yalnızca 1.5B/3B + v5 tekrarlandı.

## E. Mutasyon (`mutation_ops_v1`, 64 mutant, 8 yoklamada eşdeğer)
- 49667201836 (`541acd8`): yukarıdaki skorlar; 0 harness hatası.
- Hayatta kalan 2 mutant: ekipman `/api/bakim-raporu/` anonim erişimi (H7-03 referansı dondurulmuş, senaryo
  eklenmedi) ve rota anonim 403→500 (test ERROR verdi; tutucu kural ERROR'ı öldürme saymaz).

## F. Senaryolar
- 258 tekil rol düzeyi senaryo, 13 uygulama ailesi; 10 yeni senaryo (SIP-17..20, KRS-18..21, ROT-04/05) hayatta
  kalan mutantlardan çıkarıldı ve özgün uygulamada bağımsız yoklamayla doğrulandı.

## G. Ölçümler
- AST keşfi (15 uygulama, çalışma zamanı URL çözümleyicisine karşı): yol F1 0,984; işlem F1 1,000; izin kümesi
  99/100 (0 yanlış); kimlik doğrulama 106/106. İyimser üst sınır (uygulamaları ekip yazdı).
- Endpoint kapsamı: kural tabanlı 16/16; LLM varyantları 0,842–0,938.
- Güvenlik F1: senaryo puanlayıcı FP=0, ancak pozitif örnek sayısı (2) anlamlı F1 için yetersiz.

## H. Düzeltilen bulgular
- F-024 (`d2c1b1a`): tanımsız ad denetimi + sabit eşlemeli import düzeltmesi. 640 kayıtlı testte NameError veren 70
  testin 70'i işaretlendi, kural tabanlı 86 testte yanlış pozitif yok. (Commit mesajındaki "1,031" hatalı; doğrusu 640.)
- F-026: teşhis özetinde red nedenleri sorun türüne göre sayılıyor (ürün raporu #121'e dokunulmadı).

## I. Madde düzeyi denetim
- 968 maddeden tohumlu tabakalı 40 madde tek tek kanıtla doğrulandı: 39 K, 1 KS; %95 aralık 0,871–0,996
  ([madde-orneklem-denetimi.md](madde-orneklem-denetimi.md)). Tam madde bazlı doğrulama yapılmadı.

## J. Onay bekleyen kararlar
- Varsayılan model/istem: öneri 3B + v5 (veya 1.5B + v5).
- Hibrit yeniden tasarımı: ölçülen tavan geliştirmede 2/38 senaryo.
- #114 süreç dışı gözlemci (Hafta 9, #68).
- F-026 için ayrı DB durumu (migrasyon).
- Gerçek PyGoat koşusu (türetilmiş çevrimdışı imaj + fixture, ≈3 gün).

## K. Yapılmayanlar ve sınırlar
- PyGoat çalıştırılmadı (yalnızca statik tarama). Kod kapsamı ve kaynak tüketimi ölçülmedi.
- Groq/Gemini için depo sırrı yok; yalnızca Ollama modelleri tarandı.
- Hafta 8–10 issue'larına, atamalara ve başka geliştiricinin dallarına/PR'larına dokunulmadı.
