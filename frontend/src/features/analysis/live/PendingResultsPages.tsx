import { Link } from 'react-router-dom';

import { Card } from '../../../components/ui/Card';
import { EmptyState } from '../../../components/ui/EmptyState';
import { ErrorState } from '../../../components/ui/ErrorState';
import { MetricCard } from '../../../components/ui/MetricCard';
import { Spinner } from '../../../components/ui/Spinner';
import { FindingBadge, TestStatusBadge } from '../../../components/ui/StatusBadge';
import { TEST_STATUS_META } from '../../../lib/analysis-status';
import { errorMessage } from '../../../lib/api/errors';
import type { TestExecutionStatus } from '../../../types';
import { useAnalysisContext, useRunExecutions, useRunFindings } from '../useAnalysisData';

const EXECUTION_STATUSES: readonly TestExecutionStatus[] = [
  'PASS', 'FAIL', 'ERROR', 'TIMEOUT', 'SKIPPED', 'NOT_RUN', 'RUNNING', 'PENDING',
];

const TOOL_LABELS: Record<string, string> = {
  bandit: 'Bandit', django_checklist: 'Django checklist', ast_access: 'AST erişim analizi',
  check_deploy: 'manage.py check --deploy', behavioural: 'Davranışsal (yürütme) analiz',
};

/** Yürütme yapılmadı/yapılamıyor: sahte PASS/FAIL, süre veya ETA üretilmez. */
function ExecutionNotRun({ generated, message }: { generated: number; message?: string | null }) {
  return (
    <EmptyState
      title="Testler henüz çalıştırılmadı"
      description={`${generated > 0 ? `${generated} test üretildi ve statik olarak doğrulandı. ` : ''}${
        message ?? 'Bu analiz için sandbox yürütmesi başlatılmadı.'
      } Bu nedenle PASS/FAIL sonucu, yürütme süresi veya tahmini kalan süre gösterilmez.`}
      action={
        <Link to="../tests" relative="path" className="text-sm font-medium text-accent hover:underline">
          Üretilen testleri görüntüle
        </Link>
      }
    />
  );
}

function formatEta(seconds: number | null): string {
  if (seconds === null) return 'Hesaplanamıyor';
  if (seconds < 60) return `~${seconds} sn`;
  return `~${Math.round(seconds / 60)} dk`;
}

/** Gerçek test yürütme sonuçları (H7-02): yalnızca backend'in sandbox'ta kaydettiği satırlar gösterilir. */
export function ExecutionResultsLivePage() {
  const { run } = useAnalysisContext();
  const rows = useRunExecutions(run);
  const execution = run.execution ?? null;
  if (rows.isLoading) return <Spinner label="Sonuçlar yükleniyor" />;
  if (!rows.data) return <ErrorState title="Sonuçlar alınamadı" description={errorMessage(rows.error)} />;
  if (rows.data.length === 0) return <ExecutionNotRun generated={run.generated_test_count} message={execution?.message} />;
  // H7-05 (#56): özet sayılar, başlıktaki ilerleme ile AYNI analiz anlık görüntüsünden (run.execution.counts)
  // alınır; satır listesi ayrı sorgudan geldiği için kısa süre daha yeni olabilir. Anlık görüntü yoksa liste kullanılır.
  const snapshot = execution?.counts ?? null;
  const counts: Partial<Record<TestExecutionStatus, number>> = {};
  if (snapshot) {
    for (const [k, v] of Object.entries(snapshot)) counts[k as TestExecutionStatus] = v ?? 0;
  } else {
    for (const r of rows.data) counts[r.status] = (counts[r.status] ?? 0) + 1;
  }
  const total = Object.values(counts).reduce((s, v) => s + (v ?? 0), 0);
  const done = total - (counts.PENDING ?? 0) - (counts.RUNNING ?? 0);
  const live = run.status === 'EXECUTING';
  return (
    <section aria-label="Test sonuçları" className="flex flex-col gap-4">
      {execution?.message ? (
        <p role="alert" className="rounded-md border border-error bg-error-bg px-3 py-2 text-sm text-error">
          {execution.message}
        </p>
      ) : null}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <MetricCard label="Sonuçlanan test" value={`${done} / ${total}`} />
        {live ? <MetricCard label="Tahmini kalan süre" value={formatEta(execution?.eta_seconds ?? null)} /> : null}
        {EXECUTION_STATUSES.filter((s) => counts[s]).map((s) => (
          <MetricCard key={s} label={TEST_STATUS_META[s].label} value={counts[s] ?? 0} />
        ))}
      </div>
      <Card className="flex flex-col gap-2">
        <ul className="flex flex-col gap-2 text-sm">
          {rows.data.map((r) => (
            <li key={r.id} className="flex flex-col gap-1">
              <div className="flex flex-wrap items-center gap-2">
                <TestStatusBadge status={r.status} />
                <code className="break-all font-mono text-xs">{r.test_module}::{r.test_name}</code>
                {r.duration_ms !== null ? <span className="text-xs text-muted">{r.duration_ms} ms</span> : null}
                {r.error_type ? <span className="text-xs text-muted">{r.error_type}{r.error_origin ? ` · ${r.error_origin}` : ''}</span> : null}
              </div>
              {r.skip_reason ? <p className="text-xs text-muted">Atlama nedeni: {r.skip_reason}</p> : null}
              {r.error_summary ? <p className="break-all font-mono text-xs text-muted">{r.error_summary}</p> : null}
            </li>
          ))}
        </ul>
      </Card>
    </section>
  );
}

/** Güvenlik bulguları (H7-02): araç hatası "bulgu yok" olarak gösterilmez. */
export function FindingsLivePage() {
  const { run } = useAnalysisContext();
  const findings = useRunFindings(run);
  const tools = Object.entries(run.security?.tools ?? {});
  if (findings.isLoading) return <Spinner label="Bulgular yükleniyor" />;
  if (!findings.data) return <ErrorState title="Bulgular alınamadı" description={errorMessage(findings.error)} />;
  const failedTools = tools.filter(([, t]) => t.status !== 'OK');
  return (
    <section aria-label="Güvenlik bulguları" className="flex flex-col gap-4">
      {tools.length > 0 ? (
        <Card className="flex flex-col gap-1">
          <h2 className="text-sm font-semibold">Araç durumları</h2>
          <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs">
            {tools.map(([name, t]) => (
              <li key={name}>
                {TOOL_LABELS[name] ?? name}: <strong>{t.status === 'OK' ? 'Tamamlandı' : t.status}</strong>
              </li>
            ))}
          </ul>
          {failedTools.length > 0 ? (
            <p role="alert" className="text-xs text-error">
              Bazı araçlar çalışamadı; bu araçlar için “bulgu yok” sonucu çıkarılamaz.
            </p>
          ) : null}
        </Card>
      ) : null}
      {findings.data.length === 0 ? (
        <EmptyState
          title={tools.length ? 'Kayıtlı bulgu yok' : 'Güvenlik taraması henüz yapılmadı'}
          description={tools.length
            ? 'Başarıyla çalışan araçlar bu analiz için bulgu kaydetmedi.'
            : 'Statik tarama analiz aşamasında, davranışsal bulgular sandbox yürütmesinden sonra üretilir.'}
        />
      ) : (
        <>
        <h2 className="sr-only">Bulgu listesi</h2>
        <ul className="flex flex-col gap-3">
          {findings.data.map((f) => (
            <li key={f.id}>
              <Card className="flex flex-col gap-1 text-sm">
                <div className="flex flex-wrap items-center gap-2">
                  <FindingBadge classification={f.classification} severity={f.severity} />
                  <span className="text-xs text-muted">
                    Güven: {f.confidence ?? 'bilinmiyor'} · OWASP API 2023: {f.owasp_category ?? 'eşleşme yok'} · Kaynak: {f.sources.join(', ')}
                  </span>
                </div>
                <h3 className="font-medium">{f.title}</h3>
                {f.description ? <p className="text-muted">{f.description}</p> : null}
                {f.file_path ? (
                  <code className="font-mono text-xs">{f.file_path}{f.line_number ? `:${f.line_number}` : ''}</code>
                ) : null}
                {f.evidence_excerpt ? (
                  <pre tabIndex={0} aria-label="Kanıt" className="overflow-x-auto whitespace-pre-wrap font-mono text-xs focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent">
                    {f.evidence_excerpt}
                  </pre>
                ) : null}
                {f.recommendation ? <p className="text-xs"><strong>Öneri:</strong> {f.recommendation}</p> : null}
              </Card>
            </li>
          ))}
        </ul>
        </>
      )}
    </section>
  );
}

export function ReportLivePage() {
  return (
    <EmptyState
      title="Rapor henüz oluşturulamıyor"
      description="Rapor; gerçek yürütme sonuçları ve güvenlik bulgularıyla birlikte üretilecektir (H7-02 sonrası). Şu an mevcut gerçek veriler Özet, Kaynak kod analizi ve Üretilen testler sekmelerindedir."
    />
  );
}
