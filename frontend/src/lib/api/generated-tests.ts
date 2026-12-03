// Üretilen testlerin salt-okunur sorgulanması (H6-03 / #47) — H7-01 / #52 frontend bağlantısı.
import type { ApiGeneratedTest, ApiGeneratedTestDetail } from '../../types';
import { apiFetch } from './client';

/** GET /api/generated-tests/?analysis_run=<id> — 200, sahibin testleri (sayfasız dizi, kaynak kod hariç). */
export function listRunGeneratedTests(runId: number, signal?: AbortSignal): Promise<ApiGeneratedTest[]> {
  return apiFetch<ApiGeneratedTest[]>(`/api/generated-tests/?analysis_run=${encodeURIComponent(runId)}`, { signal });
}

/** GET /api/generated-tests/{id}/ — 200 (kaynak kod, ilk üretim kodu, doğrulama, yürütmeler); başkasınınki 404. */
export function getGeneratedTest(id: number, signal?: AbortSignal): Promise<ApiGeneratedTestDetail> {
  return apiFetch<ApiGeneratedTestDetail>(`/api/generated-tests/${id}/`, { signal });
}
