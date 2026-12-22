/**
 * Girişten sonra dönülecek uygulama içi yol (H8-05 / #62).
 *
 * Korunan rotalar (bilinmeyen yolları yakalayan "*" dahil) ziyaret edilen yolu `state.from` olarak saklar; bu yol
 * saldırganın gönderdiği bir bağlantıdan gelebilir. Protokole göreli ("//host") veya ters eğik çizgili ("/\host")
 * bir yol tarayıcıda dış siteye gider (react-router açık yönlendirme bulguları, npm audit). Kütüphane sürümünden
 * bağımsız olarak yalnızca kökten başlayan, tek eğik çizgili ve kodlanmış hâli de güvenli olan yollar kabul edilir.
 */
const DEFAULT_PATH = '/dashboard';
const SAFE_PATH = /^\/(?![/\\])[\w\-./~%:@!$&'()*+,;=]*$/;

export function safeReturnPath(state: unknown): string {
  const from = (state as { from?: { pathname?: unknown } } | null)?.from?.pathname;
  if (typeof from !== 'string' || from === '/login' || !SAFE_PATH.test(from)) return DEFAULT_PATH;
  let decoded: string;
  try {
    decoded = decodeURIComponent(from);
  } catch {
    return DEFAULT_PATH;
  }
  return decoded.includes('\\') || /^\/[/\\]/.test(decoded) ? DEFAULT_PATH : from;
}
