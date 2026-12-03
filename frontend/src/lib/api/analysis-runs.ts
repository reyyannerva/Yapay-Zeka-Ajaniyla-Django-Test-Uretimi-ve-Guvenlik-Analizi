// Analiz çalıştırması servisi (H5-03 / #41) — backend/core/api (AnalysisRunViewSet).
// Oluşturma QUEUED kaydı açar ve test üretimini Celery görevine gönderir (H6-01); durum yoklamayla izlenir.
import type {
  AnalysisMethod,
  AnalysisRun,
  AnalysisRunAst,
  AnalysisRunDetail,
  GenerationOptions,
  LlmProvider,
} from '../../types';
import { apiFetch } from './client';

/** GET /api/analysis-runs/ — 200, kullanıcının tüm analizleri (sayfalama yok), en yeni önce. */
export function listAnalysisRuns(signal?: AbortSignal): Promise<AnalysisRun[]> {
  return apiFetch<AnalysisRun[]>('/api/analysis-runs/', { signal });
}

/** GET /api/analysis-runs/{id}/ — 200 (ilerleme dahil); yoksa veya başkasına aitse 404. */
export function getAnalysisRun(id: number, signal?: AbortSignal): Promise<AnalysisRunDetail> {
  return apiFetch<AnalysisRunDetail>(`/api/analysis-runs/${id}/`, { signal });
}

export interface AnalysisRunCreateInput {
  project: number;
  method: AnalysisMethod;
  /** RULE_BASED'de gönderilmez; LLM yöntemlerinde zorunlu. */
  llm_provider?: LlmProvider | null;
  llm_model?: string | null;
  fallback_enabled?: boolean;
}

/** POST /api/analysis-runs/ — 201 (detay); başkasının projesi 400 `project` (varlık ifşa edilmez). */
export function createAnalysisRun(input: AnalysisRunCreateInput): Promise<AnalysisRunDetail> {
  const body: Record<string, unknown> = {
    project: input.project,
    method: input.method,
    fallback_enabled: input.fallback_enabled ?? true,
  };
  if (input.method !== 'RULE_BASED') {
    body.llm_provider = input.llm_provider ?? null;
    body.llm_model = input.llm_model ?? null;
  }
  return apiFetch<AnalysisRunDetail>('/api/analysis-runs/', { method: 'POST', body });
}

/** GET /api/analysis-runs/{id}/ast/ — kaydedilmiş gerçek AST sonucu (H6-07; H7-01 / #52). */
export function getAnalysisRunAst(id: number, signal?: AbortSignal): Promise<AnalysisRunAst> {
  return apiFetch<AnalysisRunAst>(`/api/analysis-runs/${id}/ast/`, { signal });
}

/** GET /api/analysis-runs/generation-options/ — yöntem/sağlayıcı/model izin listesi (anahtar içermez). */
export function getGenerationOptions(signal?: AbortSignal): Promise<GenerationOptions> {
  return apiFetch<GenerationOptions>('/api/analysis-runs/generation-options/', { signal });
}
