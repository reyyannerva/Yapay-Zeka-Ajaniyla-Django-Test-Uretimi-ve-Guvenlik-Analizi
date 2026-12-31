// H7-01 / #52 — gerçek analiz ekranlarının API verisiyle davranışı. `fetch` sahte backend'e (test/fake-api.ts)
// yönlendirilir: bu bir bileşen/entegrasyon testidir, gerçek backend E2E kanıtı değildir (bkz. e2e/h7-01).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Navigate, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, test, vi } from 'vitest';

import { EMPTY_AST, fakeFetch, patchRun, seedAst, seedExecutions, seedFindings, seedTests } from '../../../test/fake-api';
import { FIVE_METHOD_AST, SAFE_CODE, generation, tests } from '../../../test/h7-fixtures';
import { ROUTER_FUTURE } from '../../../test/router-future';
import { AnalysisLayout } from '../AnalysisLayout';
import { EndpointsPage } from '../EndpointsPage';
import { FindingsPage } from '../FindingsPage';
import { GeneratedTestsPage } from '../GeneratedTestsPage';
import { ReportPage } from '../ReportPage';
import { ResultsPage } from '../ResultsPage';
import { RunSummaryPage } from '../RunSummaryPage';
import { RUN_POLL_INTERVAL_MS } from '../useAnalysisData';
import type { ApiSecurityFinding, ApiTestExecutionRow, TestExecutionStatus } from '../../../types';

afterEach(() => {
  vi.useRealTimers();
});

function renderAt(path: string, client = new QueryClient({ defaultOptions: { queries: { retry: false } } })) {
  const utils = render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]} future={ROUTER_FUTURE}>
        <Routes>
          <Route path="/analyses/:id" element={<AnalysisLayout source="api" />}>
            <Route index element={<Navigate to="summary" replace />} />
            <Route path="summary" element={<RunSummaryPage />} />
            <Route path="endpoints" element={<EndpointsPage />} />
            <Route path="tests" element={<GeneratedTestsPage />} />
            <Route path="results" element={<ResultsPage />} />
            <Route path="findings" element={<FindingsPage />} />
            <Route path="report" element={<ReportPage />} />
          </Route>
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { ...utils, client };
}

const calls = (fragment: string) => vi.mocked(fetch).mock.calls.filter(([u]) => String(u).includes(fragment));

describe('gerçek AST sonuçları', () => {
  test('beş HTTP metodu gerçek veriden sayılır ve hepsi listelenir', async () => {
    seedAst(4, FIVE_METHOD_AST);
    renderAt('/analyses/4/endpoints');
    const region = await screen.findByRole('region', { name: 'Kaynak kod analizi' });
    const group = within(region).getByRole('group', { name: 'HTTP metodu' });
    for (const [m, n] of [['GET', '2'], ['POST', '1'], ['PUT', '1'], ['PATCH', '1'], ['DELETE', '1']] as const) {
      expect(within(group).getByRole('button', { name: new RegExp(`^${m}\\s*${n}$`) })).toBeInTheDocument();
    }
    expect(within(region).getAllByRole('row')).toHaveLength(1 + 6);
    expect(within(region).getByText('6 / 6 işlem gösteriliyor')).toBeInTheDocument();
  });

  test('bilinmeyen izin/kimlik doğrulama "Bilinmiyor" görünür; herkese açık denmez', async () => {
    seedAst(4, FIVE_METHOD_AST);
    renderAt('/analyses/4/endpoints');
    const region = await screen.findByRole('region', { name: 'Kaynak kod analizi' });
    const postRow = within(region).getAllByRole('row').find((r) => within(r).queryByText('POST'))!;
    expect(within(postRow).getAllByText('Bilinmiyor').length).toBeGreaterThanOrEqual(2);
    expect(within(postRow).getByText('Dinamik izinler')).toBeInTheDocument();
    expect(region).not.toHaveTextContent(/herkese açık endpoint/i);
    // [] = açıkça izin sınıfı yok (bilinmiyor ile karışmaz)
    const deleteRow = within(region).getAllByRole('row').find((r) => within(r).queryByText('DELETE'))!;
    expect(within(deleteRow).getByText('İzin sınıfı yok')).toBeInTheDocument();
    expect(within(deleteRow).getByText(/Kapsam dışı · Özel izin sınıfı/)).toBeInTheDocument();
  });

  test('FBV, ViewSet ve generic view türleri ayrı gösterilir; dosya:satır görünür', async () => {
    seedAst(4, FIVE_METHOD_AST);
    renderAt('/analyses/4/endpoints');
    const region = await screen.findByRole('region', { name: 'Kaynak kod analizi' });
    expect(within(region).getByText('Fonksiyon (FBV)')).toBeInTheDocument();
    expect(within(region).getAllByText('ViewSet').length).toBeGreaterThan(0);
    expect(within(region).getByText('Generic view')).toBeInTheDocument();
    expect(within(region).getByText('sample_app/catalog/views.py:90')).toBeInTheDocument();
  });

  test('metot filtresi ve belirsizlik filtresi gerçek satırları süzer', async () => {
    seedAst(4, FIVE_METHOD_AST);
    renderAt('/analyses/4/endpoints');
    const region = await screen.findByRole('region', { name: 'Kaynak kod analizi' });
    await userEvent.click(within(region).getByRole('button', { name: /^PATCH/ }));
    expect(within(region).getByText('1 / 6 işlem gösteriliyor')).toBeInTheDocument();
    await userEvent.click(within(region).getByRole('button', { name: 'Filtreleri temizle' }));
    await userEvent.click(within(region).getByLabelText('Yalnızca belirsizlik içerenler'));
    expect(within(region).getByText('1 / 6 işlem gösteriliyor')).toBeInTheDocument();
  });

  test('ayar gözlemleri doğrulanmamış olarak etiketlenir', async () => {
    seedAst(4, FIVE_METHOD_AST);
    renderAt('/analyses/4/endpoints');
    const list = await screen.findByRole('list', { name: 'Yapılandırma gözlemleri' });
    expect(within(list).getByText('Doğrulanmamış gözlem')).toBeInTheDocument();
    expect(screen.getByText(/doğrulanmış güvenlik\s+açığı değildir/)).toBeInTheDocument();
  });

  test('başarısız AST ve henüz çalışmamış analiz ayrı durumlardır', async () => {
    seedAst(4, { ...EMPTY_AST, available: true, status: 'failed', error_code: 'AST_INVALID' });
    renderAt('/analyses/4/endpoints');
    expect(await screen.findByText('Kaynak kod analizi başarısız')).toBeInTheDocument();
    expect(screen.getByText(/ROOT_URLCONF/)).toBeInTheDocument();
  });

  test('AST yokken başarısız analizde sonraki adım önerilir', async () => {
    renderAt('/analyses/1/endpoints'); // mock #1: FAILED
    patchRun(1, { error_code: 'REFERENCE_MISSING' });
    expect(await screen.findByText('Kaynak kod analizi yapılamadı')).toBeInTheDocument();
  });
});

describe('üretilen testler', () => {
  test('liste gerçek API’den gelir; kod düz metin olarak gösterilir (HTML yorumlanmaz)', async () => {
    seedTests(4, tests());
    renderAt('/analyses/4/tests');
    const region = await screen.findByRole('region', { name: 'Otomatik Pytest üretimi' });
    expect(within(region).getByRole('list', { name: 'Üretilen testler' }).children).toHaveLength(3);
    const code = await screen.findByLabelText('test_get_user_403 Pytest kodu');
    expect(code.textContent).toContain("<script>alert('x')</script>");
    expect(document.querySelector('script')).toBeNull();
    expect(calls('/api/generated-tests/?analysis_run=4')).toHaveLength(1);
    expect(SAFE_CODE).toContain('<script>');
  });

  test('çalıştırılmamış test "Çalıştırılmadı" görünür; statik doğrulama PASS sayılmaz', async () => {
    seedTests(4, tests());
    renderAt('/analyses/4/tests');
    const panel = await screen.findByRole('region', { name: 'Test ayrıntısı' });
    expect(within(panel).getByText('Çalıştırılmadı')).toBeInTheDocument();
    expect(within(panel).queryByText('Geçti')).not.toBeInTheDocument();
    expect(await within(panel).findByText('Evet (henüz çalıştırılmadı)')).toBeInTheDocument();
    expect(within(panel).getByText('Referansla tutarlı')).toBeInTheDocument();
  });

  // H9-02 / #65 regresyonu: gerçek CI ekran görüntüsünde yürütülmüş (Geçti) testin ayrıntısı "henüz çalıştırılmadı"
  // diyordu. Yürütme denemesi varsa bu ifade gösterilmez.
  test('yürütülmüş testte "henüz çalıştırılmadı" yazmaz; deneme sonucu ile çelişmez', async () => {
    const [first, ...rest] = tests();
    seedTests(4, [{
      ...first!,
      latest_execution_status: 'PASS',
      executions: [{ id: 1, attempt_number: 1, status: 'PASS', observed_status: 403, started_at: '2026-12-03T10:01:00Z',
        finished_at: '2026-12-03T10:01:01Z', duration_ms: 2, error_type: null, error_origin: null, error_summary: '' }],
    }, ...rest]);
    renderAt('/analyses/4/tests');
    const panel = await screen.findByRole('region', { name: 'Test ayrıntısı' });
    expect(await within(panel).findByText('Evet (yürütüldü; denemeler aşağıda)')).toBeInTheDocument();
    expect(within(panel).queryByText('Evet (henüz çalıştırılmadı)')).not.toBeInTheDocument();
    expect(within(panel).queryByText('Çalıştırılmadı')).not.toBeInTheDocument();
  });

  test('düzeltilen testte ilk üretim ve nihai kod ayrı gösterilir', async () => {
    seedTests(4, tests());
    renderAt('/analyses/4/tests');
    await userEvent.click(await screen.findByRole('button', { name: /test_patch_owner_200/ }));
    expect(await screen.findByText('Nihai (düzeltilmiş) Pytest kodu')).toBeInTheDocument();
    expect(screen.getByLabelText('test_patch_owner_200 ilk üretim kodu')).toHaveTextContent('def test_patch_owner_200(:');
    expect(screen.getByText('Düzeltildi, sonra geçerli')).toBeInTheDocument();
  });

  test('düzeltme yapılmayan testte ilk üretim kodu bölümü yoktur', async () => {
    seedTests(4, tests());
    renderAt('/analyses/4/tests');
    await screen.findByLabelText('test_get_user_403 Pytest kodu');
    expect(screen.queryByText(/İlk üretim kodu/)).not.toBeInTheDocument();
    expect(screen.getByText('Yapılmadı')).toBeInTheDocument();
  });

  test('geçersiz testte doğrulama hatası gösterilir', async () => {
    seedTests(4, tests());
    renderAt('/analyses/4/tests');
    await userEvent.click(await screen.findByRole('button', { name: /test_delete_anon_401/ }));
    const errors = await screen.findByRole('list', { name: 'Doğrulama hataları' });
    expect(errors).toHaveTextContent('SYNTAX_ERROR: invalid syntax');
    expect(screen.getByText('Hayır')).toBeInTheDocument();
  });

  test('HTTP metodu filtresi PUT/PATCH/DELETE dahil çalışır', async () => {
    seedTests(4, tests());
    renderAt('/analyses/4/tests');
    const region = await screen.findByRole('region', { name: 'Otomatik Pytest üretimi' });
    await userEvent.click(within(region).getByRole('button', { name: /^DELETE/ }));
    expect(within(region).getByRole('list', { name: 'Üretilen testler' }).children).toHaveLength(1);
  });

  test('fallback olduysa kural tabanlı üretim açıkça belirtilir; LLM modeli kullanılmış gibi gösterilmez', async () => {
    seedTests(4, tests());
    patchRun(4, {
      generation: generation({ method_used: 'RULE_BASED', provider_used: null, model_used: null, fallback_applied: true, llm_error_code: 'LLM_CONNECTION', llm_error_message: 'LLM sağlayıcısına bağlanılamadı.' }),
    });
    renderAt('/analyses/4/tests');
    expect(await screen.findByRole('note')).toHaveTextContent('LLM sağlayıcısına bağlanılamadı. Testler kural tabanlı yöntemle üretildi (fallback).');
    await userEvent.click(screen.getByRole('button', { name: /test_patch_owner_200/ }));
    const panel = await screen.findByRole('region', { name: 'Test ayrıntısı' });
    expect(within(panel).getByText('Bilinmiyor', { selector: 'span' })).toBeInTheDocument();
  });

  test('test yokken aktif analizde "sürüyor", başarısızda neden ve sonraki adım', async () => {
    patchRun(4, { status: 'FAILED', error_code: 'FIXTURE_DATA_MISSING', error_message: 'Test verisi bulunamadı.' });
    renderAt('/analyses/4/tests');
    expect(await screen.findByText('Test üretilmedi')).toBeInTheDocument();
    expect(screen.getByText(/fixture JSON/)).toBeInTheDocument();
  });
});

describe('özet: üretim, doğrulama ve yürütme ayrımı', () => {
  test('GENERATED: üretim tamam, yürütme "Henüz yok"; başarı oranı gösterilmez', async () => {
    seedTests(4, tests());
    patchRun(4, { status: 'GENERATED', generated_test_count: 3, generation: generation({ method_used: 'RULE_BASED', method_requested: 'RULE_BASED', provider_requested: null, model_requested: null, provider_used: null, model_used: null }), llm_provider: null, llm_model: null, method: 'RULE_BASED', progress: { total: 0, completed: 0, running: 0, pending: 0, by_status: {}, completed_duration_ms_total: 0, completed_with_duration: 0, run_started_at: null, percent: null } });
    renderAt('/analyses/4/summary');
    const stages = await screen.findByRole('list', { name: 'Üretim, doğrulama ve yürütme aşamaları' });
    const items = within(stages).getAllByRole('listitem');
    expect(items[0]).toHaveAttribute('data-state', 'done');
    await waitFor(() => expect(items[1]).toHaveTextContent('2 sözdizimi ve politika uygun · 1 geçersiz · 1 düzeltildi'));
    expect(items[2]).toHaveAttribute('data-state', 'not_available');
    expect(items[2]).toHaveTextContent('Testler henüz çalıştırılmadı');
    expect(screen.getByText(/gerçek sandbox yürütmesi henüz yapılmadı/)).toBeInTheDocument();
    expect(screen.queryByText(/%100/)).not.toBeInTheDocument();
  });

  test('WORKSPACE_ERROR: hiçbir test çalışmadıysa yürütme kartı "Başarısız"; "Tamamlandı · 17/17 yürütüldü" gösterilmez', async () => {
    seedTests(4, tests());
    patchRun(4, {
      status: 'FAILED', error_code: 'WORKSPACE_ERROR', error_message: 'Proje, izole çalışma alanına güvenli biçimde hazırlanamadı; testler çalıştırılmadı.',
      generated_test_count: 17,
      progress: { total: 17, completed: 17, running: 0, pending: 0, by_status: { NOT_RUN: 17 }, completed_duration_ms_total: 0, completed_with_duration: 0, run_started_at: null, percent: 100 },
    });
    renderAt('/analyses/4/summary');
    const stages = await screen.findByRole('list', { name: 'Üretim, doğrulama ve yürütme aşamaları' });
    const execution = within(stages).getAllByRole('listitem')[2]!;
    expect(execution).toHaveAttribute('data-state', 'failed');
    expect(within(execution).getByText('Başarısız')).toBeInTheDocument();
    expect(execution).toHaveTextContent('17 test çalıştırılmadı');
    expect(execution).not.toHaveTextContent('Tamamlandı');
    expect(execution).not.toHaveTextContent('yürütüldü');
  });

  test('istenen ve kullanılan sağlayıcı/model ayrı gösterilir', async () => {
    patchRun(4, { method: 'HYBRID', llm_provider: 'GROQ', llm_model: 'openai/gpt-oss-120b', generation: generation() });
    renderAt('/analyses/4/summary');
    const card = await screen.findByLabelText('Üretim yöntemi ve model');
    expect(within(card).getByText('İstenen sağlayıcı / model').nextSibling).toHaveTextContent('Groq · openai/gpt-oss-120b');
    expect(within(card).getByText('Kullanılan sağlayıcı / model').nextSibling).toHaveTextContent('Groq · openai/gpt-oss-120b');
    expect(within(card).getByText('Uygulanmadı')).toBeInTheDocument();
  });

  test('fallback: seçilen LLM, kullanılan kural tabanlı; neden güvenli mesajla', async () => {
    patchRun(4, {
      method: 'DIRECT_LLM', llm_provider: 'GEMINI', llm_model: 'gemini-1.5-flash',
      generation: generation({ method_requested: 'DIRECT_LLM', method_used: 'RULE_BASED', provider_requested: 'GEMINI', provider_used: null, model_used: null, fallback_applied: true, llm_error_code: 'LLM_AUTH', llm_error_message: 'LLM sağlayıcısında kimlik doğrulama veya yapılandırma hatası.' }),
    });
    renderAt('/analyses/4/summary');
    const card = await screen.findByLabelText('Üretim yöntemi ve model');
    expect(within(card).getByText('Kullanılan yöntem').nextSibling).toHaveTextContent('Kural tabanlı');
    expect(within(card).getByText('Kullanılan sağlayıcı / model').nextSibling).toHaveTextContent('Dil modeli kullanılmadı');
    expect(within(card).getByRole('note')).toHaveTextContent('bu testler LLM çıktısı değildir');
    expect(screen.getByText(/LLM tabanlı → Kural tabanlı \(fallback\)/)).toBeInTheDocument();
  });

  test('fallback kapalıyken LLM hatası: test üretilmedi uyarısı', async () => {
    patchRun(4, { status: 'FAILED', generation: generation({ method_used: 'DIRECT_LLM', provider_used: null, model_used: null, llm_error_code: 'LLM_TIMEOUT', llm_error_message: 'LLM sağlayıcısı zamanında yanıt vermedi.', generated_count: 0 }) });
    renderAt('/analyses/4/summary');
    const card = await screen.findByLabelText('Üretim yöntemi ve model');
    expect(within(card).getByRole('alert')).toHaveTextContent('Fallback kapalı olduğu için test üretilmedi.');
  });

  // H9-02 / #65: backend'in her LLM hata sınıfı için döndürdüğü güvenli katalog mesajı (core/generation/failures.py)
  // fallback notunda aynen gösterilir; hiçbir sınıfta kural tabanlı testler LLM çıktısı gibi sunulmaz.
  test.each([
    ['LLM_QUOTA', 'LLM sağlayıcısının kullanım kotası aşıldı.'],
    ['LLM_RATE_LIMIT', 'LLM sağlayıcısının istek hızı sınırına ulaşıldı.'],
    ['LLM_TIMEOUT', 'LLM sağlayıcısı zamanında yanıt vermedi.'],
    ['LLM_CONNECTION', 'LLM sağlayıcısına bağlanılamadı.'],
    ['LLM_UNAVAILABLE', 'LLM sağlayıcısı geçici olarak kullanılamıyor.'],
    ['LLM_MODEL_NOT_FOUND', 'Seçilen model sağlayıcıda bulunamadı.'],
    ['LLM_INVALID_OUTPUT', 'Model geçerli bir Pytest çıktısı üretmedi.'],
  ])('fallback nedeni %s: güvenli mesaj gösterilir, model kullanılmış gibi sunulmaz', async (code, message) => {
    patchRun(4, {
      method: 'DIRECT_LLM', llm_provider: 'GROQ', llm_model: 'openai/gpt-oss-120b',
      generation: generation({ method_requested: 'DIRECT_LLM', method_used: 'RULE_BASED', provider_used: null, model_used: null, fallback_applied: true, llm_error_code: code, llm_error_message: message }),
    });
    renderAt('/analyses/4/summary');
    const card = await screen.findByLabelText('Üretim yöntemi ve model');
    expect(within(card).getByText('Fallback').nextSibling).toHaveTextContent('Uygulandı');
    expect(within(card).getByText('Kullanılan sağlayıcı / model').nextSibling).toHaveTextContent('Dil modeli kullanılmadı');
    expect(within(card).getByRole('note')).toHaveTextContent(`${message} Test üretimi kural tabanlı yöntemle tamamlandı; bu testler LLM çıktısı değildir.`);
    expect(card).not.toHaveTextContent(code);
  });

  test('istem sürümü ve güvenlik politikası backend protokol kaydından gösterilir (H9-02 regresyonu)', async () => {
    patchRun(4, {
      method: 'HYBRID', llm_provider: 'OLLAMA', llm_model: 'qwen2.5-coder:1.5b',
      generation: generation({
        provider_requested: 'OLLAMA', model_requested: 'qwen2.5-coder:1.5b', provider_used: 'OLLAMA', model_used: 'qwen2.5-coder:1.5b',
        protocol: { protocol_version: 'generation_protocol_v1', prompt_version: 'pytest_v3', llm_attribution: 'structured_context_llm', reference_filtering: true, security_policy: 'policy_v2' },
        llm_settings: [{ prompt_version: 'pytest_v3', temperature: 0, max_tokens: 1500 }],
      }),
    });
    renderAt('/analyses/4/summary');
    const card = await screen.findByLabelText('Üretim yöntemi ve model');
    expect(within(card).getByText('İstem sürümü / güvenlik politikası').nextSibling).toHaveTextContent('pytest_v3 · policy_v2');
    expect(within(card).getByText('Kullanılan sağlayıcı / model').nextSibling).toHaveTextContent('Ollama · qwen2.5-coder:1.5b');
  });

  test('kural tabanlıda istem sürümü yok; eski kayıtta protokol yoksa uydurulmaz', async () => {
    patchRun(4, {
      method: 'RULE_BASED', llm_provider: null, llm_model: null,
      generation: generation({ method_requested: 'RULE_BASED', method_used: 'RULE_BASED', provider_requested: null, model_requested: null, provider_used: null, model_used: null,
        protocol: { protocol_version: 'generation_protocol_v1', prompt_version: null, llm_attribution: null, reference_filtering: true, security_policy: 'policy_v2' }, llm_settings: [] }),
    });
    const { unmount } = renderAt('/analyses/4/summary');
    const card = await screen.findByLabelText('Üretim yöntemi ve model');
    expect(within(card).getByText('İstem sürümü / güvenlik politikası').nextSibling).toHaveTextContent('İstem yok (kural tabanlı) · policy_v2');
    unmount();
    patchRun(4, { generation: generation({ protocol: undefined }) });
    renderAt('/analyses/4/summary');
    const legacy = await screen.findByLabelText('Üretim yöntemi ve model');
    expect(within(legacy).getByText('İstem sürümü / güvenlik politikası').nextSibling).toHaveTextContent('Kayıtta yok');
  });

  test('atlanan senaryolar listelenir (eksik test verisi uydurulmaz)', async () => {
    patchRun(4, { generation: generation({ skipped_scenarios: [{ scenario_id: 'REQ-ART-CREATE-OWNER', code: 'MISSING_SCENARIO_DATA' }] }) });
    renderAt('/analyses/4/summary');
    await userEvent.click(await screen.findByText(/Atlanan senaryolar/));
    expect(screen.getByText('REQ-ART-CREATE-OWNER')).toBeInTheDocument();
  });

  test('referans kuralı olmayan işlemler raporlanır; eski kayıtta "Kayıtta yok" gösterilir', async () => {
    const coverage = { operations: 3, covered: 2, unmatched_rules: 1,
      uncovered: [{ endpoint_id: 'EP-X', path: '/api/x/{pk}/', method: 'DELETE', action: 'destroy' }] };
    patchRun(4, { generation: generation({ reference_coverage: coverage }) });
    const { unmount } = renderAt('/analyses/4/summary');
    const card = await screen.findByLabelText('Üretim yöntemi ve model');
    expect(within(card).getByText('Referans kapsamı').nextSibling).toHaveTextContent('2/3 işlemin referans kuralı var · 1 kural uç noktaya eşlenemedi');
    await userEvent.click(screen.getByText(/Referans kuralı olmayan işlemler/));
    expect(screen.getByText('DELETE /api/x/{pk}/')).toBeInTheDocument();
    unmount();
    patchRun(4, { generation: generation({ reference_coverage: null }) });
    renderAt('/analyses/4/summary');
    const legacy = await screen.findByLabelText('Üretim yöntemi ve model');
    expect(within(legacy).getByText('Referans kapsamı').nextSibling).toHaveTextContent('Kayıtta yok');
  });

  test('başarısız analizde güvenli mesaj ve yapılabilecek adım gösterilir', async () => {
    patchRun(4, { status: 'FAILED', error_code: 'REFERENCE_MISSING', error_message: 'Projenin bağımsız referans gereksinimi yok.' });
    renderAt('/analyses/4/summary');
    const alert = (await screen.findAllByRole('alert'))[0]!;
    expect(alert).toHaveTextContent('Projenin bağımsız referans gereksinimi yok.');
    expect(alert).toHaveTextContent(/Ne yapabilirsiniz: Proje sayfasından/);
  });
});

const execRow = (id: number, status: TestExecutionStatus, extra: Partial<ApiTestExecutionRow> = {}): ApiTestExecutionRow => ({
  id, generated_test: id, test_module: 'test_articles.py', test_name: `test_case_${id}`, requirement_code: '',
  is_security_test: false, attempt_number: 1, status, observed_status: null, started_at: null, finished_at: null,
  duration_ms: null, error_type: null, error_origin: null, error_summary: '', skip_reason: null, pytest_outcome: null,
  ...extra,
});

describe('H7-02 yürütme ve bulgu ekranları gerçek API verisi gösterir', () => {
  test('yürütme kaydı yoksa PASS/FAIL, süre veya ETA gösterilmez; sandbox nedeni açıkça yazılır', async () => {
    seedTests(4, tests());
    patchRun(4, { execution: { attempt: null, state: 'UNAVAILABLE', phase: null, eligible: null, collected: null,
      outcome: null, queued_at: null, started_at: null, finished_at: null, counts: null, percent: null,
      eta_seconds: null, isolation: null, message: "Test yürütme sandbox'ı (Docker) bu ortamda kullanılamıyor; testler çalıştırılmadı." } });
    renderAt('/analyses/4/results');
    expect(await screen.findByText('Testler henüz çalıştırılmadı')).toBeInTheDocument();
    expect(screen.getByText(/sandbox'ı \(Docker\) bu ortamda kullanılamıyor/)).toBeInTheDocument();
    expect(screen.queryByText('Geçti')).not.toBeInTheDocument();
  });

  test('gerçek yürütme satırları durum, süre, atlama nedeni ve canlı ETA ile gösterilir', async () => {
    patchRun(4, { status: 'EXECUTING', execution: { attempt: 1, state: 'RUNNING', phase: 'RUNNING_TESTS', eligible: 4,
      collected: 4, outcome: null, queued_at: null, started_at: null, finished_at: null, counts: null, percent: 50,
      eta_seconds: 42, isolation: null } });
    seedExecutions(4, [execRow(1, 'PASS', { duration_ms: 120 }), execRow(2, 'FAIL', { error_summary: 'assert 403 == 200' }),
      execRow(3, 'SKIPPED', { skip_reason: 'veri yok' }), execRow(4, 'RUNNING')]);
    renderAt('/analyses/4/results');
    expect(await screen.findByText('3 / 4')).toBeInTheDocument();
    expect(screen.getByText('~42 sn')).toBeInTheDocument();
    expect(screen.getByText('Atlama nedeni: veri yok')).toBeInTheDocument();
    expect(screen.getByText('120 ms')).toBeInTheDocument();
  });

  test('H7-05: özet sayılar başlıkla aynı anlık görüntüden gelir; daha yeni liste özeti değiştirmez', async () => {
    // Başlık (run.execution) 14/15 derken liste sorgusu bir yoklama önde olabilir (15/15). Özet tutarlı kalmalı.
    patchRun(4, { status: 'EXECUTING', execution: { attempt: 1, state: 'RUNNING', phase: 'RUNNING_TESTS', eligible: 3,
      collected: 3, outcome: null, queued_at: null, started_at: null, finished_at: null,
      counts: { PASS: 1, RUNNING: 1, PENDING: 1 }, percent: 33.33, eta_seconds: null, isolation: null } });
    seedExecutions(4, [execRow(1, 'PASS'), execRow(2, 'PASS'), execRow(3, 'FAIL')]);
    renderAt('/analyses/4/results');
    expect(await screen.findByText('1 / 3')).toBeInTheDocument();
    expect(screen.queryByText('3 / 3')).not.toBeInTheDocument();
  });

  test('ETA belirsizse uydurulmaz', async () => {
    patchRun(4, { status: 'EXECUTING', execution: { attempt: 1, state: 'RUNNING', phase: null, eligible: 2, collected: 2,
      outcome: null, queued_at: null, started_at: null, finished_at: null, counts: null, percent: 0, eta_seconds: null,
      isolation: null } });
    seedExecutions(4, [execRow(1, 'RUNNING'), execRow(2, 'PENDING')]);
    renderAt('/analyses/4/results');
    expect(await screen.findByText('Hesaplanamıyor')).toBeInTheDocument();
  });

  test('bulgular sınıf/önem/güven/OWASP ayrı gösterilir; araç hatası "bulgu yok" sayılmaz', async () => {
    patchRun(4, { security: { tools: { bandit: { status: 'TOOL_ERROR' }, django_checklist: { status: 'OK', findings: 1 } },
      total: 1, by_classification: { POSSIBLE: 1 }, by_severity: { MEDIUM: 1 }, by_source: { DJANGO_CHECKLIST: 1 } } });
    seedFindings(4, [{ id: 1, analysis_run: 4, test_execution: null, endpoint: null, source: 'DJANGO_CHECKLIST',
      sources: ['DJANGO_CHECKLIST'], rule_id: 'ALLOWED_HOSTS_WILDCARD', severity: 'MEDIUM', confidence: 'HIGH',
      classification: 'POSSIBLE', owasp_category: 'API8:2023', title: 'ALLOWED_HOSTS joker karakter içeriyor',
      description: '', file_path: 'config/settings.py', line_number: 21, evidence_excerpt: "ALLOWED_HOSTS = literal ['*']",
      recommendation_key: 'ALLOWED_HOSTS_WILDCARD', recommendation: "ALLOWED_HOSTS'ta '*' yerine gerçek alan adlarını listeleyin.",
      evidence: [], created_at: '2026-12-03T10:00:00Z' }]);
    renderAt('/analyses/4/findings');
    expect(await screen.findByText('ALLOWED_HOSTS joker karakter içeriyor')).toBeInTheDocument();
    expect(screen.getByText(/OWASP API 2023: API8:2023/)).toBeInTheDocument();
    expect(screen.getByText(/Güven: HIGH/)).toBeInTheDocument();
    expect(screen.getByText('config/settings.py:21')).toBeInTheDocument();
    expect(screen.getByRole('alert')).toHaveTextContent(/“bulgu yok” sonucu çıkarılamaz/);
  });

  test('açıklamayla aynı olan kanıt metni ikinci kez gösterilmez; farklı kanıt gösterilir', async () => {
    patchRun(4, { security: { tools: { check_deploy: { status: 'OK', findings: 2 } },
      total: 2, by_classification: { POSSIBLE: 2 }, by_severity: { LOW: 2 }, by_source: { CHECK_DEPLOY: 2 } } });
    const base: Omit<ApiSecurityFinding, 'id' | 'rule_id' | 'title' | 'description' | 'evidence_excerpt'> = { analysis_run: 4, test_execution: null, endpoint: null, source: 'CHECK_DEPLOY',
      sources: ['CHECK_DEPLOY'], severity: 'LOW', confidence: 'MEDIUM', classification: 'POSSIBLE',
      owasp_category: 'API8:2023', file_path: '', line_number: null, recommendation_key: '', recommendation: '',
      evidence: [], created_at: '2026-12-03T10:00:00Z' };
    seedFindings(4, [
      { ...base, id: 1, rule_id: 'security.W004', title: 'HSTS ayarı yok', description: 'SECURE_HSTS_SECONDS ayarlanmamış.',
        evidence_excerpt: 'SECURE_HSTS_SECONDS ayarlanmamış.\n' },
      { ...base, id: 2, rule_id: 'security.W008', title: 'SSL yönlendirmesi kapalı', description: 'SECURE_SSL_REDIRECT False.',
        evidence_excerpt: 'SECURE_SSL_REDIRECT = False' },
    ]);
    renderAt('/analyses/4/findings');
    expect(await screen.findByText('HSTS ayarı yok')).toBeInTheDocument();
    expect(screen.getByText('SECURE_HSTS_SECONDS ayarlanmamış.')).toBeInTheDocument();
    const evidence = screen.getAllByLabelText('Kanıt');
    expect(evidence).toHaveLength(1);
    expect(evidence[0]).toHaveTextContent('SECURE_SSL_REDIRECT = False');
  });

  test('tarama yapılmadıysa örnek bulgu gösterilmez', async () => {
    renderAt('/analyses/4/findings');
    expect(await screen.findByText('Güvenlik taraması henüz yapılmadı')).toBeInTheDocument();
    expect(screen.queryByText(/OWASP A0/)).not.toBeInTheDocument();
  });

  test("rapor sekmesi gerçek analizde gerçek rapor API'sini kullanır; örnek (DEMO) rapor üretmez", async () => {
    renderAt('/analyses/4/report');
    expect(await screen.findByText('Bu analiz için henüz rapor oluşturulmadı')).toBeInTheDocument();
    expect(calls('/api/analysis-runs/4/reports/')).toHaveLength(1);
    expect(screen.queryByText(/DEMO/)).not.toBeInTheDocument();
  });
});

describe('durum yoklaması (polling)', () => {
  test('aktif analiz yoklanır, GENERATED olunca durur ve testler yeniden alınır', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    patchRun(4, { status: 'GENERATING', generated_test_count: 0 });
    renderAt('/analyses/4/summary');
    await screen.findByText(/Analiz arka planda sürüyor/);
    const detailCalls = () => calls('/api/analysis-runs/4/').filter(([u]) => String(u).endsWith('/api/analysis-runs/4/')).length;
    const before = detailCalls();
    seedTests(4, tests());
    patchRun(4, { status: 'GENERATED', generated_test_count: 3 });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(RUN_POLL_INTERVAL_MS + 50);
    });
    await screen.findByText(/gerçek sandbox yürütmesi henüz yapılmadı/);
    expect(detailCalls()).toBe(before + 1);
    await waitFor(() => expect(calls('/api/generated-tests/?analysis_run=4').length).toBeGreaterThanOrEqual(2));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(RUN_POLL_INTERVAL_MS * 3);
    });
    expect(detailCalls()).toBe(before + 1); // uç durumda yoklama durdu
  });

  test('geçici bağlantı hatasında önceki veri korunur ve "güncel değil" uyarısı çıkar', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    patchRun(4, { status: 'ANALYZING' });
    renderAt('/analyses/4/summary');
    await screen.findByRole('heading', { name: 'Analiz #4' });
    vi.mocked(fetch).mockImplementation(() => Promise.reject(new TypeError('Failed to fetch')));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(RUN_POLL_INTERVAL_MS * 4);
    });
    expect(await screen.findByText(/son başarılı yüklemeye aittir/)).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Analiz #4' })).toBeInTheDocument();
    vi.mocked(fetch).mockImplementation(fakeFetch);
  });

  test('sayfa ayrılınca (unmount) yoklama durur', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    patchRun(4, { status: 'GENERATING' });
    const { unmount } = renderAt('/analyses/4/summary');
    await screen.findByRole('heading', { name: 'Analiz #4' });
    unmount();
    const after = calls('/api/analysis-runs/4/').length;
    await act(async () => {
      await vi.advanceTimersByTimeAsync(RUN_POLL_INTERVAL_MS * 3);
    });
    expect(calls('/api/analysis-runs/4/').length).toBe(after);
  });

  test('sayfa yenileme (yeniden mount) yeni analiz oluşturmaz; kalıcı kayıt yeniden okunur', async () => {
    seedTests(4, tests());
    const first = renderAt('/analyses/4/tests');
    await screen.findByRole('region', { name: 'Otomatik Pytest üretimi' });
    first.unmount();
    renderAt('/analyses/4/tests');
    await screen.findByRole('region', { name: 'Otomatik Pytest üretimi' });
    expect(vi.mocked(fetch).mock.calls.filter(([, i]) => (i?.method ?? 'GET') === 'POST')).toHaveLength(0);
    expect(calls('/api/generated-tests/?analysis_run=4')).toHaveLength(2);
  });

  test('aynı önbellekte farklı analizlerin AST sonuçları birbirine karışmaz', async () => {
    seedAst(4, FIVE_METHOD_AST);
    const a = renderAt('/analyses/4/endpoints');
    await screen.findByText('6 / 6 işlem gösteriliyor');
    a.unmount();
    renderAt('/analyses/5/endpoints', a.client); // aynı QueryClient: önceki analizin verisi yer tutucu olmamalı
    expect(await screen.findByText('Kaynak kod analizi henüz tamamlanmadı')).toBeInTheDocument();
    expect(screen.queryByText('6 / 6 işlem gösteriliyor')).not.toBeInTheDocument();
  });

  test('başkasına ait/olmayan analiz 404: varlık sızdırılmadan "bulunamadı"', async () => {
    renderAt('/analyses/12345/endpoints');
    expect(await screen.findByText('Analiz bulunamadı')).toBeInTheDocument();
    expect(calls('/ast/')).toHaveLength(0);
  });
});
