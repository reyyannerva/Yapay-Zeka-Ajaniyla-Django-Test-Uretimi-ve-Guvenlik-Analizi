import { useMemo, useState } from 'react';

import { Button } from '../../../components/ui/Button';
import { Card } from '../../../components/ui/Card';
import { DataTable } from '../../../components/ui/DataTable';
import type { DataTableColumn } from '../../../components/ui/DataTable';
import { EmptyState } from '../../../components/ui/EmptyState';
import { ErrorState } from '../../../components/ui/ErrorState';
import { HttpMethodBadge } from '../../../components/ui/HttpMethodBadge';
import { Input } from '../../../components/ui/Input';
import { Spinner } from '../../../components/ui/Spinner';
import { Badge } from '../../../components/ui/StatusBadge';
import { ToggleButton } from '../../../components/ui/ToggleButton';
import { errorMessage } from '../../../lib/api/errors';
import type { AstOperation, HttpMethod } from '../../../types';
import { useAnalysisContext, useRunAst } from '../useAnalysisData';
import {
  EMPTY_AST_FILTERS,
  HTTP_METHODS,
  authenticationLabel,
  filterOperations,
  methodCounts,
  objectLevelLabel,
  permissionLabel,
  runErrorHint,
  supportLabel,
  uncertaintyLabel,
  viewTypeLabel,
} from './liveModel';
import type { AstFilters } from './liveModel';
import { StaleNotice } from './StaleNotice';

function Unknown({ children }: { children: string }) {
  return children === 'Bilinmiyor' ? <span className="text-muted">Bilinmiyor</span> : <>{children}</>;
}

const COLUMNS: readonly DataTableColumn<AstOperation>[] = [
  { key: 'method', header: 'Metot', cell: (op) => <HttpMethodBadge method={op.http_method} /> },
  {
    key: 'path',
    header: 'Endpoint',
    cell: (op) => (
      <div className="flex min-w-[12rem] flex-col gap-0.5">
        <code className="break-all font-mono text-xs">{op.path}</code>
        {op.url_name ? <span className="text-xs text-muted">{op.url_name}</span> : null}
      </div>
    ),
  },
  {
    key: 'view',
    header: 'View',
    cell: (op) => (
      <div className="flex min-w-[9rem] max-w-[14rem] flex-col gap-0.5">
        <code className="break-all font-mono text-xs">{op.view.name ?? 'Bilinmiyor'}</code>
        <span className="text-xs text-muted">{viewTypeLabel(op)}</span>
        {op.view.file ? (
          <span className="break-all text-xs text-muted">{`${op.view.file}${op.view.line ? `:${op.view.line}` : ''}`}</span>
        ) : null}
      </div>
    ),
  },
  {
    key: 'authn',
    header: 'Kimlik doğrulama',
    cell: (op) => (
      <span className="break-words text-xs">
        <Unknown>{authenticationLabel(op)}</Unknown>
      </span>
    ),
  },
  {
    key: 'authz',
    header: 'Yetkilendirme',
    cell: (op) => (
      <div className="flex flex-col gap-0.5 text-xs">
        <code className="break-words font-mono">
          <Unknown>{permissionLabel(op)}</Unknown>
        </code>
        <span className="text-muted">{objectLevelLabel(op)}</span>
      </div>
    ),
  },
  {
    key: 'uncertain',
    header: 'Belirsizlik',
    cell: (op) =>
      op.uncertainties.length === 0 ? (
        <span className="text-xs text-muted">Yok</span>
      ) : (
        <div className="flex max-w-[12rem] flex-wrap gap-1">
          {op.uncertainties.map((u) => (
            <Badge key={u} tone="muted" className="whitespace-normal">
              {uncertaintyLabel(u)}
            </Badge>
          ))}
        </div>
      ),
  },
  { key: 'support', header: 'Test üretimi', cell: (op) => <span className="text-xs">{supportLabel(op)}</span> },
];

/** Gerçek AST sonucu (H6-07 → H7-01 / #52). Tahmin yok: bilinmeyen alanlar "Bilinmiyor" görünür. */
export function AstResultsPage() {
  const { run } = useAnalysisContext();
  const ast = useRunAst(run);
  const [filters, setFilters] = useState<AstFilters>(EMPTY_AST_FILTERS);
  const operations = useMemo(() => ast.data?.operations ?? [], [ast.data]);
  const counts = useMemo(() => methodCounts(operations, (op) => op.http_method), [operations]);
  const visible = useMemo(() => filterOperations(operations, filters), [operations, filters]);

  if (ast.isLoading) return <Spinner label="Kaynak kod analizi yükleniyor" />;
  if (!ast.data) {
    return <ErrorState title="Kaynak kod analizi alınamadı" description={errorMessage(ast.error)} />;
  }
  const data = ast.data;
  if (!data.available) {
    return run.status === 'FAILED' ? (
      <EmptyState
        title="Kaynak kod analizi yapılamadı"
        description={`Analiz bu aşamaya gelmeden sonlandı.${runErrorHint(run.error_code) ? ` ${runErrorHint(run.error_code)}` : ''}`}
      />
    ) : (
      <EmptyState
        title="Kaynak kod analizi henüz tamamlanmadı"
        description="Analiz aşaması bitince bulunan endpoint’ler burada listelenir. Sayfa durumu otomatik izler."
      />
    );
  }
  if (data.status === 'failed') {
    return (
      <EmptyState
        title="Kaynak kod analizi başarısız"
        description={`Proje kaynağı statik olarak çözümlenemedi${data.error_code ? ` (${data.error_code})` : ''}. ${runErrorHint(data.error_code ?? '') ?? ''}`}
      />
    );
  }

  const toggle = (m: HttpMethod) =>
    setFilters((f) => ({ ...f, methods: f.methods.includes(m) ? f.methods.filter((x) => x !== m) : [...f.methods, m] }));
  const filtered = filters.methods.length > 0 || filters.query.trim() !== '' || filters.uncertainOnly;

  return (
    <section aria-label="Kaynak kod analizi" className="flex flex-col gap-4">
      {ast.isError ? <StaleNotice /> : null}
      <p className="text-sm text-muted">
        {`${data.stats?.endpoints ?? '—'} endpoint, ${operations.length} işlem (endpoint × HTTP metodu) bulundu. `}
        Kaynak kod statik AST ile okunur; hedef proje içe aktarılmaz veya çalıştırılmaz.
        {data.status === 'partial' ? ' Analiz kısmi: bazı yapılar çözümlenemedi.' : ''}
      </p>

      <fieldset className="flex flex-col gap-4 rounded-lg border border-border bg-surface p-5">
        <legend className="float-left w-full font-display text-lg font-semibold text-fg">Filtreler</legend>
        <div className="flex flex-wrap items-center gap-2" role="group" aria-label="HTTP metodu">
          {HTTP_METHODS.map((m) => (
            <ToggleButton key={m} pressed={filters.methods.includes(m)} onClick={() => toggle(m)} className="font-mono">
              {m}
              <span className="font-sans font-normal text-muted">{counts[m]}</span>
            </ToggleButton>
          ))}
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <Input
            label="Endpoint veya view ara"
            type="search"
            value={filters.query}
            onChange={(e) => setFilters((f) => ({ ...f, query: e.target.value }))}
            placeholder="/api/articles/"
          />
          <label className="inline-flex items-center gap-2 self-end pb-2 text-sm text-fg">
            <input
              type="checkbox"
              checked={filters.uncertainOnly}
              onChange={(e) => setFilters((f) => ({ ...f, uncertainOnly: e.target.checked }))}
              className="h-4 w-4 accent-[var(--accent)]"
            />
            Yalnızca belirsizlik içerenler
          </label>
        </div>
        <div className="flex items-center justify-between gap-3">
          <p className="text-xs text-muted" aria-live="polite">{`${visible.length} / ${operations.length} işlem gösteriliyor`}</p>
          <Button variant="ghost" onClick={() => setFilters(EMPTY_AST_FILTERS)} disabled={!filtered}>
            Filtreleri temizle
          </Button>
        </div>
      </fieldset>

      <DataTable

        label="Keşfedilen işlemler tablosu"
        columns={COLUMNS}
        rows={visible}
        rowKey={(op) => `${op.http_method} ${op.path}`}
        emptyState={
          operations.length === 0 ? (
            <EmptyState title="Endpoint bulunamadı" description="Projede GET/POST/PUT/PATCH/DELETE endpoint’i tespit edilmedi." />
          ) : (
            <EmptyState title="Filtrelerle eşleşen işlem yok" description="Filtreleri değiştirin veya temizleyin." />
          )
        }
      />
      <p className="text-xs text-muted">
        “Bilinmiyor”, bilginin kaynak koddan kesin olarak çıkarılamadığı anlamına gelir; endpoint herkese açık veya güvenli
        sayılmaz. Kimlik doğrulama (kim olduğun) ile yetkilendirme (ne yapabildiğin) ayrı gösterilir.
      </p>

      {data.settings_findings.length > 0 ? (
        <Card className="flex flex-col gap-3">
          <h2 className="font-display text-lg font-semibold text-fg">Yapılandırma gözlemleri</h2>
          <p className="text-sm text-muted">
            settings.py dosyasından statik olarak okunan gözlemlerdir; çalışma ortamı bilinmediği için doğrulanmış güvenlik
            açığı değildir.
          </p>
          <ul className="flex flex-col gap-2 text-sm" aria-label="Yapılandırma gözlemleri">
            {data.settings_findings.map((f, i) => (
              <li key={`${f.rule}-${i}`} className="flex flex-col gap-0.5 border-b border-border pb-2 last:border-b-0">
                <span className="flex flex-wrap items-center gap-2">
                  <code className="font-mono text-xs">{f.setting ?? '—'}</code>
                  <Badge tone="muted">Doğrulanmamış gözlem</Badge>
                </span>
                <span className="break-words text-xs text-muted">
                  {`${f.rule ?? ''}${f.observed ? ` · gözlenen: ${f.observed}` : ''}${f.file ? ` · ${f.file}${f.line ? `:${f.line}` : ''}` : ''}`}
                </span>
              </li>
            ))}
          </ul>
        </Card>
      ) : null}

      {data.unresolved.length > 0 ? (
        <Card className="flex flex-col gap-3">
          <h2 className="font-display text-lg font-semibold text-fg">Çözümlenemeyen yapılar</h2>
          <ul className="flex flex-col gap-1 text-sm" aria-label="Çözümlenemeyen yapılar">
            {data.unresolved.map((u, i) => (
              <li key={i} className="break-words">
                <code className="font-mono text-xs">{u.kind ?? '—'}</code>{' '}
                <span className="text-muted">{`${u.reason ?? ''}${u.file ? ` (${u.file}${u.line ? `:${u.line}` : ''})` : ''}`}</span>
              </li>
            ))}
          </ul>
        </Card>
      ) : null}
    </section>
  );
}
