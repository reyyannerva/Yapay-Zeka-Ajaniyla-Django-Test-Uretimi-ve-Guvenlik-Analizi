// H7-01 / #52 — gerçek API verisinin arayüz yorumları (saf fonksiyonlar; birim testli).
// İlke: bilinmeyen bilinmeyen kalır; statik doğrulama yürütme sonucu değildir; fallback gizlenmez.
import type {
  AnalysisRunDetail,
  ApiGeneratedTest,
  AstOperation,
  HttpMethod,
  TestExecutionStatus,
} from '../../../types';

export const HTTP_METHODS: readonly HttpMethod[] = ['GET', 'POST', 'PUT', 'PATCH', 'DELETE'];

/** Gerçek veriden metot dağılımı (sabit sayı yok; boş metotlar 0). */
export function methodCounts<T>(rows: readonly T[], methodOf: (row: T) => HttpMethod | null): Record<HttpMethod, number> {
  const out: Record<HttpMethod, number> = { GET: 0, POST: 0, PUT: 0, PATCH: 0, DELETE: 0 };
  for (const row of rows) {
    const m = methodOf(row);
    if (m && m in out) out[m] += 1;
  }
  return out;
}

// ------------------------------------------------------------------------------------------ AST

const VIEW_TYPE_LABEL: Record<string, string> = {
  ViewSet: 'ViewSet',
  ModelViewSet: 'ViewSet',
  GenericAPIView: 'Generic view',
  APIView: 'APIView',
  View: 'Django CBV',
  function: 'Fonksiyon (FBV)',
  api_view: 'Fonksiyon (@api_view)',
};

export function viewTypeLabel(op: AstOperation): string {
  const t = op.view.type;
  if (!t) return 'Bilinmiyor';
  return VIEW_TYPE_LABEL[t] ?? t;
}

/** Kimlik doğrulama (kim olduğun). null → "Bilinmiyor"; [] → "Tanımlı sınıf yok". */
export function authenticationLabel(op: AstOperation): string {
  const c = op.authentication.classes;
  if (c === null) return 'Bilinmiyor';
  if (c.length === 0) return 'Tanımlı sınıf yok';
  return c.join(', ');
}

/** Yetkilendirme (ne yapabildiğin). null asla "herkese açık" olarak gösterilmez. */
export function permissionLabel(op: AstOperation): string {
  const p = op.authorization.permission_classes;
  if (p === null) return 'Bilinmiyor';
  if (p.length === 0) return 'İzin sınıfı yok';
  return p.join(', ');
}

const OBJECT_LEVEL_LABEL: Record<string, string> = {
  none: 'Nesne düzeyi kontrol yok',
  custom_unverified: 'Özel kontrol (doğrulanmadı)',
  queryset_filtered: 'Sorgu kümesi süzülüyor',
  framework: 'Çerçeve kontrolü',
};

export function objectLevelLabel(op: AstOperation): string {
  const v = op.authorization.object_level;
  if (!v || v === 'unknown') return 'Bilinmiyor';
  return OBJECT_LEVEL_LABEL[v] ?? v;
}

const UNCERTAINTY_LABEL: Record<string, string> = {
  CUSTOM_PERMISSION: 'Özel izin sınıfı',
  CUSTOM_ACCESS_TEST: 'Özel erişim testi',
  DYNAMIC_PERMISSIONS: 'Dinamik izinler',
  DYNAMIC_PERMISSION_CLASSES: 'Dinamik izin sınıfları',
  DYNAMIC_HTTP_METHODS: 'Dinamik HTTP metotları',
  DYNAMIC_ACTION: 'Dinamik action',
  DYNAMIC_ROUTE: 'Dinamik rota',
  UNRESOLVED_PERMISSION: 'Çözümlenemeyen izin',
  UNRESOLVED_BASE_CLASS: 'Çözümlenemeyen taban sınıf',
  SERIALIZER_UNRESOLVED: 'Serializer çözümlenemedi',
  SERIALIZER_FIELDS_UNRESOLVED: 'Serializer alanları çözümlenemedi',
  HTTP_METHODS_UNRESOLVED: 'HTTP metotları çözümlenemedi',
  FRAMEWORK_GENERATED_ROOT: 'Çerçevenin ürettiği kök uç nokta',
  CUSTOM_DISPATCH: 'Özel dispatch',
  CUSTOM_PERMISSION_CHECK: 'Özel izin denetimi',
  CUSTOM_PATH_CONVERTER: 'Özel yol dönüştürücü',
  DYNAMIC_AUTHENTICATION_CLASSES: 'Dinamik kimlik doğrulama sınıfları',
  DYNAMIC_AUTHENTICATORS: 'Dinamik kimlik doğrulayıcılar',
  DYNAMIC_SERIALIZER: 'Dinamik serializer',
  NEGATED_PERMISSION: 'Olumsuzlanmış izin',
  NO_STATIC_ACCESS_CONTROL: 'Statik erişim denetimi bulunamadı',
  PLAIN_VIEW_ACCEPTS_ANY_METHOD: 'View her HTTP metodunu kabul ediyor',
  RESOURCE_MODEL_UNRESOLVED: 'Kaynak modeli çözümlenemedi',
  ROUTER_BASENAME_UNKNOWN: 'Router basename bilinmiyor',
  SERIALIZER_FIELD_UNRESOLVED: 'Serializer alanı çözümlenemedi',
  SHADOWED_ROUTE: 'Gölgelenen rota',
  UNSUPPORTED_FIELD_TYPE: 'Desteklenmeyen alan türü',
  FIXTURE_DATA_MISSING: 'Fixture verisi eksik',
};

export function uncertaintyLabel(code: string): string {
  return UNCERTAINTY_LABEL[code] ?? code;
}

const UNSUPPORTED_LABEL: Record<string, string> = {
  DYNAMIC_ROUTE: 'Dinamik rota',
  CUSTOM_PERMISSION: 'Özel izin sınıfı',
  UNSUPPORTED_VIEW: 'Desteklenmeyen view türü',
  UNRESOLVED_RESOURCE: 'Kaynak modeli çözümlenemedi',
  FRAMEWORK_GENERATED: 'Çerçevenin ürettiği uç nokta',
};

/** Test üretimi kapsamı. null: Endpoint kaydı yok (bilinmiyor). */
export function supportLabel(op: AstOperation): string {
  if (op.is_supported === null) return 'Bilinmiyor';
  if (op.is_supported) return 'Test üretimine uygun';
  return `Kapsam dışı${op.unsupported_reason ? ` · ${UNSUPPORTED_LABEL[op.unsupported_reason] ?? op.unsupported_reason}` : ''}`;
}

export interface AstFilters {
  methods: HttpMethod[];
  query: string;
  uncertainOnly: boolean;
}

export const EMPTY_AST_FILTERS: AstFilters = { methods: [], query: '', uncertainOnly: false };

export function filterOperations(rows: readonly AstOperation[], f: AstFilters): AstOperation[] {
  const q = f.query.trim().toLowerCase();
  return rows.filter((op) => {
    if (f.methods.length > 0 && !f.methods.includes(op.http_method)) return false;
    if (f.uncertainOnly && op.uncertainties.length === 0) return false;
    if (q && !`${op.path} ${op.view.name ?? ''} ${op.view.module ?? ''}`.toLowerCase().includes(q)) return false;
    return true;
  });
}

// ------------------------------------------------------------------------------------------ üretim

/** H6-02 hata kodları → kullanıcı mesajı (backend `error_message` zaten güvenli katalogdur). */
const RUN_ERROR_HINT: Record<string, string> = {
  REFERENCE_MISSING: 'Proje sayfasından bağımsız referans gereksinim JSON dosyasını yükleyip yeni analiz başlatın.',
  REFERENCE_INVALID: 'Referans gereksinimlerini kontrol edip düzelttikten sonra yeni analiz başlatın.',
  FIXTURE_DATA_MISSING: 'Projeye kullanıcı/kaynak fixture JSON dosyalarını ekleyip arşivi yeniden yükleyin.',
  // H7-05 (H703-D07): referans geçerli; vakalar desteklenmeyen uç veya eksik veri nedeniyle üretilemedi.
  NO_APPLICABLE_CASES: 'Referans geçerli; ancak vakalar bu projede üretilemedi (desteklenmeyen uç veya eksik test verisi). Proje yapısını ve fixture verisini kontrol edin.',
  AST_NOT_AVAILABLE: 'Proje arşivini yeniden yükleyip tekrar deneyin.',
  AST_NO_ENDPOINTS: 'Projede GET/POST/PUT/PATCH/DELETE endpoint’i bulunduğundan emin olun.',
  AST_INVALID: 'Projenin URL yapılandırmasını (ROOT_URLCONF) kontrol edin.',
  AST_PROJECT_MISMATCH: 'Analizi doğru proje için yeniden başlatın.',
  QUEUE_ERROR: 'Arka plan servisi geçici olarak erişilemiyor; biraz sonra tekrar deneyin.',
  TASK_LOST: 'İşlem yarıda kaldı; yeni bir analiz başlatabilirsiniz.',
  TASK_TIMEOUT: 'İşlem zaman sınırını aştı; yeni bir analiz başlatabilirsiniz.',
  LLM_QUOTA: 'Kota yenilendiğinde tekrar deneyin veya fallback açık bir analiz başlatın.',
  LLM_RATE_LIMIT: 'Biraz bekleyip tekrar deneyin veya fallback açık bir analiz başlatın.',
  LLM_TIMEOUT: 'Tekrar deneyin veya fallback açık bir analiz başlatın.',
  LLM_CONNECTION: 'Sağlayıcı erişimi sağlandığında tekrar deneyin veya kural tabanlı yöntemi seçin.',
  LLM_AUTH: 'Sağlayıcı sunucuda yapılandırılmamış olabilir; kural tabanlı yöntemi seçebilirsiniz.',
  LLM_MODEL_NOT_FOUND: 'İzin listesindeki başka bir modeli seçin.',
};

export function runErrorHint(code: string): string | null {
  return RUN_ERROR_HINT[code] ?? null;
}

/** "Analiz yapıldı mı" soruları için ortak durum grupları. */
export const ACTIVE_STATUSES = ['QUEUED', 'ANALYZING', 'GENERATING', 'VALIDATING', 'EXECUTING', 'SCANNING'] as const;

export function isActive(status: AnalysisRunDetail['status']): boolean {
  return (ACTIVE_STATUSES as readonly string[]).includes(status);
}

export type StageState = 'done' | 'active' | 'waiting' | 'failed' | 'not_available' | 'skipped';

export interface PipelineStage {
  key: 'generation' | 'validation' | 'execution';
  title: string;
  state: StageState;
  detail: string;
}

export interface ValidationTally {
  total: number;
  valid: number;
  invalid: number;
  pending: number;
  repaired: number;
  executed: number;
}

export function tallyTests(tests: readonly ApiGeneratedTest[]): ValidationTally {
  return {
    total: tests.length,
    valid: tests.filter((t) => t.validation_status === 'VALID').length,
    invalid: tests.filter((t) => t.validation_status === 'INVALID_SYNTAX' || t.validation_status === 'REJECTED_POLICY').length,
    pending: tests.filter((t) => t.validation_status === 'PENDING').length,
    repaired: tests.filter((t) => t.repair_count > 0).length,
    executed: tests.filter((t) => t.latest_execution_status !== null).length,
  };
}

/**
 * Üç ayrı aşama: AI üretimi → statik/teknik doğrulama → gerçek sandbox yürütmesi.
 * Yürütme verisi yoksa "henüz yok" denir; GENERATED hiçbir zaman başarılı yürütme sayılmaz.
 */
export function pipelineStages(run: AnalysisRunDetail, tests: readonly ApiGeneratedTest[] | undefined): PipelineStage[] {
  const s = run.status;
  const tally = tests ? tallyTests(tests) : null;
  const beforeGeneration = s === 'QUEUED' || s === 'ANALYZING';
  const generation: PipelineStage = {
    key: 'generation',
    title: 'AI test üretimi',
    state: beforeGeneration ? (s === 'QUEUED' ? 'waiting' : 'active') : s === 'GENERATING' ? 'active'
      : s === 'FAILED' && run.generated_test_count === 0 ? 'failed' : 'done',
    detail: beforeGeneration
      ? 'Kaynak kod analizi bitince testler üretilecek.'
      : s === 'GENERATING'
        ? 'Testler üretiliyor.'
        : run.generated_test_count > 0
          ? `${run.generated_test_count} test üretildi.`
          : 'Test üretilmedi.',
  };
  const validation: PipelineStage = {
    key: 'validation',
    title: 'Statik / teknik doğrulama',
    state: !tally || tally.total === 0 ? (generation.state === 'failed' ? 'skipped' : 'waiting')
      : tally.pending > 0 ? 'active' : 'done',
    detail: !tally || tally.total === 0
      ? 'Doğrulanacak test yok.'
      : `${tally.valid} sözdizimi ve politika uygun · ${tally.invalid} geçersiz${tally.repaired ? ` · ${tally.repaired} düzeltildi` : ''}${tally.pending ? ` · ${tally.pending} bekliyor` : ''}. Bu bir yürütme sonucu değildir.`,
  };
  const progress = run.progress;
  // progress.completed sonuçlanmış denemeleri sayar ve NOT_RUN'ı da içerir (core/progress.py); NOT_RUN bir yürütme
  // değildir (ör. WORKSPACE_ERROR'da hiçbir test çalışmaz). Gerçekten yürütülen sayı NOT_RUN düşülerek bulunur.
  const notRun = progress.by_status?.NOT_RUN ?? 0;
  const executed = Math.max(progress.completed - notRun, 0);
  const executionFailed = s === 'FAILED' && progress.total > 0;
  const counts = [
    ...(executed > 0 || notRun === 0 ? [`${executed} / ${progress.total} test yürütüldü`] : []),
    ...(notRun > 0 ? [`${notRun} test çalıştırılmadı`] : []),
  ].join(' · ');
  // Yürütme kaydı yoksa (progress.total = 0) nedeni duruma göre söylenir (H8-02 / #59): analiz bu aşamaya gelmeden
  // bittiyse "atlandı"; sunucuda sandbox kapalıysa (execution.state = UNAVAILABLE) bu açıkça yazılır.
  const endedBeforeExecution = progress.total === 0 && (s === 'FAILED' || s === 'CANCELLED');
  const noExecutionDetail = s === 'FAILED'
    ? 'Analiz yürütme aşamasına gelmeden sonlandı; testler çalıştırılmadı.'
    : s === 'CANCELLED'
      ? 'Analiz iptal edildi; testler çalıştırılmadı.'
      : run.execution?.state === 'UNAVAILABLE'
        ? "Testler henüz çalıştırılmadı: sunucuda test yürütme sandbox'ı kapalı veya erişilemez."
        : "Testler henüz çalıştırılmadı; üretim ve doğrulama bitince izole sandbox'ta çalıştırılır.";
  const execution: PipelineStage = {
    key: 'execution',
    title: 'Gerçek sandbox yürütmesi',
    state: endedBeforeExecution ? 'skipped' : executionFailed ? 'failed' : s === 'EXECUTING' ? 'active' : s === 'COMPLETED' ? 'done'
      : progress.total > 0 ? (progress.completed === progress.total ? 'done' : 'active') : 'not_available',
    detail: progress.total > 0
      ? `${executionFailed ? 'Yürütme tamamlanamadı · ' : ''}${counts}.`
      : noExecutionDetail,
  };
  return [generation, validation, execution];
}

/** Yürütme sonucu dağılımı: yalnızca gerçek yürütme kaydı olan testler sayılır; payda bilinmiyorsa null. */
export function executionTally(tests: readonly ApiGeneratedTest[]): { executed: number; byStatus: Partial<Record<TestExecutionStatus, number>> } {
  const byStatus: Partial<Record<TestExecutionStatus, number>> = {};
  let executed = 0;
  for (const t of tests) {
    if (t.latest_execution_status === null) continue;
    executed += 1;
    byStatus[t.latest_execution_status] = (byStatus[t.latest_execution_status] ?? 0) + 1;
  }
  return { executed, byStatus };
}
