import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useParams } from 'react-router-dom';
import { expect, test, vi } from 'vitest';

import { ToastProvider } from '../../components/ui/Toast';
import { mockProjectStore } from '../../lib/api/mock';
import { fakeCalls, fakeFetch } from '../../test/fake-api';
import { ROUTER_FUTURE } from '../../test/router-future';
import { StartAnalysisCard } from './StartAnalysisCard';

function RunRoute() {
  return <div data-testid="run-route">{useParams().id}</div>;
}

function renderCard(projectId = 3) {
  const project = mockProjectStore.projects.find((p) => p.id === projectId)!;
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <MemoryRouter initialEntries={['/projects/3']} future={ROUTER_FUTURE}>
          <Routes>
            <Route path="/projects/:id" element={<StartAnalysisCard project={project} />} />
            <Route path="/analyses/:id" element={<RunRoute />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

const posts = () => fakeCalls().filter((c) => c.method === 'POST' && c.path === '/api/analysis-runs/');

test('kural tabanlı analiz: LLM alanları gönderilmez, kayıt oluşunca detayına gidilir', async () => {
  renderCard();
  expect(screen.getByLabelText('Model')).toBeDisabled();
  await userEvent.click(screen.getByRole('button', { name: 'Analiz başlat' }));
  expect(await screen.findByTestId('run-route')).toHaveTextContent('100');
  expect(JSON.parse(String(posts()[0]!.body))).toEqual({ project: 3, method: 'RULE_BASED', fallback_enabled: true });
});

/** Yalnızca POST /api/analysis-runs/ isteğini değiştirir; diğer istekler (seçenekler) sahte backend'e gider. */
function onCreate(impl: () => Promise<Response>) {
  vi.mocked(fetch).mockImplementation((input, init) =>
    (init?.method ?? 'GET').toUpperCase() === 'POST' && String(input).endsWith('/api/analysis-runs/') ? impl() : fakeFetch(input, init),
  );
}

const jsonResponse = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });

test('LLM yöntemi seçilince sunucunun varsayılan sağlayıcı/modeli seçili gelir ve gönderilir', async () => {
  renderCard();
  await userEvent.selectOptions(screen.getByLabelText('Yöntem'), 'HYBRID');
  await waitFor(() => expect(screen.getByLabelText('Model')).toHaveValue('openai/gpt-oss-120b'));
  expect(screen.getByLabelText('LLM sağlayıcı')).toHaveValue('GROQ');
  expect(screen.getByTestId('method-help')).toHaveTextContent(/zenginleştirir/);
  await userEvent.click(screen.getByRole('button', { name: 'Analiz başlat' }));
  await screen.findByTestId('run-route');
  expect(JSON.parse(String(posts()[0]!.body))).toEqual({
    project: 3,
    method: 'HYBRID',
    llm_provider: 'GROQ',
    llm_model: 'openai/gpt-oss-120b',
    fallback_enabled: true,
  });
});

test('LLM yöntemi seçilen sağlayıcı/model ile gönderilir; model yalnızca izin listesinden seçilir', async () => {
  renderCard();
  await userEvent.selectOptions(screen.getByLabelText('Yöntem'), 'DIRECT_LLM');
  await userEvent.selectOptions(await screen.findByLabelText('LLM sağlayıcı'), 'OLLAMA');
  const model = screen.getByLabelText('Model');
  expect(within(model).getAllByRole('option').map((o) => o.textContent)).toEqual(['llama3', 'qwen2.5-coder']);
  await userEvent.selectOptions(model, 'qwen2.5-coder');
  await userEvent.click(screen.getByLabelText(/fallback/));
  await userEvent.click(screen.getByRole('button', { name: 'Analiz başlat' }));
  await screen.findByTestId('run-route');
  expect(JSON.parse(String(posts()[0]!.body))).toEqual({
    project: 3,
    method: 'DIRECT_LLM',
    llm_provider: 'OLLAMA',
    llm_model: 'qwen2.5-coder',
    fallback_enabled: false,
  });
});

test('sağlayıcı değişince uyumsuz model seçimi temizlenir', async () => {
  renderCard();
  await userEvent.selectOptions(screen.getByLabelText('Yöntem'), 'DIRECT_LLM');
  await userEvent.selectOptions(await screen.findByLabelText('LLM sağlayıcı'), 'OLLAMA');
  await userEvent.selectOptions(screen.getByLabelText('Model'), 'qwen2.5-coder');
  await userEvent.selectOptions(screen.getByLabelText('LLM sağlayıcı'), 'GROQ');
  expect(screen.getByLabelText('Model')).toHaveValue('openai/gpt-oss-120b');
  await userEvent.selectOptions(screen.getByLabelText('LLM sağlayıcı'), 'OLLAMA');
  expect(screen.getByLabelText('Model')).toHaveValue('llama3'); // eski seçim geri gelmez
});

test('sunucuda yapılandırılmamış sağlayıcı açıkça belirtilir; erişilebilir gibi gösterilmez', async () => {
  renderCard();
  await userEvent.selectOptions(screen.getByLabelText('Yöntem'), 'DIRECT_LLM');
  await userEvent.selectOptions(await screen.findByLabelText('LLM sağlayıcı'), 'GEMINI');
  expect(screen.getByRole('option', { name: 'Gemini (sunucuda yapılandırılmamış)' })).toBeInTheDocument();
  expect(screen.getByRole('note')).toHaveTextContent(/kural tabanlı yöntemle üretilir \(fallback\)/);
  await userEvent.click(screen.getByLabelText(/fallback/));
  expect(screen.getByRole('note')).toHaveTextContent(/fallback kapalı; sunucu isteği reddedecektir/);
});

test('model seçenekleri alınamazsa LLM yöntemi gönderilemez; kural tabanlı çalışmaya devam eder', async () => {
  vi.mocked(fetch).mockImplementation((input, init) =>
    String(input).includes('generation-options') ? Promise.resolve(jsonResponse(500, { detail: 'x' })) : fakeFetch(input, init),
  );
  renderCard();
  await userEvent.selectOptions(screen.getByLabelText('Yöntem'), 'DIRECT_LLM');
  expect(await screen.findByText(/Model seçenekleri alınamadı/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Analiz başlat' })).toBeDisabled();
  expect(posts()).toHaveLength(0);
  await userEvent.selectOptions(screen.getByLabelText('Yöntem'), 'RULE_BASED');
  await userEvent.click(screen.getByRole('button', { name: 'Analiz başlat' }));
  await screen.findByTestId('run-route');
});

test('aktif analiz çakışması (409) gösterilir, devam eden analize bağlantı verilir, yönlendirme yapılmaz', async () => {
  onCreate(() =>
    Promise.resolve(jsonResponse(409, { code: 'active_run_exists', detail: 'Bu proje için zaten aktif (sonlanmamış) bir analiz var.' })),
  );
  renderCard();
  await userEvent.click(screen.getByRole('button', { name: 'Analiz başlat' }));
  const alert = await screen.findByRole('alert');
  expect(alert).toHaveTextContent('zaten aktif');
  expect(within(alert).getByRole('link', { name: 'Devam eden analizi görüntüle' })).toHaveAttribute('href', '/analyses?project=3');
  expect(screen.queryByTestId('run-route')).not.toBeInTheDocument();
});

test('referans eksikliği (400 project) güvenli mesajla gösterilir', async () => {
  onCreate(() =>
    Promise.resolve(jsonResponse(400, { code: 'validation_error', detail: 'Gönderilen veriler doğrulanamadı.', project: ['Projenin etkin erişim kuralı (ACCESS_RULE) referansı yok; beklenen sonuç uydurulmadan test üretilemez. Önce referans gereksinimlerini yükleyin.'] })),
  );
  renderCard();
  await userEvent.click(screen.getByRole('button', { name: 'Analiz başlat' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('ACCESS_RULE');
  expect(screen.queryByTestId('run-route')).not.toBeInTheDocument();
});

test('gönderim sürerken çift tıklama ikinci kayıt oluşturmaz; hata sonrası POST otomatik tekrarlanmaz', async () => {
  let release!: (r: Response) => void;
  onCreate(() => new Promise<Response>((r) => (release = r)));
  renderCard();
  const button = screen.getByRole('button', { name: 'Analiz başlat' });
  await userEvent.dblClick(button);
  const busy = await screen.findByRole('button', { name: 'Başlatılıyor…' });
  expect(busy).toBeDisabled();
  await userEvent.click(busy);
  const creates = () => vi.mocked(fetch).mock.calls.filter(([u, i]) => String(u).endsWith('/api/analysis-runs/') && i?.method === 'POST');
  expect(creates()).toHaveLength(1);
  release(jsonResponse(500, { detail: 'x' }));
  expect(await screen.findByRole('alert')).toHaveTextContent(/beklenmeyen/i);
  expect(creates()).toHaveLength(1);
});

test('H8-02: açıklama yürütmeyi yanlış anlatmaz (sandbox varken çalıştırılır, yoksa çalıştırılmadığı gösterilir)', () => {
  renderCard();
  expect(screen.queryByText(/bu sürümde yapılmaz/)).not.toBeInTheDocument();
  expect(screen.getByText(/izole Docker sandbox'ında çalıştırılır/)).toBeInTheDocument();
  expect(screen.getByText(/sandbox kapalıysa testler çalıştırılmaz ve bu durum sonuçta açıkça gösterilir/)).toBeInTheDocument();
});

test('H8-02: sağlayıcı yapılandırılmamış ve fallback kapalıysa sunucunun 503 nedeni anlaşılır biçimde gösterilir', async () => {
  onCreate(() => Promise.resolve(jsonResponse(503, { code: 'llm_provider_unavailable', detail: 'x' })));
  renderCard();
  await userEvent.selectOptions(screen.getByLabelText('Yöntem'), 'DIRECT_LLM');
  await waitFor(() => expect(screen.getByLabelText('Model')).not.toBeDisabled());
  await userEvent.click(screen.getByRole('checkbox'));
  await userEvent.click(screen.getByRole('button', { name: 'Analiz başlat' }));
  const alert = await screen.findByRole('alert');
  expect(alert).toHaveTextContent(/LLM sağlayıcısı sunucuda yapılandırılmamış/);
  expect(alert).not.toHaveTextContent(/beklenmeyen bir hata/);
});
