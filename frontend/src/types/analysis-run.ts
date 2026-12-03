import type { GenerationSummary } from './mvp';

// docs/api/analysis.md + docs/database (kanonik enum değerleri)
export type AnalysisRunStatus =
  | 'QUEUED'
  | 'ANALYZING'
  | 'GENERATING'
  | 'VALIDATING'
  | 'EXECUTING'
  | 'SCANNING'
  | 'GENERATED'
  | 'COMPLETED'
  | 'FAILED'
  | 'CANCELLED';

export type AnalysisMethod = 'RULE_BASED' | 'DIRECT_LLM' | 'HYBRID';
export type LlmProvider = 'GROQ' | 'GEMINI' | 'OLLAMA';

export type TestExecutionStatus =
  | 'PENDING'
  | 'RUNNING'
  | 'PASS'
  | 'FAIL'
  | 'ERROR'
  | 'TIMEOUT'
  | 'STOPPED'
  | 'NOT_RUN'
  /** H7-02 / #53: pytest skip/xfail — başarı veya başarısızlık sayılmaz. */
  | 'SKIPPED';

export type SecurityFindingClassification = 'VERIFIED' | 'POSSIBLE' | 'UNCERTAIN';
export type Severity = 'HIGH' | 'MEDIUM' | 'LOW' | 'UNKNOWN';

/** Yalnızca detay/oluşturma yanıtında bulunur; TestExecution kayıtlarından türetilir. */
export interface AnalysisProgress {
  total: number;
  completed: number;
  running: number;
  pending: number;
  by_status: Partial<Record<TestExecutionStatus, number>>;
  completed_duration_ms_total: number;
  completed_with_duration: number;
  run_started_at: string | null;
  /** Henüz yürütme kaydı yoksa null (0 değil). */
  percent: number | null;
}

/** GET /api/analysis-runs/ satırı (AnalysisRunList). */
export interface AnalysisRun {
  id: number;
  /** Proje kimliği */
  project: number;
  status: AnalysisRunStatus;
  method: AnalysisMethod;
  llm_provider: LlmProvider | null;
  llm_model: string | null;
  fallback_enabled: boolean;
  celery_task_id: string | null;
  /** Ondalık metin (ör. "12.50") veya null */
  coverage_percent: string | null;
  error_code: string;
  error_message: string;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  updated_at: string;
}

/** GET /api/analysis-runs/{id}/ (AnalysisRunDetail). */
export interface AnalysisRunDetail extends AnalysisRun {
  requirements_snapshot: Record<string, unknown>[];
  generated_test_count: number;
  progress: AnalysisProgress;
  /** H7-01: istenen/kullanılan yöntem-model ve fallback özeti; üretim aşamasına gelinmediyse null/yok. */
  generation?: GenerationSummary | null;
  /** H7-02 / #53: sandbox yürütme durumu/ETA; yürütme hiç istenmediyse null. */
  execution?: ExecutionSummary | null;
  /** H7-02 / #53: güvenlik araç durumları ve bulgu sayıları; tarama yapılmadıysa null. */
  security?: SecuritySummary | null;
}

/** processing_metadata.execution'ın güvenli özeti (backend core/api/presenters.execution_summary). */
export interface ExecutionSummary {
  attempt: number | null;
  /** QUEUED | RUNNING | SCANNING | COMPLETED | FAILED | UNAVAILABLE | QUEUE_ERROR */
  state: string | null;
  phase: string | null;
  eligible: number | null;
  collected: number | null;
  outcome: string | null;
  queued_at: string | null;
  started_at: string | null;
  finished_at: string | null;
  reason?: string | null;
  counts: Partial<Record<TestExecutionStatus, number>> | null;
  percent: number | null;
  /** Gerçek sürelerden tahmin; belirsizse null (uydurma ETA yok). */
  eta_seconds: number | null;
  message?: string | null;
  isolation: Record<string, unknown> | null;
  /** Sonuç olay akışının bütünlük özeti; tamper_suspected=true ise bildirilen sonuçlar kanıt değildir. */
  integrity?: { tamper_suspected: boolean; authenticated_violations: number; conflicted_tests: number } | null;
}

export interface SecurityToolStatus {
  /** OK | TOOL_ERROR | TIMEOUT | NOT_AVAILABLE | NOT_INSTALLED | SKIPPED_LIMIT */
  status: string;
  findings?: number;
  files_scanned?: number;
  version?: string | null;
}

export interface SecuritySummary {
  tools: Record<string, SecurityToolStatus>;
  total: number;
  by_classification: Partial<Record<SecurityFindingClassification, number>>;
  by_severity: Partial<Record<Severity, number>>;
  by_source: Record<string, number>;
}
