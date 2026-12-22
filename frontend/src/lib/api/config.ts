// API bağlantı yapılandırması (H5-03 / #41). Değerler Vite ortam değişkenlerinden okunur.
// VITE_ ile başlayan değişkenler derlenen pakete gömülür ve tarayıcıda görünür; gizli değer konmaz.

const DEV_API_BASE_URL = 'http://localhost:8000';

/**
 * VITE_API_BASE_URL verilmediğinde kullanılacak adres (H8-02 / #59). Production derlemesinde aynı köken ('' →
 * göreli /api/... yolu; dağıtımda nginx backend'e iletir): derleme sabit bir geliştirme adresine bağlanmaz.
 * Yerel backend (http://localhost:8000) yalnızca Vite geliştirme sunucusunda varsayılandır.
 */
export function defaultApiBaseUrl(isProduction: boolean): string {
  return isProduction ? '' : DEV_API_BASE_URL;
}

/** Sondaki eğik çizgiler atılır ("/" → '' = aynı köken); boş değerde verilen varsayılan kullanılır. */
export function normalizeBaseUrl(raw: string | undefined, fallback: string = DEV_API_BASE_URL): string {
  const value = (raw ?? '').trim();
  return (value || fallback).replace(/\/+$/, '');
}

export const API_BASE_URL = normalizeBaseUrl(import.meta.env.VITE_API_BASE_URL, defaultApiBaseUrl(import.meta.env.PROD));

/** Varsayılan istek zaman aşımı. */
export const API_TIMEOUT_MS = 20_000;
/** Arşiv yükleme gibi büyük gövdeli istekler için zaman aşımı. */
export const UPLOAD_TIMEOUT_MS = 120_000;
