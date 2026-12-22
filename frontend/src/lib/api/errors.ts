// API hatalarının kullanıcı mesajına çevrilmesi (H5-03 / #41). Tek kaynak; ekranlar durum koduna göre
// kendi metinlerini üretmez. Sunucu ayrıntısı (stack trace vb.) istemcide zaten genel mesaja çevrilir.
import type { ApiError } from '../../types';
import { SERVER_ERROR_DETAIL, isApiError } from './client';

/** Bilinen 5xx kodları → istemcide yazılmış, ne yapılacağını söyleyen mesaj (H8-02 / #59). */
const SERVER_CODE_MESSAGES: Record<string, string> = {
  llm_provider_unavailable:
    'Seçilen LLM sağlayıcısı sunucuda yapılandırılmamış. Fallback\'i açın, başka bir sağlayıcı ya da kural tabanlı yöntemi seçin.',
  sandbox_unavailable: "Test yürütme sandbox'ı (Docker) bu ortamda kullanılamıyor. Lütfen daha sonra tekrar deneyin.",
  queue_unavailable: 'Görev kuyruğa alınamadı. Lütfen biraz sonra tekrar deneyin.',
  service_unavailable: 'Servis şu anda kullanılamıyor. Lütfen biraz sonra tekrar deneyin.',
};

function codeOf(error: ApiError): string | undefined {
  const code = (error.body as { code?: unknown }).code;
  return typeof code === 'string' ? code : undefined;
}

function detailOf(error: ApiError): string | undefined {
  const detail = (error.body as { detail?: unknown }).detail;
  return typeof detail === 'string' ? detail : undefined;
}

/** Durum koduna göre kısa ve güvenli Türkçe mesaj. */
export function errorMessage(error: unknown): string {
  if (!isApiError(error)) return 'Beklenmeyen bir hata oluştu. Lütfen tekrar deneyin.';
  switch (error.status) {
    case 0:
      return detailOf(error) ?? 'Sunucuya bağlanılamadı.';
    case 400:
      return 'Gönderilen bilgiler geçersiz. Lütfen işaretli alanları düzeltin.';
    case 401:
      return 'Oturumunuz sona erdi. Lütfen yeniden giriş yapın.';
    case 403:
      return 'Bu işlem için yetkiniz yok.';
    case 404:
      return 'Kayıt bulunamadı veya bu kayda erişim yetkiniz yok.';
    case 409:
      return detailOf(error) ?? 'Bu işlem şu anda yapılamıyor.';
    case 413:
      return 'Gönderilen dosya izin verilen boyutu aşıyor.';
    case 415:
      return 'İstek biçimi sunucu tarafından desteklenmiyor.';
    case 429:
      return 'Kısa sürede çok fazla istek gönderildi. Lütfen biraz bekleyip tekrar deneyin.';
    default:
      if (error.status >= 500) {
        const code = codeOf(error);
        return code && Object.hasOwn(SERVER_CODE_MESSAGES, code) ? SERVER_CODE_MESSAGES[code]! : SERVER_ERROR_DETAIL;
      }
      return `İstek başarısız oldu (HTTP ${error.status}).`;
  }
}

/**
 * Standart hata gövdesinin (H6-02 / #46) alan adı olmayan üst düzey anahtarları. `errors` aynı alan
 * hatalarını tekrar taşır; üst düzey alan anahtarları geriye dönük uyumluluk için korunduğundan
 * düzleştirmede yalnızca onlar kullanılır.
 */
const RESERVED_TOP_LEVEL_KEYS = new Set(['detail', 'code', 'errors', 'request_id', 'retry_after_seconds']);

/** DRF 400 gövdesini alan yolu → ilk mesaj eşlemesine düzleştirir (iç içe: "specification.method"). */
export function flattenFieldErrors(body: unknown, prefix = ''): Record<string, string> {
  const out: Record<string, string> = {};
  if (Array.isArray(body)) {
    const first = body[0];
    if (typeof first === 'string') out[prefix || 'non_field_errors'] = first;
    else if (first && typeof first === 'object') Object.assign(out, flattenFieldErrors(first, prefix));
    return out;
  }
  if (typeof body === 'string') {
    out[prefix || 'non_field_errors'] = body;
    return out;
  }
  if (body && typeof body === 'object') {
    for (const [key, value] of Object.entries(body as Record<string, unknown>)) {
      if (!prefix && RESERVED_TOP_LEVEL_KEYS.has(key)) continue;
      Object.assign(out, flattenFieldErrors(value, prefix ? `${prefix}.${key}` : key));
    }
  }
  return out;
}
