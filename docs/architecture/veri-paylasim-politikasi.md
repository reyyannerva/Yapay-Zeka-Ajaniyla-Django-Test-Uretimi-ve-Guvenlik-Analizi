# Veri Paylaşım Politikası (İST-11, H7-04 G-07)

Bu belge, TestKalkan'ın kullanıcı projesinden hangi bilgileri dış hizmetlere gönderdiğini, nelerin saklandığını
ve nelerin hiçbir zaman saklanmadığını açıklar. Belgedeki her madde koddaki davranışa ve kod yolu belirtilen
testlere dayanır.

## 1. Kısa özet

| Yöntem / araç | Veri makineden çıkar mı? | Nereye gider? |
|---|---|---|
| Kural tabanlı üretim | Hayır | — |
| Ollama (yerel model) | Hayır. Compose ağı içindeki Ollama servisine gider. | Kendi sunucunuz |
| Groq / Gemini (bulut model) | **Evet.** Yalnızca §2'deki istem alanları gider. | Seçilen sağlayıcı |
| AST analizi, Bandit, `check --deploy`, test yürütme | Hayır. Yürütme `--network none` sandbox'ında yapılır. | — |

Bulut sağlayıcıya gönderilmesini istemediğiniz projelerde **kural tabanlı** yöntemi veya **Ollama**'yı seçin.

## 2. LLM sağlayıcısına giden bilgiler

İstem her senaryo için yalnızca şu üretim girdilerini içerir (`agent/test_generation/llm/prompt.py`):

- **Senaryo bilgileri:** senaryo kimliği, HTTP metodu, uç nokta yolu, rota adı ve parametreleri (URL satırı).
- **Kimlik bilgisi (aktör):** rol ve projenin fixture verisinden seçilen kullanıcı adı. Parola gönderilmez; kimlik doğrulama satırı `force_authenticate` / `force_login` ile kurulur.
- **İstek ve alanlar:**
  - referans kuralında tanımlanmışsa istek gövdesi (`request_body`);
  - AST'nin çıkardığı yazılabilir alan adları.
- **Beklentiler:** beklenen HTTP durum kodu ve beklenen davranış metni. İkisi de kullanıcının yüklediği referans gereksiniminden alınır.

**Gönderilmeyenler:**
- Kullanıcı projesinin **kaynak kodu** isteme konmaz. Test: `backend/core/tests/test_h9_04_edge_robustness.py::test_instructions_in_target_source_never_reach_the_prompt`. Bu test, kaynağa yerleştirilen bir kanaryanın bütün istem sürümlerinde isteme ve üretilen koda ulaşmadığını doğrular.
- Ayar dosyalarındaki değerler ve sırlar isteme konmaz. `settings_scan` yalnızca kural adlarını raporlar, değerleri çıkarmaz.
- Cevap anahtarı niteliğindeki üst veriler (bilinen kusur etiketi, gözlenen güvensiz durum, dev/test ayrımı) isteme konmaz.

**Fixture verisi uyarısı:** İsteme fixture'daki kullanıcı adları ve referans metinleri girer. Bulut sağlayıcı seçildiğinde fixture'larda ve referans metinlerinde **gerçek kişisel veri kullanmayın.**

## 3. Saklananlar ve saklanmayanlar

| Veri | Saklanır mı? | Ayrıntı |
|---|---|---|
| İstem metni | **Hayır** | `LlmCall` yalnızca sağlayıcı, model, amaç, token sayıları, gecikme ve durumu tutar (`backend/core/models/llm.py`). |
| Model yanıtı | Yalnızca doğrulanmış test kodu olarak | `GeneratedTest.source_code` |
| API anahtarları | **Hayır** (veritabanında, loglarda ve API'de yok) | Yalnızca sunucu ortamından okunur (`GROQ_API_KEY`, `GEMINI_API_KEY`). İstemciden anahtar veya servis adresi alınmaz. Model seçimi sunucudaki izin listesiyle sınırlıdır (`LLM_ALLOWED_MODELS`). |
| Sağlayıcı hata mesajı | Maskelenmiş ve kısaltılmış olarak | `LlmCall.error_message` ve `processing_metadata`. API'de ve loglarda yalnızca hata sınıfı görünür. Kanarya testleri: `backend/core/tests/test_h6_02_error_format_leakage.py`, `test_h6_02_llm_errors.py`. |
| Yüklenen ZIP arşivi | Evet, özel depolama alanında | `PROJECT_ARCHIVE_ROOT`. Arşiv yüklemede diske açılmaz; AST analizi bellekte yapılır. Bandit taraması ve sandbox yürütmesi için proje dosyaları geçici bir çalışma klasörüne yazılır ve iş bitince silinir (`core/security_analysis.py`, `core/sandbox/workspace.py`). |
| Analiz sonuçları ve raporlar | Evet | Veritabanı ve `REPORT_STORAGE_ROOT` |

**Saklama süresi:** Otomatik saklama süresi veya kendiliğinden silme politikası **tanımlı değildir.** Verilerin silinmesi işletmecinin sorumluluğundadır; bu bir sınırlılıktır.

## 4. Sağlayıcı tarafı

Groq ve Gemini'ye gönderilen istemlerin sağlayıcı tarafında nasıl işlendiği ve ne kadar saklandığı, ilgili
sağlayıcının kendi kullanım ve gizlilik koşullarına tabidir. TestKalkan bu koşulları değiştiremez ve
denetleyemez. Kurumsal veya gizli projelerde yerel Ollama kullanılması önerilir.

## 5. İlgili belgeler

- Dağıtımda kodun üçüncü tarafa gitmesi: `docs/deployment/h8-03/README.md`
- Model seçimi ve sağlayıcı karşılaştırması: `docs/audit/week-01-07/MODEL_SELECTION_DECISION.md`
- Gizli değer yönetimi: `backend/.env.example`, `.env.docker.example`
