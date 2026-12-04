# Hafta 1–7 Denetimi ve Faz II — İlerleme (devam noktası)

Dal: `docs/week-01-07-retrospective-audit` (taslak PR #118; birleştirilmedi). Taban `main` @ `aef5f1c`.

## Faz A — tamam (commit'ler `0801bc4`…`cf7748a`)
- Bytecode: `.gitignore`; izlenen 4 `.pyc` kaldırıldı (H7-03 bütünlük manifesti `__pycache__` hariç tutuyor). `1cf51aa` boş commit (yanlışlıkla; içerik `d1f2c46`'da kaldırılmıştı).
- DST-09-USER gerilemesi: kök neden — v2 istemindeki istek satırı atamasız (`api_client.put(...)`). `pytest_v3` istek satırını `response = ...` ile verir. Varsayılan istem: `pytest_v3`.
- Sürümlü istemler: v1 (dondurulmuş, `prompt_v1.py`), v2, v3, v4 (tek role özgü), v5_scaffold (iskelet destekli; doğrudan LLM sayılmaz). Atıf: v1 `unstructured_llm`, v2–v4 `structured_context_llm`, v5 `scaffold_assisted_llm`.
- F-004 güvenlik politikası: `agent/test_generation/validation/policy.py` (`generated_code_policy_v1`), engelleyici, düzeltilmez, DB `REJECTED_POLICY`.
- F-005: `GENERATION_DIRECT_LLM_REFERENCE_FILTER=false` ile önerideki doğrudan LLM (referans filtresiz; politika/sözdizimi/izole yürütme korunur). Protokol çalışma meta verisinde `generation.protocol`.
- Senaryo düzeyi puanlayıcı: `agent/evaluation/scenario_scoring.py` (`scenario_score_v1`) + 12 test.
- Teşhis matrisi (7 varyant): `.github/workflows/audit-llm-diagnostic.yml`; çalıştırma 47406266425 (`cf7748a`).

## Faz C — sürüyor
- Envanter: `experiments/scenario_inventory/` — 198 satır, 190 tekil rol düzeyi senaryo (aile etiketleri birleştirilmeden; sample_app iki etikette, ekipman_varyant varyant).
- İstek gövdesi desteği (`request_body`, isteğe bağlı, ≤4096 karakter, ≤4 düzey; yalnızca veri): serializer, frontend doğrulayıcı, proje referansı vakaları.
- F-009 slug kaynak eşleme: proje referansı + planlayıcı (snapshot kayıt pk'sıyla).
- Sıradaki: yeni aileler `siparis_api`, `kurs_api` (gövde/girdi doğrulama, slug, namespace, generic view, FBV) + geliştirme etiketleri; teşhis koşusu.

## Bekleyen
Faz B sonuçları (matris), Faz D (mutasyon, PyGoat, kapsam), Faz E (madde düzeyi denetim), nihai küme protokolü belgesi.
