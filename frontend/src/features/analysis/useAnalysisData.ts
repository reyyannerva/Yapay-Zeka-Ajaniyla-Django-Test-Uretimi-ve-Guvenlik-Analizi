import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { useOutletContext, useParams } from 'react-router-dom';

import {
  getEvaluation,
  listEndpoints,
  listGeneratedTests,
  listSecurityFindings,
  listTestResults,
  subscribeExecution,
} from '../../lib/api/analysis-results';
import { getAnalysisRun, getAnalysisRunAst, listRunExecutions, listRunFindings } from '../../lib/api/analysis-runs';
import { isApiError } from '../../lib/api/client';
import { getGeneratedTest, listRunGeneratedTests } from '../../lib/api/generated-tests';
import { getDemoAnalysisRun } from '../../lib/api/demo-analysis';
import { queryKeys } from '../../lib/queryKeys';
import type { AnalysisRunDetail, AnalysisRunStatus, ApiError, ExecutionSnapshot } from '../../types';

/** URL'deki :id değerini doğrular; geçersizse null. */
export function useRunId(): number | null {
  const { id } = useParams();
  const parsed = Number(id);
  return Number.isInteger(parsed) && parsed > 0 ? parsed : null;
}

/**
 * Veri kaynağı: `api` gerçek Django/DRF kaydı (H5-03 / #41), `demo` H5-02 prototip verisi.
 * İkisi ayrı rotalarda (/analyses, /demo/analyses) ve ayrı önbellek anahtarlarında tutulur.
 */
export type AnalysisSource = 'api' | 'demo';

/** Gerçek analiz bitmemişse durumu bu aralıkla yeniden sorgulanır; uç durumda yoklama durur (H7-01). */
export const RUN_POLL_INTERVAL_MS = 3_000;
export const TERMINAL_RUN_STATUSES: readonly AnalysisRunStatus[] = ['GENERATED', 'COMPLETED', 'FAILED', 'CANCELLED'];
/** Geçici bağlantı/sunucu hatasında GET yoklaması en fazla bu kadar yeniden denenir (POST asla). */
export const POLL_RETRY_LIMIT = 2;

/** Yalnızca geçici hatalar (bağlantı yok, 5xx) sınırlı sayıda yeniden denenir; 401/403/404/429 denenmez. */
export function shouldRetryPoll(failureCount: number, error: unknown): boolean {
  if (failureCount >= POLL_RETRY_LIMIT) return false;
  return isApiError(error) && (error.status === 0 || error.status >= 500);
}

export function useAnalysisRun(runId: number | null, source: AnalysisSource = 'api') {
  return useQuery({
    queryKey: source === 'api' ? queryKeys.analysisRuns.detail(runId ?? 0) : queryKeys.demo.analysisRuns.detail(runId ?? 0),
    queryFn: ({ signal }) => (source === 'api' ? getAnalysisRun(runId as number, signal) : getDemoAnalysisRun(runId as number)),
    enabled: runId !== null,
    retry: source === 'api' ? shouldRetryPoll : false,
    // Arka planda (sekme gizliyken) yoklanmaz; bileşen ayrılınca/oturum kapanınca sorgu iptal edilir.
    refetchIntervalInBackground: false,
    refetchInterval: (query) => {
      if (source !== 'api') return false;
      const data = query.state.data;
      if (!data) return false;
      if (!TERMINAL_RUN_STATUSES.includes(data.status)) return RUN_POLL_INTERVAL_MS;
      // H7-02: üretim bitince yürütme aynı görevde otomatik başlar; kısa geçiş anında (GENERATED, yürütme
      // durumu henüz yazılmamış) yoklama kesilmesin. Eski kayıtlar için yalnızca bitişten sonraki 60 sn.
      const justGenerated = data.status === 'GENERATED' && data.execution == null && data.finished_at
        && Date.now() - new Date(data.finished_at).getTime() < 60_000;
      return justGenerated ? RUN_POLL_INTERVAL_MS : false;
    },
  });
}

/**
 * Gerçek AST sonucu (H6-07). Anahtar analiz kimliği + durumdur: aşama değişince yeniden alınır, farklı
 * analizlerin sonuçları birbirine karışmaz; yenileme sırasında önceki (aynı analize ait) veri korunur.
 */
export function useRunAst(run: AnalysisRunDetail) {
  return useQuery({
    queryKey: [...queryKeys.analysisRuns.ast(run.id), run.status] as const,
    queryFn: ({ signal }) => getAnalysisRunAst(run.id, signal),
    placeholderData: (previous, previousQuery) =>
      previousQuery?.queryKey[2] === run.id ? keepPreviousData(previous) : undefined,
    retry: shouldRetryPoll,
  });
}

/** Analizin üretilen testleri (H6-03). Aynı anahtar/önbellek ilkesi. */
export function useRunTests(run: AnalysisRunDetail) {
  return useQuery({
    queryKey: [...queryKeys.analysisRuns.tests(run.id), run.status, run.generated_test_count] as const,
    queryFn: ({ signal }) => listRunGeneratedTests(run.id, signal),
    placeholderData: (previous, previousQuery) =>
      previousQuery?.queryKey[2] === run.id ? keepPreviousData(previous) : undefined,
    retry: shouldRetryPoll,
  });
}

/** Tek test detayı (kaynak kod, ilk üretim, doğrulama, yürütmeler). */
/** H7-02: yürütme satırları; anahtar durum + güncelleme zamanı (canlı ilerlemede yeniden alınır). */
export function useRunExecutions(run: AnalysisRunDetail) {
  return useQuery({
    queryKey: [...queryKeys.analysisRuns.executions(run.id), run.status, run.updated_at] as const,
    queryFn: ({ signal }) => listRunExecutions(run.id, signal),
    placeholderData: (previous, previousQuery) =>
      previousQuery?.queryKey[2] === run.id ? keepPreviousData(previous) : undefined,
  });
}

/** H7-02: güvenlik bulguları (statik tarama üretimden bağımsızdır; yürütme bitince davranışsal bulgular eklenir). */
export function useRunFindings(run: AnalysisRunDetail) {
  return useQuery({
    queryKey: [...queryKeys.analysisRuns.findings(run.id), run.status] as const,
    queryFn: ({ signal }) => listRunFindings(run.id, signal),
    placeholderData: (previous, previousQuery) =>
      previousQuery?.queryKey[2] === run.id ? keepPreviousData(previous) : undefined,
  });
}

export function useGeneratedTestDetail(testId: number | null) {
  return useQuery({
    queryKey: queryKeys.generatedTests.detail(testId ?? 0),
    queryFn: ({ signal }) => getGeneratedTest(testId as number, signal),
    enabled: testId !== null,
    retry: shouldRetryPoll,
  });
}

/** Analiz detay düzeninin alt sekmelere verdiği bağlam. */
export interface AnalysisOutletContext {
  run: AnalysisRunDetail;
  source: AnalysisSource;
}

export function useAnalysisContext(): AnalysisOutletContext {
  return useOutletContext<AnalysisOutletContext>();
}

export function useEndpoints(runId: number) {
  return useQuery({ queryKey: queryKeys.demo.analysisRuns.endpoints(runId), queryFn: () => listEndpoints(runId) });
}

export function useGeneratedTests(runId: number) {
  return useQuery({ queryKey: queryKeys.demo.analysisRuns.tests(runId), queryFn: () => listGeneratedTests(runId) });
}

export function useSecurityFindings(runId: number) {
  return useQuery({
    queryKey: queryKeys.demo.analysisRuns.findings(runId),
    queryFn: () => listSecurityFindings(runId),
  });
}

/** Tek seferlik sonuç listesi (bulgu → test eşlemesi gibi canlı olmayan kullanımlar için). */
export function useTestResults(runId: number) {
  return useQuery({ queryKey: queryKeys.demo.analysisRuns.results(runId), queryFn: () => listTestResults(runId) });
}

export function useEvaluation(runId: number) {
  return useQuery({ queryKey: queryKeys.demo.analysisRuns.evaluation(runId), queryFn: () => getEvaluation(runId) });
}

export type StreamState =
  | { status: 'loading' }
  | { status: 'error'; error: ApiError }
  | { status: 'ready'; snapshot: ExecutionSnapshot };

/**
 * Test yürütme akışı. Abonelik bileşen ayrılınca veya analiz değişince kapatılır; StrictMode'daki
 * çift mount yalnızca bir etkin abonelik bırakır (ilk abonelik temizlenir).
 */
export function useExecutionStream(runId: number, intervalMs?: number): StreamState {
  const [state, setState] = useState<StreamState>({ status: 'loading' });
  useEffect(() => {
    setState({ status: 'loading' });
    const unsubscribe = subscribeExecution(
      runId,
      (snapshot) => setState({ status: 'ready', snapshot }),
      (error) => setState({ status: 'error', error }),
      intervalMs === undefined ? {} : { intervalMs },
    );
    return unsubscribe;
  }, [runId, intervalMs]);
  return state;
}
