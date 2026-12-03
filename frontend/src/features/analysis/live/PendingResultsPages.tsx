import { Link } from 'react-router-dom';

import { Card } from '../../../components/ui/Card';
import { EmptyState } from '../../../components/ui/EmptyState';
import { ErrorState } from '../../../components/ui/ErrorState';
import { MetricCard } from '../../../components/ui/MetricCard';
import { Spinner } from '../../../components/ui/Spinner';
import { TestStatusBadge } from '../../../components/ui/StatusBadge';
import { errorMessage } from '../../../lib/api/errors';
import type { TestExecutionStatus } from '../../../types';
import { useAnalysisContext, useRunTests } from '../useAnalysisData';
import { executionTally } from './liveModel';

const EXECUTION_STATUSES: readonly TestExecutionStatus[] = ['PASS', 'FAIL', 'ERROR', 'TIMEOUT', 'RUNNING', 'PENDING'];

/** H7-02 bağlanmadan önce gösterilen dürüst durum: sahte PASS/FAIL, süre veya ETA üretilmez. */
function ExecutionNotConnected({ generated }: { generated: number }) {
  return (
    <EmptyState
      title="Testler henüz çalıştırılmadı"
      description={`${generated > 0 ? `${generated} test üretildi ve statik olarak doğrulandı, ancak ` : ''}gerçek sandbox yürütme motoru (H7-02) bu sürümde bağlı değil. Bu nedenle PASS/FAIL sonucu, yürütme süresi veya tahmini kalan süre gösterilmez.`}
      action={
        <Link to="../tests" relative="path" className="text-sm font-medium text-accent hover:underline">
          Üretilen testleri görüntüle
        </Link>
      }
    />
  );
}

/** Gerçek test yürütme sonuçları: yalnızca backend'de yürütme kaydı olan testler sayılır. */
export function ExecutionResultsLivePage() {
  const { run } = useAnalysisContext();
  const tests = useRunTests(run);
  if (tests.isLoading) return <Spinner label="Sonuçlar yükleniyor" />;
  if (!tests.data) return <ErrorState title="Sonuçlar alınamadı" description={errorMessage(tests.error)} />;
  const { executed, byStatus } = executionTally(tests.data);
  if (executed === 0) return <ExecutionNotConnected generated={tests.data.length} />;
  return (
    <section aria-label="Test sonuçları" className="flex flex-col gap-4">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <MetricCard label="Yürütülen test" value={`${executed} / ${tests.data.length}`} />
        {EXECUTION_STATUSES.filter((s) => byStatus[s]).map((s) => (
          <MetricCard key={s} label={s} value={byStatus[s] ?? 0} />
        ))}
      </div>
      <Card className="flex flex-col gap-2">
        <ul className="flex flex-col gap-1 text-sm">
          {tests.data.map((t) => (
            <li key={t.id} className="flex flex-wrap items-center gap-2">
              {t.latest_execution_status ? <TestStatusBadge status={t.latest_execution_status} /> : <span className="text-xs text-muted">Çalıştırılmadı</span>}
              <code className="break-all font-mono text-xs">{t.test_name}</code>
            </li>
          ))}
        </ul>
      </Card>
    </section>
  );
}

/** Güvenlik bulguları API'si H7-02 kapsamındadır; AST gözlemleri bulgu gibi gösterilmez. */
export function FindingsLivePage() {
  return (
    <EmptyState
      title="Güvenlik bulguları henüz bağlı değil"
      description="Doğrulanmış/olası/belirsiz güvenlik bulguları gerçek test yürütmesi ve güvenlik taramasıyla (H7-02) üretilecek. Bu sürümde backend bulgu kaydı sunmadığı için bulgu, önem seviyesi veya OWASP sınıfı gösterilmez. Kaynak koddan okunan yapılandırma gözlemleri (doğrulanmamış) ‘Kaynak kod analizi’ sekmesindedir."
      action={
        <Link to="../endpoints" relative="path" className="text-sm font-medium text-accent hover:underline">
          Kaynak kod analizine git
        </Link>
      }
    />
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
