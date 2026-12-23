// PDQ-REPORT — gerçek rapor ekranlarının API sözleşmesiyle davranışı. `fetch` sahte backend'e (test/fake-api.ts)
// yönlendirilir: bileşen/entegrasyon testidir; gerçek backend + tarayıcı kanıtı Playwright E2E'dir.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';

import { FAKE_REPORT_BYTES, failNextReportCreate, fakeCalls, fakeFetch, patchRun, seedReport } from '../../test/fake-api';
import { ROUTER_FUTURE } from '../../test/router-future';
import { AnalysisLayout } from '../analysis/AnalysisLayout';
import { ReportPage } from '../analysis/ReportPage';
import { ReportsPage } from './ReportsPage';

let saved: { blob: Blob; name: string }[] = [];

// `fetch` Node'un Response'unu döndürür; `response.blob()` Node sürümüne göre Node Blob'u (CI: Node 22, `text()` var,
// jsdom `FileReader` reddeder) ya da jsdom Blob'u (Node 24, `text()` yok) olabilir. İkisi de okunur.
function readBlob(blob: Blob): Promise<string> {
  if (typeof blob.text === 'function') return blob.text();
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(reader.error);
    reader.readAsText(blob);
  });
}

beforeEach(() => {
  saved = [];
  vi.stubGlobal('URL', Object.assign(URL, {
    createObjectURL: vi.fn((blob: Blob) => {
      saved.push({ blob, name: '' });
      return 'blob:rapor';
    }),
    revokeObjectURL: vi.fn(),
  }));
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
    saved[saved.length - 1].name = this.download;
  });
});

afterEach(() => {
  vi.restoreAllMocks();
});

function renderAt(path: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]} future={ROUTER_FUTURE}>
        <Routes>
          <Route path="/analyses/:id" element={<AnalysisLayout source="api" />}>
            <Route path="report" element={<ReportPage />} />
          </Route>
          <Route path="/reports" element={<ReportsPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const reportPosts = () => fakeCalls().filter((c) => c.method === 'POST' && c.path === '/api/analysis-runs/4/reports/');

describe('analiz rapor sekmesi (gerçek API)', () => {
  test('seçilen bölümler ve biçim backend\'e gönderilir; oluşan rapor listelenir ve indirilir', async () => {
    const user = userEvent.setup();
    renderAt('/analyses/4/report');
    expect(await screen.findByText('Bu analiz için henüz rapor oluşturulmadı')).toBeInTheDocument();
    // Varsayılan dört bölümden "Üretilen testler" kaldırılır; JSON seçilir.
    await user.click(screen.getByLabelText(/Üretilen testler/));
    await user.click(screen.getByLabelText('JSON'));
    await user.click(screen.getByRole('button', { name: 'JSON raporu oluştur' }));

    const ready = await screen.findByTestId('report-ready');
    expect(ready).toHaveTextContent('Rapor #1 hazır: JSON · tam · 3 bölüm');
    expect(reportPosts()).toHaveLength(1);
    expect(JSON.parse(String(reportPosts()[0].body))).toEqual({
      format: 'JSON', sections: ['ANALYSIS_SUMMARY', 'EXECUTION_RESULTS', 'SECURITY_FINDINGS'],
    });
    const table = await screen.findByRole('table');
    expect(within(table).getByText('Analiz özeti, Test yürütme sonuçları, Güvenlik bulguları')).toBeInTheDocument();

    await user.click(within(ready).getByRole('button', { name: 'JSON indir' }));
    expect(await screen.findByText('İndirme başlatıldı: testkalkan-analiz-4-rapor-1.json')).toBeInTheDocument();
    const download = fakeCalls().find((c) => c.path === '/api/reports/1/download/')!;
    expect(download.headers.get('Authorization')).toBe('Bearer test-access');
    expect(saved).toHaveLength(1);
    expect(saved[0].name).toBe('testkalkan-analiz-4-rapor-1.json');
    expect(await readBlob(saved[0].blob)).toBe(FAKE_REPORT_BYTES);
  });

  test('değerlendirme metrikleri seçilemez; boş seçim istek göndermeden reddedilir', async () => {
    const user = userEvent.setup();
    renderAt('/analyses/4/report');
    await screen.findByText('Bu analiz için henüz rapor oluşturulmadı');
    expect(screen.getByLabelText(/Değerlendirme metrikleri/)).toBeDisabled();
    await user.click(screen.getByRole('button', { name: 'Seçimi temizle' }));
    await user.click(screen.getByRole('button', { name: 'PDF raporu oluştur' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Rapora en az bir bölüm ekleyin.');
    expect(reportPosts()).toHaveLength(0);
  });

  test('sınır hatası backend\'in açıklayıcı mesajıyla gösterilir', async () => {
    const user = userEvent.setup();
    failNextReportCreate(409, { detail: 'Bu analiz için en fazla 20 rapor saklanabilir; yeni rapor için eskilerden birini silin.', code: 'report_limit_reached' });
    renderAt('/analyses/4/report');
    await screen.findByText('Bu analiz için henüz rapor oluşturulmadı');
    await user.click(screen.getByRole('button', { name: 'PDF raporu oluştur' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('en fazla 20 rapor saklanabilir');
    expect(screen.queryByTestId('report-ready')).not.toBeInTheDocument();
  });

  test('tamamlanmamış analizde kısmi rapor uyarısı gösterilir', async () => {
    patchRun(4, { status: 'FAILED' });
    renderAt('/analyses/4/report');
    expect(await screen.findByRole('note')).toHaveTextContent('kısmi (PARTIAL)');
  });

  test('analiz sürerken rapor oluşturulamaz ve istek gönderilmez', async () => {
    patchRun(4, { status: 'GENERATING' });
    renderAt('/analyses/4/report');
    expect(await screen.findByText('Rapor henüz hazırlanamaz')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /raporu oluştur/ })).not.toBeInTheDocument();
    expect(reportPosts()).toHaveLength(0);
  });

  test('oluşan rapor, liste yeniden yüklenmesi beklenmeden listede ve düğme hazır durumda görünür', async () => {
    // main 51401863337 (PDQ-REPORT R-UI-04): "Rapor #2 hazır" görünürken liste eski (1 satır) ve düğme
    // "Rapor hazırlanıyor…" kalıyordu; çünkü düğme listenin yeniden yüklenmesini bekliyordu.
    const user = userEvent.setup();
    seedReport({ analysis_run: 4, format: 'PDF' });
    renderAt('/analyses/4/report');
    const table = await screen.findByRole('table');
    expect(within(table).getAllByRole('row').slice(1)).toHaveLength(1);

    // Oluşturmadan sonraki liste istekleri hiç yanıtlanmaz (yavaş sunucu).
    let hold = false;
    vi.mocked(fetch).mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url;
      if (hold && (init?.method ?? 'GET') === 'GET' && /\/reports\/$/.test(new URL(url).pathname)) {
        return new Promise<Response>(() => {});
      }
      if ((init?.method ?? 'GET') === 'POST') hold = true;
      return fakeFetch(input, init);
    });
    await user.click(screen.getByLabelText('JSON'));
    await user.click(screen.getByRole('button', { name: 'JSON raporu oluştur' }));

    const ready = await screen.findByTestId('report-ready');
    expect(ready).toHaveTextContent('Rapor #2 hazır: JSON');
    const rows = within(screen.getByRole('table')).getAllByRole('row').slice(1);
    expect(rows).toHaveLength(2);
    expect(within(rows[0]).getByRole('button', { name: 'Rapor #2 sil' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'JSON raporu oluştur' })).toBeEnabled();
    expect(screen.queryByText('Rapor hazırlanıyor')).not.toBeInTheDocument();
  });

  test('rapor onayla silinir; vazgeçilirse silinmez', async () => {
    const user = userEvent.setup();
    seedReport({ analysis_run: 4, format: 'PDF' });
    renderAt('/analyses/4/report');
    const table = await screen.findByRole('table');
    await user.click(within(table).getByRole('button', { name: 'Rapor #1 sil' }));
    await user.click(screen.getByRole('button', { name: 'Vazgeç' }));
    expect(fakeCalls().some((c) => c.method === 'DELETE')).toBe(false);

    await user.click(within(table).getByRole('button', { name: 'Rapor #1 sil' }));
    await user.click(screen.getByRole('button', { name: 'Raporu sil' }));
    expect(await screen.findByText('Rapor #1 silindi.')).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText('Bu analiz için henüz rapor oluşturulmadı')).toBeInTheDocument());
    expect(fakeCalls().filter((c) => c.method === 'DELETE').map((c) => c.path)).toEqual(['/api/reports/1/']);
  });
});

describe('Raporlar sayfası', () => {
  test('tüm analizlerin raporları proje ve analiz bağlantısıyla listelenir', async () => {
    seedReport({ analysis_run: 4, format: 'PDF', project_name: 'Sipariş API' });
    seedReport({ analysis_run: 3, format: 'JSON', scope: 'PARTIAL', project_name: 'Kurs API' });
    renderAt('/reports');
    const table = await screen.findByRole('table');
    const rows = within(table).getAllByRole('row').slice(1);
    expect(rows).toHaveLength(2);
    expect(within(rows[0]).getByText('Kurs API')).toBeInTheDocument();
    expect(within(rows[0]).getByText('Kısmi')).toBeInTheDocument();
    expect(within(rows[1]).getByRole('link', { name: '#4' })).toHaveAttribute('href', '/analyses/4/report');
  });

  test('rapor yoksa yönlendirici boş durum gösterilir', async () => {
    renderAt('/reports');
    expect(await screen.findByText('Henüz rapor oluşturmadınız')).toBeInTheDocument();
  });

  test('indirme hatası kullanıcıya gösterilir (başkasının/silinmiş rapor 404)', async () => {
    const user = userEvent.setup();
    seedReport({ analysis_run: 4, format: 'PDF' });
    renderAt('/reports');
    const table = await screen.findByRole('table');
    vi.mocked(fetch).mockImplementationOnce(async () =>
      new Response(JSON.stringify({ detail: 'Bulunamadı.' }), { status: 404, headers: { 'content-type': 'application/json' } }));
    await user.click(within(table).getByRole('button', { name: 'Rapor #1 (PDF) indir' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Kayıt bulunamadı veya bu kayda erişim yetkiniz yok.');
    expect(saved).toHaveLength(0);
  });
});
