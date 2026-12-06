// PDQ-REPORT: rapor işlemlerinin hata mesajları. Rapor uçlarının 400/409/413 ayrıntıları backend'in kendi güvenli
// Türkçe metinleridir (ör. "Bu analiz için en fazla 20 rapor saklanabilir…"); bunlar genel metinden daha açıklayıcıdır.
import { isApiError } from '../../lib/api/client';
import { errorMessage } from '../../lib/api/errors';

export function reportErrorMessage(error: unknown): string {
  if (isApiError(error) && [400, 409, 413].includes(error.status)) {
    const detail = (error.body as { detail?: unknown }).detail;
    if (typeof detail === 'string' && detail) return detail;
    const sections = (error.body as { sections?: unknown }).sections;
    if (Array.isArray(sections) && typeof sections[0] === 'string') return sections[0];
  }
  return errorMessage(error);
}
