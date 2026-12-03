/** Geçici yoklama hatasında önceki geçerli sonuçlar silinmez; güncel olmadıkları açıkça belirtilir. */
export function StaleNotice() {
  return (
    <p role="status" className="rounded-md border border-timeout bg-timeout-bg p-3 text-sm text-fg">
      Sunucuya şu anda ulaşılamıyor. Aşağıdaki bilgiler son başarılı yüklemeye aittir ve güncel olmayabilir; bağlantı
      düzelince otomatik olarak yenilenir.
    </p>
  );
}
