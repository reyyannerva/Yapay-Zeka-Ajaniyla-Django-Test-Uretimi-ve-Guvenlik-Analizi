// PDQ-REPORT (İST-09): gerçek analiz için rapor oluşturma (bölüm + biçim seçimi) ve analizin önceki raporları.
// Rapor içeriği tamamen backend'de, kayıtlı gerçek verilerden üretilir; arayüz örnek içerik üretmez.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { Button } from '../../../components/ui/Button';
import { Card } from '../../../components/ui/Card';
import { EmptyState } from '../../../components/ui/EmptyState';
import { ErrorState } from '../../../components/ui/ErrorState';
import { Spinner } from '../../../components/ui/Spinner';
import { errorMessage } from '../../../lib/api/errors';
import { createReport, downloadReport, listRunReports } from '../../../lib/api/reports';
import { queryKeys } from '../../../lib/queryKeys';
import { REPORT_SECTIONS, canPrepareReport, toggleSection, validateSelection } from '../../../lib/report-sections';
import type { ApiReport, ReportFormat, ReportSection } from '../../../types';
import { ReportList, formatReportSize } from '../../reports/ReportList';
import { reportErrorMessage } from '../../reports/reportErrors';
import { useAnalysisContext } from '../useAnalysisData';

const DEFAULT_SECTIONS: ReportSection[] = ['ANALYSIS_SUMMARY', 'GENERATED_TESTS', 'EXECUTION_RESULTS', 'SECURITY_FINDINGS'];
/** Bağımsız etiketli değerlendirme verisi (F1 vb.) ürün analizinde yoktur; bölüm seçilemez (backend de reddeder). */
const HAS_EVALUATION = false;

export function ReportLivePage() {
  const { run } = useAnalysisContext();
  const queryClient = useQueryClient();
  const reports = useQuery({
    queryKey: queryKeys.reports.run(run.id),
    queryFn: ({ signal }) => listRunReports(run.id, signal),
  });
  const [sections, setSections] = useState<ReportSection[]>(DEFAULT_SECTIONS);
  const [format, setFormat] = useState<ReportFormat>('PDF');
  const [message, setMessage] = useState<string | null>(null);
  const [created, setCreated] = useState<ApiReport | null>(null);
  const [downloadNote, setDownloadNote] = useState<string | null>(null);

  const create = useMutation({
    mutationFn: () => createReport(run.id, { format, sections }),
    onSuccess: (report) => {
      // Oluşan rapor, "hazır" bildirimiyle aynı anda bu analizin ve tüm raporların listesine eklenir. Önceden
      // liste yeniden yüklenmesi beklenirken bildirim "hazır", liste eski, düğme "hazırlanıyor" görünüyordu
      // (main 51401863337, PDQ-REPORT R-UI-04). Sunucuyla eşitleme arka planda sürer; düğmeyi bekletmez.
      const prepend = (old: ApiReport[] | undefined) =>
        old ? [report, ...old.filter((r) => r.id !== report.id)] : old;
      queryClient.setQueryData<ApiReport[]>(queryKeys.reports.run(run.id), prepend);
      queryClient.setQueryData<ApiReport[]>(queryKeys.reports.list(), prepend);
      setCreated(report);
      void queryClient.invalidateQueries({ queryKey: queryKeys.reports.all() });
    },
    onError: (err) => setMessage(reportErrorMessage(err)),
  });

  if (!canPrepareReport(run.status)) {
    return (
      <EmptyState
        title="Rapor henüz hazırlanamaz"
        description="Rapor, test üretimi tamamlandığında ya da analiz sonuçlandığında hazırlanabilir. Analiz sürerken rapor oluşturulmaz."
      />
    );
  }

  const selectionError = validateSelection(sections, { hasEvaluation: HAS_EVALUATION });
  const partial = run.status !== 'COMPLETED';

  function resetFeedback() {
    setMessage(null);
    setCreated(null);
    setDownloadNote(null);
    create.reset();
  }

  function onPrepare() {
    resetFeedback();
    if (selectionError) {
      setMessage(selectionError);
      return;
    }
    create.mutate();
  }

  async function onDownloadCreated(report: ApiReport) {
    setDownloadNote(null);
    try {
      setDownloadNote(`İndirme başlatıldı: ${await downloadReport(report)}`);
    } catch (err) {
      setMessage(reportErrorMessage(err));
    }
  }

  return (
    <section aria-label="Raporlama" className="flex flex-col gap-4">
      {partial ? (
        <p role="note" className="rounded-md border border-fail bg-fail-bg p-3 text-sm text-fg">
          Analiz tamamlanmadığı için rapor kısmi (PARTIAL) olarak hazırlanır; yalnızca kaydedilmiş sonuçları içerir.
        </p>
      ) : null}
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
        <Card className="flex flex-col gap-4">
          <fieldset className="flex flex-col gap-2">
            <legend className="mb-1 font-display text-lg font-semibold text-fg">Rapor bölümleri</legend>
            {REPORT_SECTIONS.map((s) => {
              const disabled = s.key === 'EVALUATION_METRICS' && !HAS_EVALUATION;
              const id = `live-section-${s.key}`;
              return (
                <div key={s.key} className={`flex items-start gap-3 rounded-md border border-border p-3 ${disabled ? 'opacity-60' : ''}`}>
                  <input
                    id={id}
                    type="checkbox"
                    checked={sections.includes(s.key)}
                    disabled={disabled}
                    onChange={() => {
                      setSections((cur) => toggleSection(cur, s.key));
                      resetFeedback();
                    }}
                    className="mt-0.5 h-4 w-4 accent-[var(--accent)]"
                    aria-describedby={`${id}-desc`}
                  />
                  <label htmlFor={id} className="flex flex-col">
                    <span className="text-sm font-medium text-fg">{s.label}</span>
                    <span id={`${id}-desc`} className="text-xs text-muted">
                      {disabled
                        ? 'Bu analiz için bağımsız etiketli değerlendirme verisi yok; eklenemez.'
                        : s.description}
                    </span>
                  </label>
                </div>
              );
            })}
          </fieldset>
          <div className="flex flex-wrap gap-2">
            <Button
              variant="ghost"
              onClick={() => {
                setSections(REPORT_SECTIONS.map((s) => s.key).filter((k) => k !== 'EVALUATION_METRICS' || HAS_EVALUATION));
                resetFeedback();
              }}
            >
              Tümünü seç
            </Button>
            <Button
              variant="ghost"
              onClick={() => {
                setSections([]);
                resetFeedback();
              }}
            >
              Seçimi temizle
            </Button>
          </div>
          <fieldset className="flex flex-col gap-2">
            <legend className="mb-1 text-sm font-semibold text-fg">Biçim</legend>
            <div className="flex gap-4">
              {(['PDF', 'JSON'] as const).map((f) => (
                <label key={f} className="inline-flex items-center gap-2 text-sm text-fg">
                  <input
                    type="radio"
                    name="live-report-format"
                    value={f}
                    checked={format === f}
                    onChange={() => {
                      setFormat(f);
                      resetFeedback();
                    }}
                    className="h-4 w-4 accent-[var(--accent)]"
                  />
                  {f}
                </label>
              ))}
            </div>
          </fieldset>
        </Card>

        <Card className="flex flex-col gap-4" aria-live="polite">
          <h2 className="font-display text-lg font-semibold text-fg">Seçili bölümler</h2>
          {sections.length === 0 ? (
            <p className="text-sm text-muted">Bölüm seçilmedi.</p>
          ) : (
            <ol className="list-decimal pl-5 text-sm text-fg" data-testid="selected-sections">
              {REPORT_SECTIONS.filter((s) => sections.includes(s.key)).map((s) => (
                <li key={s.key}>{s.label}</li>
              ))}
            </ol>
          )}
          {message ? (
            <p role="alert" className="rounded-md border border-error bg-error-bg p-3 text-sm">
              {message}
            </p>
          ) : null}
          <Button onClick={onPrepare} disabled={create.isPending} aria-busy={create.isPending}>
            {create.isPending ? 'Rapor hazırlanıyor…' : `${format} raporu oluştur`}
          </Button>
          {create.isPending ? <Spinner label="Rapor hazırlanıyor" /> : null}
          {created ? (
            <div className="flex flex-col gap-2 rounded-md border border-pass bg-pass-bg p-3" data-testid="report-ready">
              <p className="text-sm font-medium text-fg">
                {`Rapor #${created.id} hazır: ${created.format} · ${created.scope === 'FULL' ? 'tam' : 'kısmi'} · ${
                  created.sections.length
                } bölüm · ${formatReportSize(created.file_size_bytes)}`}
              </p>
              <Button variant="ghost" onClick={() => void onDownloadCreated(created)}>
                {`${created.format} indir`}
              </Button>
              {downloadNote ? (
                <p role="status" className="text-sm font-medium text-pass">
                  {downloadNote}
                </p>
              ) : null}
            </div>
          ) : null}
        </Card>
      </div>

      <Card className="flex flex-col gap-3">
        <h2 className="font-display text-lg font-semibold text-fg">Bu analizin raporları</h2>
        {reports.isLoading ? (
          <Spinner label="Raporlar yükleniyor" />
        ) : reports.isError ? (
          <ErrorState title="Raporlar alınamadı" description={errorMessage(reports.error)} />
        ) : (
          <ReportList
            reports={reports.data ?? []}
            emptyTitle="Bu analiz için henüz rapor oluşturulmadı"
            emptyDescription="Bölümleri ve biçimi seçip rapor oluşturduğunuzda burada listelenir."
          />
        )}
      </Card>
    </section>
  );
}
