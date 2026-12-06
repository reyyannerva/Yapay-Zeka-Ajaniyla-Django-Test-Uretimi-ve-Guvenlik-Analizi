// PDQ-REPORT (İST-09): gerçek rapor API'si — oluşturma, listeleme, sahiplik denetimli indirme ve silme.
import type { ApiReport, ReportFormat, ReportSection } from '../../types';
import { apiFetch, apiFetchBlob } from './client';

/** Rapor üretimi PDF için birkaç saniye sürebilir; ortak zaman aşımından uzun tutulur. */
const REPORT_CREATE_TIMEOUT_MS = 120_000;

/** GET /api/reports/ — kullanıcının tüm raporları (yeniden eskiye). */
export function listReports(signal?: AbortSignal): Promise<ApiReport[]> {
  return apiFetch<ApiReport[]>('/api/reports/', { signal });
}

/** GET /api/analysis-runs/{id}/reports/ — analizin raporları (yeniden eskiye); başkasının analizi 404. */
export function listRunReports(runId: number, signal?: AbortSignal): Promise<ApiReport[]> {
  return apiFetch<ApiReport[]>(`/api/analysis-runs/${encodeURIComponent(runId)}/reports/`, { signal });
}

/** POST /api/analysis-runs/{id}/reports/ — 201. Hazır olmayan analiz 409, sınır 409/413, geçersiz seçim 400. */
export function createReport(
  runId: number,
  payload: { format: ReportFormat; sections: ReportSection[] },
): Promise<ApiReport> {
  return apiFetch<ApiReport>(`/api/analysis-runs/${encodeURIComponent(runId)}/reports/`, {
    method: 'POST',
    body: { format: payload.format, sections: payload.sections },
    timeoutMs: REPORT_CREATE_TIMEOUT_MS,
  });
}

/** DELETE /api/reports/{id}/ — 204; kayıt ve dosya silinir. */
export function deleteReport(id: number): Promise<void> {
  return apiFetch<void>(`/api/reports/${encodeURIComponent(id)}/`, { method: 'DELETE' });
}

/** Sunucunun `Content-Disposition` adıyla aynı biçim (yalnızca güvenli karakterler). */
export function reportDownloadName(report: Pick<ApiReport, 'id' | 'analysis_run' | 'format'>): string {
  const safe = (n: number) => (Number.isInteger(n) && n > 0 ? n : 0);
  return `testkalkan-analiz-${safe(report.analysis_run)}-rapor-${safe(report.id)}.${report.format.toLowerCase()}`;
}

/** Tarayıcıda dosya indirmesini başlatır; geçici blob URL kısa süre sonra serbest bırakılır. */
export function saveBlob(blob: Blob, fileName: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = fileName;
  a.rel = 'noopener';
  document.body.appendChild(a);
  a.click();
  a.remove();
  // Bazı tarayıcılarda eşzamanlı serbest bırakma indirmeyi iptal eder.
  window.setTimeout(() => URL.revokeObjectURL(url), 1_000);
}

/** GET /api/reports/{id}/download/ — kimlik doğrulamalı indirme (Authorization başlığı; URL'de token yok). */
export async function downloadReport(report: Pick<ApiReport, 'id' | 'analysis_run' | 'format'>): Promise<string> {
  const blob = await apiFetchBlob(`/api/reports/${encodeURIComponent(report.id)}/download/`, {
    timeoutMs: REPORT_CREATE_TIMEOUT_MS,
  });
  const name = reportDownloadName(report);
  saveBlob(blob, name);
  return name;
}
