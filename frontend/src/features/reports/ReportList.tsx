// PDQ-REPORT: kayıtlı raporların listesi (analiz rapor sekmesi ve "Raporlar" sayfası ortak kullanır).
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router-dom';

import { Button } from '../../components/ui/Button';
import { ConfirmDialog } from '../../components/ui/ConfirmDialog';
import { DataTable, type DataTableColumn } from '../../components/ui/DataTable';
import { EmptyState } from '../../components/ui/EmptyState';
import { deleteReport, downloadReport } from '../../lib/api/reports';
import { queryKeys } from '../../lib/queryKeys';
import { REPORT_SECTIONS } from '../../lib/report-sections';
import type { ApiReport } from '../../types';
import { reportErrorMessage } from './reportErrors';

export function formatReportSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toLocaleString('tr-TR', { maximumFractionDigits: 1 })} KiB`;
  return `${(bytes / (1024 * 1024)).toLocaleString('tr-TR', { maximumFractionDigits: 1 })} MiB`;
}

export function formatReportTime(iso: string): string {
  return new Date(iso).toLocaleString('tr-TR', { dateStyle: 'medium', timeStyle: 'short' });
}

function sectionLabels(report: ApiReport): string {
  return REPORT_SECTIONS.filter((s) => report.sections.includes(s.key)).map((s) => s.label).join(', ');
}

interface ReportListProps {
  reports: readonly ApiReport[];
  /** Tüm raporlar sayfasında proje ve analiz sütunları gösterilir. */
  showRun?: boolean;
  emptyTitle?: string;
  emptyDescription?: string;
}

export function ReportList({ reports, showRun = false, emptyTitle, emptyDescription }: ReportListProps) {
  const queryClient = useQueryClient();
  const [pendingDelete, setPendingDelete] = useState<ApiReport | null>(null);
  const [downloadingId, setDownloadingId] = useState<number | null>(null);
  const [status, setStatus] = useState<{ kind: 'ok' | 'error'; text: string } | null>(null);

  const remove = useMutation({
    mutationFn: (report: ApiReport) => deleteReport(report.id),
    onSuccess: async (_data, report) => {
      setPendingDelete(null);
      setStatus({ kind: 'ok', text: `Rapor #${report.id} silindi.` });
      await queryClient.invalidateQueries({ queryKey: queryKeys.reports.all() });
    },
  });

  async function onDownload(report: ApiReport) {
    setStatus(null);
    setDownloadingId(report.id);
    try {
      const name = await downloadReport(report);
      setStatus({ kind: 'ok', text: `İndirme başlatıldı: ${name}` });
    } catch (err) {
      setStatus({ kind: 'error', text: reportErrorMessage(err) });
    } finally {
      setDownloadingId(null);
    }
  }

  const columns: DataTableColumn<ApiReport>[] = [
    { key: 'created', header: 'Oluşturulma', cell: (r) => formatReportTime(r.created_at) },
    ...(showRun
      ? [
          { key: 'project', header: 'Proje', cell: (r: ApiReport) => r.project_name },
          {
            key: 'run',
            header: 'Analiz',
            cell: (r: ApiReport) => (
              <Link to={`/analyses/${r.analysis_run}/report`} className="font-medium text-accent hover:underline">
                {`#${r.analysis_run}`}
              </Link>
            ),
          },
        ]
      : []),
    { key: 'format', header: 'Biçim', cell: (r) => r.format },
    { key: 'scope', header: 'Kapsam', cell: (r) => (r.scope === 'FULL' ? 'Tam' : 'Kısmi') },
    { key: 'sections', header: 'Bölümler', cell: sectionLabels, className: 'min-w-[12rem]' },
    { key: 'size', header: 'Boyut', cell: (r) => formatReportSize(r.file_size_bytes) },
    {
      key: 'actions',
      header: <span className="sr-only">İşlemler</span>,
      cell: (r) => (
        <div className="flex justify-end gap-2">
          <Button
            variant="ghost"
            onClick={() => void onDownload(r)}
            disabled={downloadingId === r.id}
            aria-label={`Rapor #${r.id} (${r.format}) indir`}
          >
            {downloadingId === r.id ? 'İndiriliyor…' : 'İndir'}
          </Button>
          <Button
            variant="ghost"
            onClick={() => {
              remove.reset();
              setStatus(null);
              setPendingDelete(r);
            }}
            aria-label={`Rapor #${r.id} sil`}
          >
            Sil
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div className="flex flex-col gap-2">
      {status ? (
        <p
          role={status.kind === 'error' ? 'alert' : 'status'}
          className={`rounded-md border p-2 text-sm ${status.kind === 'error' ? 'border-error bg-error-bg' : 'border-pass bg-pass-bg'}`}
        >
          {status.text}
        </p>
      ) : null}
      <DataTable
        columns={columns}
        rows={reports}
        rowKey={(r) => r.id}
        emptyState={
          <EmptyState
            title={emptyTitle ?? 'Henüz rapor yok'}
            description={emptyDescription ?? 'Oluşturulan raporlar burada listelenir.'}
          />
        }
      />
      <ConfirmDialog
        open={pendingDelete !== null}
        title="Rapor silinsin mi?"
        description={
          pendingDelete
            ? `Rapor #${pendingDelete.id} (${pendingDelete.format}) ve dosyası kalıcı olarak silinir. Analiz sonuçları etkilenmez.`
            : undefined
        }
        confirmLabel="Raporu sil"
        destructive
        busy={remove.isPending}
        error={remove.isError ? reportErrorMessage(remove.error) : undefined}
        onConfirm={() => pendingDelete && remove.mutate(pendingDelete)}
        onCancel={() => setPendingDelete(null)}
      />
    </div>
  );
}
