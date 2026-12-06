import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { ErrorBoundary, isChunkLoadError } from './ErrorBoundary';

function Boom({ error }: { error: Error }): never {
  throw error;
}

describe('ErrorBoundary (PDQ-G1)', () => {
  let consoleError: ReturnType<typeof vi.spyOn>;
  beforeEach(() => {
    // React yakalanan hatayı konsola da yazar; test çıktısını kirletmesin.
    consoleError = vi.spyOn(console, 'error').mockImplementation(() => {});
  });
  afterEach(() => consoleError.mockRestore());

  it('parça yükleme hatasını tanır', () => {
    expect(isChunkLoadError(new TypeError('Failed to fetch dynamically imported module: http://x/a.js'))).toBe(true);
    expect(isChunkLoadError(new TypeError('Importing a module script failed.'))).toBe(true);
    expect(isChunkLoadError(new Error('error loading dynamically imported module'))).toBe(true);
    expect(isChunkLoadError(new Error('Cannot read properties of undefined'))).toBe(false);
  });

  it('parça yüklenemezse beyaz ekran yerine yenileme önerir', async () => {
    const reload = vi.fn();
    render(
      <ErrorBoundary onReload={reload}>
        <Boom error={new TypeError('Failed to fetch dynamically imported module: http://x/a.js')} />
      </ErrorBoundary>,
    );
    const alert = screen.getByRole('alert');
    expect(alert).toHaveTextContent('Sayfa yüklenemedi');
    expect(alert).toHaveTextContent(/yeni bir sürümü yayınlanmış ya da bağlantı kesilmiş/);
    await userEvent.click(screen.getByRole('button', { name: 'Sayfayı yenile' }));
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it('beklenmeyen hatada teknik ayrıntı göstermez', () => {
    render(
      <ErrorBoundary onReload={() => {}}>
        <Boom error={new Error('gizli iç ayrıntı: /var/lib/testkalkan')} />
      </ErrorBoundary>,
    );
    const alert = screen.getByRole('alert');
    expect(alert).toHaveTextContent('Bu bölüm görüntülenemedi');
    expect(alert).not.toHaveTextContent('gizli iç ayrıntı');
  });

  it('resetKey değişince (başka sayfaya geçiş) yeniden dener', () => {
    let fail = true;
    function Maybe() {
      if (fail) throw new Error('bir kez');
      return <p>içerik</p>;
    }
    const { rerender } = render(
      <ErrorBoundary resetKey="/a" onReload={() => {}}>
        <Maybe />
      </ErrorBoundary>,
    );
    expect(screen.getByRole('alert')).toBeInTheDocument();
    fail = false;
    rerender(
      <ErrorBoundary resetKey="/b" onReload={() => {}}>
        <Maybe />
      </ErrorBoundary>,
    );
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(screen.getByText('içerik')).toBeInTheDocument();
  });
});
