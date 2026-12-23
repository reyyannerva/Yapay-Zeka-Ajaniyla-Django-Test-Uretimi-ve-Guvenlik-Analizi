import { useMemo, useState } from 'react';

import { Card } from '../../../components/ui/Card';
import { CodeBlock } from '../../../components/ui/CodeBlock';
import { EmptyState } from '../../../components/ui/EmptyState';
import { ErrorState } from '../../../components/ui/ErrorState';
import { HttpMethodBadge } from '../../../components/ui/HttpMethodBadge';
import { Spinner } from '../../../components/ui/Spinner';
import { Badge, TestStatusBadge } from '../../../components/ui/StatusBadge';
import { ToggleButton } from '../../../components/ui/ToggleButton';
import { METHOD_LABEL, PROVIDER_LABEL, TEST_METHOD_LABEL, VALIDATION_META } from '../../../lib/analysis-labels';
import { errorMessage } from '../../../lib/api/errors';
import type { AnalysisRunDetail, ApiGeneratedTest, ApiGeneratedTestDetail, HttpMethod } from '../../../types';
import { useAnalysisContext, useGeneratedTestDetail, useRunTests } from '../useAnalysisData';
import { HTTP_METHODS, isActive, methodCounts, runErrorHint } from './liveModel';
import { StaleNotice } from './StaleNotice';

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="text-sm text-fg">{children}</dd>
    </div>
  );
}

const OUTCOME_LABEL: Record<string, string> = {
  VALID: 'Geçerli',
  REPAIRED: 'Düzeltildi, sonra geçerli',
  INVALID: 'Geçersiz',
  UNVERIFIABLE: 'Doğrulanamadı',
};

const ALIGNMENT_LABEL: Record<string, string> = {
  certain: 'Referansla tutarlı',
  partial: 'Kısmen doğrulanabildi',
  mismatch: 'Referansla çelişiyor',
  not_applicable: 'Uygulanamaz',
};

interface ValidationMeta {
  outcome?: string;
  execution_ready?: boolean;
  first_pass_outcome?: string | null;
  repair_applied?: boolean;
  reference_alignment?: { status_consistency?: string } | null;
  issues?: { type?: string; message?: string }[];
}

function validationMeta(test: ApiGeneratedTestDetail): ValidationMeta {
  const v = test.generation_metadata.validation;
  return v && typeof v === 'object' ? (v as ValidationMeta) : {};
}

function issueText(issue: unknown): string {
  if (typeof issue === 'string') return issue;
  if (issue && typeof issue === 'object') {
    const i = issue as { type?: unknown; message?: unknown };
    return [i.type, i.message].filter((x) => typeof x === 'string').join(': ');
  }
  return '';
}

/** Model bilgisi testin kendi üretim motoruna göre: kural tabanlı testte model gösterilmez. */
function ModelLine({ test, run }: { test: ApiGeneratedTest; run: AnalysisRunDetail }) {
  if (test.generation_method === 'RULE_BASED') {
    return <span className="text-muted">Kural tabanlı: dil modeli kullanılmadı.</span>;
  }
  const g = run.generation;
  if (!g?.provider_used || !g.model_used) return <span className="text-muted">Bilinmiyor</span>;
  return (
    <span>
      {PROVIDER_LABEL[g.provider_used]} · <code className="break-all font-mono text-xs">{g.model_used}</code>
    </span>
  );
}

function TestDetailPanel({ test, run }: { test: ApiGeneratedTest; run: AnalysisRunDetail }) {
  const detail = useGeneratedTestDetail(test.id);
  const validation = VALIDATION_META[test.validation_status];
  return (
    <Card className="flex min-w-0 flex-col gap-4" role="region" aria-label="Test ayrıntısı">
      <div className="flex flex-col gap-2">
        <h2 className="break-all font-mono text-sm font-semibold text-fg">{test.test_name}</h2>
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="muted">{TEST_METHOD_LABEL[test.generation_method]}</Badge>
          <Badge tone={validation.tone}>{validation.label}</Badge>
          {test.latest_execution_status ? (
            <TestStatusBadge status={test.latest_execution_status} />
          ) : (
            <Badge tone="muted">Çalıştırılmadı</Badge>
          )}
          {test.is_security_test ? <Badge tone="muted">Güvenlik testi</Badge> : null}
        </div>
      </div>
      <dl className="grid gap-3 sm:grid-cols-2">
        <Fact label="Hedef">
          {test.http_method ? <HttpMethodBadge method={test.http_method} /> : <span className="text-muted">Bilinmiyor</span>}
        </Fact>
        <Fact label="Rol / beklenen HTTP durumu">{`${test.role || '—'} · ${test.expected_status ?? '—'}`}</Fact>
        <Fact label="Senaryo / referans kural">
          {test.requirement_code ? <code className="break-all font-mono text-xs">{test.requirement_code}</code> : '—'}
        </Fact>
        <Fact label="Düzeltme denemesi">{test.repair_count === 0 ? 'Yapılmadı' : `${test.repair_count}`}</Fact>
        <Fact label="Sağlayıcı / model">
          <ModelLine test={test} run={run} />
        </Fact>
        <Fact label="Modül">
          <code className="break-all font-mono text-xs">{test.test_module}</code>
        </Fact>
      </dl>

      {detail.isLoading ? <Spinner label="Test kodu yükleniyor" /> : null}
      {detail.isError && !detail.data ? (
        <ErrorState title="Test ayrıntısı alınamadı" description={errorMessage(detail.error)} />
      ) : null}
      {detail.data ? <TestDetailBody test={detail.data} /> : null}
    </Card>
  );
}

function TestDetailBody({ test }: { test: ApiGeneratedTestDetail }) {
  const meta = validationMeta(test);
  const errors = test.validation_errors.map(issueText).filter(Boolean);
  const repaired = test.repair_count > 0 && test.original_source_code !== '';
  return (
    <>
      <dl className="grid gap-3 sm:grid-cols-2">
        <Fact label="Teknik doğrulama sonucu">{meta.outcome ? OUTCOME_LABEL[meta.outcome] ?? meta.outcome : 'Bilinmiyor'}</Fact>
        <Fact label="Referans uyumu">
          {meta.reference_alignment?.status_consistency
            ? ALIGNMENT_LABEL[meta.reference_alignment.status_consistency] ?? meta.reference_alignment.status_consistency
            : 'Bilinmiyor'}
        </Fact>
        <Fact label="Yürütmeye hazır">
          {meta.execution_ready === undefined
            ? 'Bilinmiyor'
            : !meta.execution_ready
              ? 'Hayır'
              : test.executions.length > 0
                ? 'Evet (yürütüldü; denemeler aşağıda)'
                : 'Evet (henüz çalıştırılmadı)'}
        </Fact>
        <Fact label="İlk geçiş">{meta.first_pass_outcome ? OUTCOME_LABEL[meta.first_pass_outcome] ?? meta.first_pass_outcome : '—'}</Fact>
      </dl>
      {errors.length > 0 ? (
        <ul className="flex flex-col gap-1 rounded-md border border-error bg-error-bg p-3 text-xs text-fg" aria-label="Doğrulama hataları">
          {errors.map((e, i) => (
            <li key={i} className="break-words font-mono">
              {e}
            </li>
          ))}
        </ul>
      ) : null}
      <p className="text-xs text-muted">
        Sözdizimi, politika ve referans uyumu statik kontrollerdir; testin çalıştırıldığını veya geçtiğini göstermez.
      </p>
      <div className="flex flex-col gap-2">
        <h3 className="text-sm font-semibold text-fg">{repaired ? 'Nihai (düzeltilmiş) Pytest kodu' : 'Pytest kodu'}</h3>
        <CodeBlock code={test.source_code} label={`${test.test_name} Pytest kodu`} copyable />
      </div>
      {repaired ? (
        <div className="flex flex-col gap-2">
          <h3 className="text-sm font-semibold text-fg">İlk üretim kodu (düzeltme öncesi)</h3>
          <CodeBlock code={test.original_source_code} label={`${test.test_name} ilk üretim kodu`} />
        </div>
      ) : null}
      {test.executions.length > 0 ? (
        <div className="flex flex-col gap-2">
          <h3 className="text-sm font-semibold text-fg">Yürütme denemeleri</h3>
          <ul className="flex flex-col gap-1 text-sm">
            {test.executions.map((ex) => (
              <li key={ex.id} className="flex flex-wrap items-center gap-2">
                <span className="text-muted">{`#${ex.attempt_number}`}</span>
                <TestStatusBadge status={ex.status} />
                {ex.duration_ms !== null ? <span className="text-xs text-muted">{`${ex.duration_ms} ms`}</span> : null}
                {ex.error_summary ? <span className="break-words text-xs text-muted">{ex.error_summary}</span> : null}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </>
  );
}

type EngineFilter = 'ALL' | 'RULE_BASED' | 'LLM';

/** Gerçek üretilen testler (H6-03 → H7-01 / #52). */
export function GeneratedTestsLivePage() {
  const { run } = useAnalysisContext();
  const tests = useRunTests(run);
  const [engine, setEngine] = useState<EngineFilter>('ALL');
  const [methods, setMethods] = useState<HttpMethod[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);

  const rows = useMemo(() => tests.data ?? [], [tests.data]);
  const counts = useMemo(() => methodCounts(rows, (t) => t.http_method), [rows]);
  const visible = useMemo(
    () =>
      rows.filter(
        (t) =>
          (engine === 'ALL' || t.generation_method === engine) &&
          (methods.length === 0 || (t.http_method !== null && methods.includes(t.http_method))),
      ),
    [rows, engine, methods],
  );

  if (tests.isLoading) return <Spinner label="Testler yükleniyor" />;
  if (!tests.data) return <ErrorState title="Üretilen testler alınamadı" description={errorMessage(tests.error)} />;
  if (rows.length === 0) {
    if (isActive(run.status)) {
      return <EmptyState title="Test üretimi sürüyor" description="Üretilen testler bu aşama bitince burada listelenir. Sayfa durumu otomatik izler." />;
    }
    const hint = runErrorHint(run.error_code);
    return (
      <EmptyState
        title="Test üretilmedi"
        description={run.status === 'FAILED' ? `${run.error_message || 'Analiz başarısız oldu.'}${hint ? ` ${hint}` : ''}` : 'Bu analizde test üretilmedi.'}
      />
    );
  }

  const selected = visible.find((t) => t.id === selectedId) ?? visible[0];
  const ruleCount = rows.filter((t) => t.generation_method === 'RULE_BASED').length;
  const invalid = rows.filter((t) => t.validation_status === 'INVALID_SYNTAX' || t.validation_status === 'REJECTED_POLICY').length;
  const toggle = (m: HttpMethod) => setMethods((ms) => (ms.includes(m) ? ms.filter((x) => x !== m) : [...ms, m]));

  return (
    <section aria-label="Otomatik Pytest üretimi" className="flex flex-col gap-4">
      {tests.isError ? <StaleNotice /> : null}
      <div className="flex flex-wrap items-center gap-x-6 gap-y-2 text-sm text-muted">
        <span>{`Seçilen yöntem: ${METHOD_LABEL[run.method]}`}</span>
        {run.generation?.method_used ? <span>{`Kullanılan yöntem: ${METHOD_LABEL[run.generation.method_used]}`}</span> : null}
        <span>{`${rows.length} test · ${ruleCount} kural tabanlı · ${rows.length - ruleCount} LLM`}</span>
        <span>{`${invalid} test doğrulamadan geçmedi`}</span>
      </div>
      {run.generation?.fallback_applied ? (
        <p role="note" className="rounded-md border border-fail bg-fail-bg p-3 text-sm text-fg">
          {`${run.generation.llm_error_message || 'LLM sağlayıcısı kullanılamadı.'} Testler kural tabanlı yöntemle üretildi (fallback).`}
        </p>
      ) : null}
      <div className="flex flex-wrap gap-2" role="group" aria-label="Üretim motoru">
        {(['ALL', 'RULE_BASED', 'LLM'] as const).map((m) => (
          <ToggleButton key={m} pressed={engine === m} onClick={() => setEngine(m)}>
            {m === 'ALL' ? 'Tümü' : TEST_METHOD_LABEL[m]}
          </ToggleButton>
        ))}
      </div>
      <div className="flex flex-wrap gap-2" role="group" aria-label="HTTP metodu">
        {HTTP_METHODS.map((m) => (
          <ToggleButton key={m} pressed={methods.includes(m)} onClick={() => toggle(m)} className="font-mono">
            {m}
            <span className="font-sans font-normal text-muted">{counts[m]}</span>
          </ToggleButton>
        ))}
      </div>
      {visible.length === 0 ? (
        <EmptyState title="Filtrelerle eşleşen test yok" description="Filtreleri değiştirin." />
      ) : (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
          <ul className="flex min-w-0 flex-col gap-1 self-start rounded-lg border border-border bg-surface p-2" aria-label="Üretilen testler">
            {visible.map((t) => {
              const active = selected?.id === t.id;
              return (
                <li key={t.id}>
                  <button
                    type="button"
                    aria-current={active ? 'true' : undefined}
                    onClick={() => setSelectedId(t.id)}
                    className={`flex w-full flex-col gap-1 rounded-md px-3 py-2 text-left focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent ${
                      active ? 'bg-accent-soft' : 'hover:bg-surface-2'
                    }`}
                  >
                    <span className="break-all font-mono text-xs font-medium text-fg">{t.test_name}</span>
                    <span className="flex flex-wrap items-center gap-2 text-xs text-muted">
                      {t.http_method ? <HttpMethodBadge method={t.http_method} /> : null}
                      <span>{`${t.role || '—'} → ${t.expected_status ?? '—'}`}</span>
                      <span>{`· ${TEST_METHOD_LABEL[t.generation_method]}`}</span>
                      {t.repair_count > 0 ? <span>· düzeltildi</span> : null}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
          {selected ? <TestDetailPanel key={selected.id} test={selected} run={run} /> : null}
        </div>
      )}
    </section>
  );
}
