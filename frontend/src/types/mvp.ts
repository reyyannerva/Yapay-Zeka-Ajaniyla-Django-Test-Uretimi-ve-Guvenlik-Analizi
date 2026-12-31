// H7-01 / #52 — gerçek backend sunum API'lerinin tipleri (docs/api/openapi.yaml):
// AnalysisRunAst, GenerationSummary (AnalysisRunDetail.generation), GenerationOptions, GeneratedTest (H6-03).
// `null` her yerde "bilinmiyor / henüz yok" demektir; boş dizi veya 0 ile karıştırılmaz.
import type { AnalysisMethod, LlmProvider, TestExecutionStatus } from './analysis-run';
import type { HttpMethod } from './reference-requirement';

export interface AstAuthentication {
  /** null: kimlik doğrulama sınıfları statik olarak çıkarılamadı. */
  classes: string[] | null;
  classes_source: string | null;
  evidence: string | null;
  required_safe: boolean | null;
  required_unsafe: boolean | null;
}

export interface AstAuthorization {
  /** null: bilinmiyor — herkese açık anlamına GELMEZ. [] : açıkça izin sınıfı yok. */
  permission_classes: string[] | null;
  source: string | null;
  evidence: string | null;
  object_level: string | null;
  staff_only: boolean | null;
  django_permissions: string[] | null;
}

export interface AstOperation {
  endpoint: number | null;
  endpoint_id: string | null;
  path: string;
  http_method: HttpMethod;
  url_name: string | null;
  view: { name: string | null; module: string | null; type: string | null; kind: string | null; file: string | null; line: number | null };
  route_source: { file: string | null; line: number | null };
  action: string | null;
  authentication: AstAuthentication;
  authorization: AstAuthorization;
  csrf_exempt: boolean | null;
  uncertainties: string[];
  is_supported: boolean | null;
  unsupported_reason: string | null;
}

export interface AstSettingsFinding {
  rule: string | null;
  setting: string | null;
  observed: string | null;
  context: string | null;
  file: string | null;
  line: number | null;
  /** AST gözlemi doğrulanmış açık değildir (backend her zaman false gönderir). */
  verified_vulnerability: boolean;
}

export interface AnalysisRunAst {
  /** false: AST analizi henüz çalışmadı. */
  available: boolean;
  status: 'complete' | 'partial' | 'failed' | null;
  analyzer: { name: string | null; version: string | null; mode: string | null } | null;
  root_urlconf: string | null;
  stats: { endpoints?: number; operations?: number; unresolved?: number; methods?: Partial<Record<HttpMethod, number>> } | null;
  error_code: string | null;
  operations: AstOperation[];
  settings_findings: AstSettingsFinding[];
  unresolved: { kind: string | null; reason: string | null; file: string | null; line: number | null }[];
  excluded_count: number;
}

export interface GenerationSummary {
  method_requested: AnalysisMethod;
  /** Fallback uygulandıysa RULE_BASED. */
  method_used: AnalysisMethod | null;
  provider_requested: LlmProvider | null;
  model_requested: string | null;
  /** Yalnızca LLM yolu hatasız tamamlandıysa dolu. */
  provider_used: LlmProvider | null;
  model_used: string | null;
  fallback_applied: boolean;
  /** LLM_QUOTA, LLM_TIMEOUT… ; boş: LLM hatası yok veya kullanılmadı. */
  llm_error_code: string;
  /** Güvenli katalog mesajı. */
  llm_error_message: string;
  generated_count: number;
  scenario_count: number | null;
  input_source: string | null;
  skipped_scenarios: { scenario_id: string; code: string }[];
  /** H10-07: AST işlemlerinden referansta kuralı olmayanlar; bunlar için beklenen davranış üretilmez. Eski kayıtlarda null. */
  reference_coverage?: ReferenceCoverage | null;
  ast: { status: string | null; endpoints: number | null; operations: number | null; unresolved: number | null; excluded: number | null } | null;
  /** H8-06 (İST-13): yöntem protokolü; kural tabanlıda prompt_version null. Eski kayıtlarda alan olmayabilir. */
  protocol?: GenerationProtocol | null;
  /** LLM çağrılarında gerçekten kullanılan ayarların farklı değer kümeleri; kural tabanlıda boş. */
  llm_settings?: LlmCallSettings[];
  /** H10-03 / G-18 (İST-13): analizi üreten uygulama sürümü; commit verilmemişse null. Eski kayıtlarda null. */
  app_version?: { version: string; commit: string | null } | null;
}

export interface GenerationProtocol {
  protocol_version: string | null;
  prompt_version: string | null;
  llm_attribution: string | null;
  reference_filtering: boolean | null;
  security_policy: string | null;
}

export interface LlmCallSettings {
  prompt_version: string | null;
  temperature: number | null;
  max_tokens: number | null;
}

export interface ProviderOption {
  provider: LlmProvider;
  label: string;
  models: string[];
  default_model: string | null;
  /** Sunucuda yapılandırma var; erişilebilirlik garanti değildir. */
  configured: boolean;
}

export interface GenerationOptions {
  methods: AnalysisMethod[];
  default_method: AnalysisMethod;
  default_provider: LlmProvider;
  providers: ProviderOption[];
}

export type ApiValidationStatus = 'PENDING' | 'VALID' | 'INVALID_SYNTAX' | 'REJECTED_POLICY';

/** GET /api/generated-tests/?analysis_run=<id> satırı (kaynak kod hariç). */
export interface ApiGeneratedTest {
  id: number;
  analysis_run: number;
  test_module: string;
  test_name: string;
  generation_method: 'LLM' | 'RULE_BASED';
  requirement_code: string;
  role: string;
  expected_status: number | null;
  is_security_test: boolean;
  http_method: HttpMethod | null;
  validation_status: ApiValidationStatus;
  repair_count: number;
  has_original_source: boolean;
  /** Son yürütme denemesinin durumu; hiç yürütülmediyse null. */
  latest_execution_status: TestExecutionStatus | null;
  created_at: string;
  updated_at: string;
}

export interface ApiTestExecution {
  id: number;
  attempt_number: number;
  status: TestExecutionStatus;
  observed_status: number | null;
  started_at: string | null;
  finished_at: string | null;
  duration_ms: number | null;
  error_type: string | null;
  error_origin: string | null;
  error_summary: string;
}

/** GET /api/generated-tests/{id}/ */
export interface ApiGeneratedTestDetail extends ApiGeneratedTest {
  /** Nihai Pytest kodu — güvenilmeyen metin, yalnızca düz metin olarak gösterilir. */
  source_code: string;
  /** Düzeltme yapıldıysa ilk üretim kodu; yoksa boş. */
  original_source_code: string;
  code_sha256: string;
  validation_errors: unknown[];
  generation_metadata: Record<string, unknown>;
  executions: ApiTestExecution[];
}

/** H10-07: referans kapsam denetimi (GenerationSummary.reference_coverage). */
export interface ReferenceCoverage {
  operations: number;
  covered: number;
  uncovered: { endpoint_id: string; path: string; method: string; action: string }[];
  unmatched_rules: number;
}
