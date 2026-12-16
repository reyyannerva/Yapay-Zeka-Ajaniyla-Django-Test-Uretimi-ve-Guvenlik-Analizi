// PDQ-REPORT: kullanıcının tüm analizlerindeki raporlar ("Raporlar" kenar çubuğu öğesi).
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';

import { ErrorState } from '../../components/ui/ErrorState';
import { Spinner } from '../../components/ui/Spinner';
import { errorMessage } from '../../lib/api/errors';
import { listReports } from '../../lib/api/reports';
import { queryKeys } from '../../lib/queryKeys';
import { ReportList } from './ReportList';

export function ReportsPage() {
  const reports = useQuery({ queryKey: queryKeys.reports.list(), queryFn: ({ signal }) => listReports(signal) });
  return (
    <section aria-labelledby="reports-title" className="flex flex-col gap-4">
      <header className="flex flex-col gap-1">
        <h1 id="reports-title" className="font-display text-2xl font-semibold text-fg">
          Raporlar
        </h1>
        <p className="text-sm text-muted">
          Analizlerinizden oluşturduğunuz PDF ve JSON raporları. Yeni rapor, analizin “Rapor” sekmesinden oluşturulur.
        </p>
      </header>
      {reports.isLoading ? (
        <Spinner label="Raporlar yükleniyor" />
      ) : reports.isError ? (
        <ErrorState title="Raporlar alınamadı" description={errorMessage(reports.error)} />
      ) : (
        <ReportList
          reports={reports.data ?? []}
          showRun
          emptyTitle="Henüz rapor oluşturmadınız"
          emptyDescription="Tamamlanmış bir analizin “Rapor” sekmesinden bölümleri seçerek PDF veya JSON rapor oluşturabilirsiniz."
        />
      )}
      <p className="text-sm">
        <Link to="/analyses" className="font-medium text-accent hover:underline">
          Analizlere git
        </Link>
      </p>
    </section>
  );
}
