# Bağımsız Küme Mührünün Commit Adımları (#73)

Bu belge, bağımsız nihai kümenin **yalnızca hash manifestini** depoya güvenle eklemek için izlenecek adımları
verir. Kural kaynakları şunlardır:

- [küme hazırlama kılavuzu §7](../evaluation/h10-02/kume-hazirlama-kilavuzu.md#7-mühürleme-ve-saklama);
- [nihai küme protokolü §4.3](../audit/week-01-07/nihai-kume-protokolu.md).

Bu belge o kuralları değiştirmez.

## Temel kurallar

- Depoya yalnızca `docs/evaluation/h10-02/nihai-kume-hash.json` girer. Proje kodu, gereksinim metni, `reference.json`,
  `ground_truth.json` ve kontrol raporu **girmez**.
- Hash commit'i **dondurma commit'inden önce** `main`'e ulaşır.
- Çapraz kontrolden sonra etiket değişirse manifest yeniden yayımlanır. Koşudan sonra etiket değişmez.
- Geliştirme oturumu küme klasörünü açmaz. Manifesti küme oturumu üretir. Muhafız, yalnızca bu tek dosyayı depo
  çalışma ağacına kopyalar.

## Adımlar

1. **Manifesti al.** Muhafız, küme oturumunun ürettiği `nihai-kume-hash.json` dosyasını şu konuma kopyalar:
   `docs/evaluation/h10-02/nihai-kume-hash.json`. Başka hiçbir dosya kopyalanmaz.
2. **İçerik sızıntısı denetimi.** Manifest yalnızca kılavuz §7.3'teki alanları içermelidir:
   - dosya yolu;
   - SHA-256;
   - oluşturma tarihi;
   - senaryo sayıları (toplam, açıklı, güvenli).

   Aşağıdaki komut, izin verilmeyen bir alan, 64 karakterlik onaltılık olmayan bir özet ya da uzun bir metin değeri
   bulursa hata verir. Komut yalnızca standart kütüphaneyi kullanır ve dosya içeriğini ekrana yazmaz:

   ```bash
   python - docs/evaluation/h10-02/nihai-kume-hash.json <<'PY'
   import json, re, sys
   d = json.load(open(sys.argv[1], encoding="utf-8"))
   ok_keys = {
       # yol ve özet (experiments/final_eval/kume.py ile aynı adlar)
       "yol", "dosya", "path", "file", "dosya_yolu", "ad", "name",
       "sha256", "sha_256", "hash", "ozet", "sha", "algorithm", "archive_sha256",
       # tarih ve sayılar
       "created_at", "created", "tarih", "olusturma_tarihi", "schema_version", "surum",
       "counts", "sayilar", "senaryo_sayilari", "total", "toplam", "vulnerable", "acikli", "secure", "guvenli",
       "files", "dosyalar",
   }
   hex64 = re.compile(r"[0-9a-fA-F]{64}")
   bad = []
   def walk(x, k=None):
       if isinstance(x, dict):
           for kk, v in x.items():
               # yol → özet sözlüğü biçimi: anahtar bir dosya yolu, değer 64 karakterlik özet
               if isinstance(v, str) and hex64.fullmatch(v) and ("/" in kk or "." in kk):
                   continue
               if kk not in ok_keys: bad.append(f"izin verilmeyen alan: {kk}")
               walk(v, kk)
       elif isinstance(x, list):
           for v in x: walk(v, k)
       elif isinstance(x, str):
           if k in ("sha256", "sha_256", "hash", "ozet", "sha", "archive_sha256") and not hex64.fullmatch(x):
               bad.append("geçersiz sha256")
           if len(x) > 200: bad.append(f"uzun metin değeri ({k})")
   walk(d)
   print("TEMİZ" if not bad else "\n".join(sorted(set(bad)))); sys.exit(1 if bad else 0)
   PY
   ```

   İzin verilen adlar, nihai koşu iş akışının doğrulayıcısıyla (`experiments/final_eval/kume.py`) aynıdır; `yol → özet`
   sözlük biçimi de kabul edilir. Bunların dışında bir alan adı varsa komut onu "izin verilmeyen alan" olarak
   gösterir. Alanın yalnızca yol, özet, tarih veya sayı taşıdığı elle doğrulanır ve `ok_keys` listesine eklenir.
   Belirsizlikte commit yapılmaz.
3. **Sayıları ekip kararıyla karşılaştır.** Toplam senaryo sayısı, ekip kararındaki 45 ile tutarlı olmalıdır. Bu
   sayı #73 gövdesindeki 30–40 aralığının dışındadır; sapma PA-01 kaydında belirtilmelidir.
4. **Nihai koşu doğrulayıcısıyla uyum.** Koşu iş akışı (`h10-02-nihai-kosu.yml`) mührü
   `docs/evaluation/h10-02/nihai-kume-hash.json` yolundan okur ve arşivdeki dosyalarla birebir karşılaştırır. Yol
   değiştirilmez.
5. **Commit ve PR.**

   ```bash
   git checkout main && git pull --ff-only
   git checkout -b docs/h10-04-kume-muhru
   git add docs/evaluation/h10-02/nihai-kume-hash.json
   git status --short        # yalnızca bu dosya görünmeli
   git commit -m "docs(h10-04): bağımsız nihai küme hash manifesti (mühür)" -m "Refs #73"
   git push -u origin docs/h10-04-kume-muhru
   gh pr create --base main --title "H10-04: bağımsız nihai küme mührü" --body "Refs #73. Yalnızca hash manifesti; içerik yok."
   ```

6. **Sıra denetimi.** PR, dondurma commit'inden (#71) önce birleştirilir. Birleştirme commit'inin SHA'sı ve tarihi
   #73'e yorum olarak yazılır. Bu yorum, kabul kriterindeki "Hash, nihai koşudan önce commit'lenmiş" maddesinin
   kanıtıdır.
7. **Etiket düzeltmesi olursa** 2–6. adımlar yeni manifestle tekrarlanır. Eski manifest geçmişte kalır; silinmez.
