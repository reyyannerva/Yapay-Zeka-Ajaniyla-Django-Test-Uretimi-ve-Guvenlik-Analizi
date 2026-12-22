import { describe, expect, test } from 'vitest';

import { mockAnalysisRuns } from '../../../lib/api/mock';
import { FIVE_METHOD_AST, op, tests } from '../../../test/h7-fixtures';
import type { AnalysisRunDetail } from '../../../types';
import { shouldRetryPoll } from '../useAnalysisData';
import {
  authenticationLabel,
  executionTally,
  filterOperations,
  isActive,
  methodCounts,
  objectLevelLabel,
  permissionLabel,
  pipelineStages,
  runErrorHint,
  supportLabel,
  tallyTests,
  uncertaintyLabel,
  viewTypeLabel,
} from './liveModel';

const run = (patch: Partial<AnalysisRunDetail>): AnalysisRunDetail => ({ ...mockAnalysisRuns[0]!, ...patch });

describe('liveModel', () => {
  test('metot dağılımı gerçek satırlardan; boş metot 0', () => {
    expect(methodCounts(FIVE_METHOD_AST.operations, (o) => o.http_method)).toEqual({ GET: 2, POST: 1, PUT: 1, PATCH: 1, DELETE: 1 });
    expect(methodCounts([], (o: { m: null }) => o.m)).toEqual({ GET: 0, POST: 0, PUT: 0, PATCH: 0, DELETE: 0 });
  });

  test('izin: null → Bilinmiyor, [] → İzin sınıfı yok, liste → adlar', () => {
    expect(permissionLabel(op('GET', '/x/', { authorization: { ...op('GET', '/').authorization, permission_classes: null } }))).toBe('Bilinmiyor');
    expect(permissionLabel(op('GET', '/x/', { authorization: { ...op('GET', '/').authorization, permission_classes: [] } }))).toBe('İzin sınıfı yok');
    expect(permissionLabel(op('GET', '/x/'))).toBe('IsAuthenticated');
  });

  test('kimlik doğrulama ve yetkilendirme ayrı yorumlanır', () => {
    const o = op('GET', '/x/', { authentication: { ...op('GET', '/').authentication, classes: null } });
    expect(authenticationLabel(o)).toBe('Bilinmiyor');
    expect(permissionLabel(o)).toBe('IsAuthenticated');
    expect(objectLevelLabel(op('GET', '/x/'))).toBe('Nesne düzeyi kontrol yok');
    expect(objectLevelLabel(op('GET', '/x/', { authorization: { ...op('GET', '/').authorization, object_level: 'unknown' } }))).toBe('Bilinmiyor');
  });

  test('view türü ve test üretim kapsamı', () => {
    expect(viewTypeLabel(op('GET', '/x/', { view: { ...op('GET', '/').view, type: 'function' } }))).toBe('Fonksiyon (FBV)');
    expect(viewTypeLabel(op('GET', '/x/', { view: { ...op('GET', '/').view, type: null } }))).toBe('Bilinmiyor');
    expect(supportLabel(op('GET', '/x/', { is_supported: null }))).toBe('Bilinmiyor');
    expect(supportLabel(op('GET', '/x/', { is_supported: false, unsupported_reason: 'DYNAMIC_ROUTE' }))).toBe('Kapsam dışı · Dinamik rota');
  });

  test('filtre: metot + arama + belirsizlik birlikte', () => {
    const rows = FIVE_METHOD_AST.operations;
    expect(filterOperations(rows, { methods: ['PUT', 'DELETE'], query: '', uncertainOnly: false })).toHaveLength(2);
    expect(filterOperations(rows, { methods: [], query: 'INSECURE', uncertainOnly: false })).toHaveLength(1);
    expect(filterOperations(rows, { methods: [], query: '', uncertainOnly: true })).toHaveLength(1);
  });

  test('doğrulama sayımı yürütmeden ayrıdır', () => {
    expect(tallyTests(tests())).toEqual({ total: 3, valid: 2, invalid: 1, pending: 0, repaired: 1, executed: 0 });
    expect(executionTally(tests())).toEqual({ executed: 0, byStatus: {} });
  });

  test('aşamalar: GENERATED yürütme "not_available"; COMPLETED yürütme "done"', () => {
    const generated = pipelineStages(run({ status: 'GENERATED', generated_test_count: 3 }), tests());
    expect(generated.map((s) => s.state)).toEqual(['done', 'done', 'not_available']);
    const completed = pipelineStages(
      run({ status: 'COMPLETED', generated_test_count: 3, progress: { ...mockAnalysisRuns[0]!.progress, total: 3, completed: 3, percent: 100 } }),
      tests(),
    );
    expect(completed[2]!.state).toBe('done');
    expect(completed[2]!.detail).toBe('3 / 3 test yürütüldü.');
  });

  test('H8-02: yürütme kaydı yokken metin duruma göre doğrudur; "motor bağlandığında" gibi eski ifade yok', () => {
    const empty = { ...mockAnalysisRuns[0]!.progress, total: 0, completed: 0, by_status: {}, percent: null };
    const exec = (state: string) => ({ attempt: null, state, phase: null, eligible: null, collected: null, outcome: null,
      queued_at: null, started_at: null, finished_at: null, counts: null, percent: null, eta_seconds: null, isolation: null });
    const failed = pipelineStages(run({ status: 'FAILED', error_code: 'AST_NO_ENDPOINTS', generated_test_count: 0, progress: empty }), []);
    expect(failed[2]!.state).toBe('skipped');
    expect(failed[2]!.detail).toBe('Analiz yürütme aşamasına gelmeden sonlandı; testler çalıştırılmadı.');
    const cancelled = pipelineStages(run({ status: 'CANCELLED', generated_test_count: 0, progress: empty }), []);
    expect(cancelled[2]!.detail).toBe('Analiz iptal edildi; testler çalıştırılmadı.');
    const disabled = pipelineStages(run({ status: 'GENERATED', generated_test_count: 3, progress: empty, execution: exec('UNAVAILABLE') }), tests());
    expect(disabled[2]!.state).toBe('not_available');
    expect(disabled[2]!.detail).toMatch(/^Testler henüz çalıştırılmadı: sunucuda test yürütme sandbox'ı kapalı/);
    const pending = pipelineStages(run({ status: 'GENERATING', generated_test_count: 0, progress: empty }), []);
    expect(pending[2]!.detail).toMatch(/^Testler henüz çalıştırılmadı; üretim ve doğrulama bitince izole sandbox'ta çalıştırılır/);
    for (const st of [failed, cancelled, disabled, pending]) expect(st[2]!.detail).not.toMatch(/bağlandığında|H7-02/);
  });

  test('aşamalar: çalışma alanı hatasında (NOT_RUN) yürütme "Tamamlandı" ve "yürütüldü" gösterilmez', () => {
    // Regresyon: WORKSPACE_ERROR'da 17 test NOT_RUN işaretlenir; progress.completed NOT_RUN'ı da sayar.
    const failed = pipelineStages(
      run({
        status: 'FAILED', error_code: 'WORKSPACE_ERROR', generated_test_count: 17,
        progress: { ...mockAnalysisRuns[0]!.progress, total: 17, completed: 17, by_status: { NOT_RUN: 17 }, percent: 100 },
      }),
      tests(),
    );
    expect(failed[2]!.state).toBe('failed');
    expect(failed[2]!.detail).not.toMatch(/yürütüldü/);
    expect(failed[2]!.detail).toBe('Yürütme tamamlanamadı · 17 test çalıştırılmadı.');
  });

  test('aşamalar: kısmi yürütmeden sonra başarısızlıkta yalnızca gerçekten yürütülenler sayılır', () => {
    const failed = pipelineStages(
      run({
        status: 'FAILED', error_code: 'EXECUTION_TIMEOUT', generated_test_count: 5,
        progress: { ...mockAnalysisRuns[0]!.progress, total: 5, completed: 5, by_status: { PASS: 2, TIMEOUT: 1, NOT_RUN: 2 }, percent: 100 },
      }),
      tests(),
    );
    expect(failed[2]!.state).toBe('failed');
    expect(failed[2]!.detail).toBe('Yürütme tamamlanamadı · 3 / 5 test yürütüldü · 2 test çalıştırılmadı.');
  });

  test('aşamalar: tamamlanan analizde çalıştırılmayan testler "yürütüldü" sayılmaz', () => {
    const completed = pipelineStages(
      run({
        status: 'COMPLETED', generated_test_count: 4,
        progress: { ...mockAnalysisRuns[0]!.progress, total: 4, completed: 4, by_status: { PASS: 3, NOT_RUN: 1 }, percent: 100 },
      }),
      tests(),
    );
    expect(completed[2]!.state).toBe('done');
    expect(completed[2]!.detail).toBe('3 / 4 test yürütüldü · 1 test çalıştırılmadı.');
  });

  test('aşamalar: kuyrukta üretim bekliyor; testsiz başarısızlıkta doğrulama atlandı', () => {
    expect(pipelineStages(run({ status: 'QUEUED' }), undefined)[0]!.state).toBe('waiting');
    expect(pipelineStages(run({ status: 'ANALYZING' }), undefined)[0]!.state).toBe('active');
    const failed = pipelineStages(run({ status: 'FAILED', generated_test_count: 0 }), []);
    // H8-02: yürütmeye gelmeden biten analizde yürütme "Henüz yok" (gelecekmiş gibi) değil "Atlandı" gösterilir.
    expect(failed.map((s) => s.state)).toEqual(['failed', 'skipped', 'skipped']);
  });

  test('aktif durumlar ve hata önerileri', () => {
    expect(isActive('GENERATING')).toBe(true);
    expect(isActive('GENERATED')).toBe(false);
    expect(runErrorHint('REFERENCE_MISSING')).toMatch(/referans/);
    expect(runErrorHint('BILINMEYEN')).toBeNull();
  });

  test('yoklama yalnızca geçici hatalarda ve sınırlı sayıda yeniden dener', () => {
    expect(shouldRetryPoll(0, { status: 0, body: {} })).toBe(true);
    expect(shouldRetryPoll(1, { status: 503, body: {} })).toBe(true);
    expect(shouldRetryPoll(2, { status: 503, body: {} })).toBe(false);
    for (const status of [401, 403, 404, 409, 429]) expect(shouldRetryPoll(0, { status, body: {} })).toBe(false);
    expect(shouldRetryPoll(0, new Error('x'))).toBe(false);
  });
});

describe('uncertaintyLabel', () => {
  test('AST motorunun ürettiği kodlar Türkçe gösterilir; bilinmeyen kod olduğu gibi kalır (uydurulmaz)', () => {
    expect(uncertaintyLabel('FRAMEWORK_GENERATED_ROOT')).toBe('Çerçevenin ürettiği kök uç nokta');
    expect(uncertaintyLabel('NO_STATIC_ACCESS_CONTROL')).toBe('Statik erişim denetimi bulunamadı');
    expect(uncertaintyLabel('YENI_KOD')).toBe('YENI_KOD');
  });
});
