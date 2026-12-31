import { Card } from '../../../components/ui/Card';
import { Badge } from '../../../components/ui/StatusBadge';
import { METHOD_LABEL, PROVIDER_LABEL } from '../../../lib/analysis-labels';
import type { AnalysisRunDetail } from '../../../types';
import type { PipelineStage, StageState } from './liveModel';

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="break-words text-sm text-fg">{children}</dd>
    </div>
  );
}

const Muted = ({ children }: { children: string }) => <span className="text-muted">{children}</span>;

/**
 * İstenen ↔ gerçekten kullanılan yöntem/sağlayıcı/model ve fallback (H6-01/H6-02 metadata'sı).
 * "Kullanılan" model yalnızca LLM çağrısı gerçekten başarılıysa gösterilir.
 */
export function GenerationPanel({ run }: { run: AnalysisRunDetail }) {
  const g = run.generation ?? null;
  return (
    <Card className="flex flex-col gap-4" aria-label="Üretim yöntemi ve model">
      <h2 className="font-display text-lg font-semibold text-fg">Üretim yöntemi ve model</h2>
      <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <Row label="Seçilen yöntem">{METHOD_LABEL[run.method]}</Row>
        <Row label="Kullanılan yöntem">
          {g?.method_used ? METHOD_LABEL[g.method_used] : <Muted>{g ? 'Bilinmiyor' : 'Üretim henüz çalışmadı'}</Muted>}
        </Row>
        <Row label="Fallback">
          {g?.fallback_applied ? (
            <Badge tone="fail">Uygulandı</Badge>
          ) : g ? (
            'Uygulanmadı'
          ) : (
            <Muted>{run.fallback_enabled ? 'Açık (gerekirse uygulanır)' : 'Kapalı'}</Muted>
          )}
        </Row>
        <Row label="İstenen sağlayıcı / model">
          {run.llm_provider ? (
            <>
              {PROVIDER_LABEL[run.llm_provider]} · <code className="break-all font-mono text-xs">{run.llm_model}</code>
            </>
          ) : (
            <Muted>Gerekmez (kural tabanlı)</Muted>
          )}
        </Row>
        <Row label="Kullanılan sağlayıcı / model">
          {g?.provider_used && g.model_used ? (
            <>
              {PROVIDER_LABEL[g.provider_used]} · <code className="break-all font-mono text-xs">{g.model_used}</code>
            </>
          ) : (
            <Muted>{run.method === 'RULE_BASED' || g?.method_used === 'RULE_BASED' ? 'Dil modeli kullanılmadı' : 'Henüz yok'}</Muted>
          )}
        </Row>
        <Row label="İstem sürümü / güvenlik politikası">
          {g?.protocol ? (
            <>
              {g.protocol.prompt_version ? (
                <code className="break-all font-mono text-xs">{g.protocol.prompt_version}</code>
              ) : (
                <Muted>İstem yok (kural tabanlı)</Muted>
              )}
              {g.protocol.security_policy ? (
                <>
                  {' · '}
                  <code className="break-all font-mono text-xs">{g.protocol.security_policy}</code>
                </>
              ) : null}
            </>
          ) : (
            <Muted>{g ? 'Kayıtta yok' : '—'}</Muted>
          )}
        </Row>
        <Row label="Üretilen / atlanan senaryo">
          {g ? `${g.generated_count} test · ${g.skipped_scenarios.length} senaryo atlandı` : <Muted>—</Muted>}
        </Row>
        <Row label="Referans kapsamı">
          {g?.reference_coverage ? (
            `${g.reference_coverage.covered}/${g.reference_coverage.operations} işlemin referans kuralı var`
            + (g.reference_coverage.unmatched_rules > 0
              ? ` · ${g.reference_coverage.unmatched_rules} kural uç noktaya eşlenemedi` : '')
          ) : (
            <Muted>{g ? 'Kayıtta yok' : '—'}</Muted>
          )}
        </Row>
      </dl>
      {g?.fallback_applied ? (
        <p role="note" className="rounded-md border border-fail bg-fail-bg p-3 text-sm text-fg">
          {`${g.llm_error_message || 'LLM sağlayıcısı kullanılamadı.'} Test üretimi kural tabanlı yöntemle tamamlandı; bu testler LLM çıktısı değildir.`}
        </p>
      ) : null}
      {g && !g.fallback_applied && g.llm_error_code ? (
        <p role="alert" className="rounded-md border border-error bg-error-bg p-3 text-sm text-fg">
          {`${g.llm_error_message} Fallback kapalı olduğu için test üretilmedi.`}
        </p>
      ) : null}
      {g?.reference_coverage && g.reference_coverage.uncovered.length > 0 ? (
        <details className="text-sm">
          <summary className="cursor-pointer text-muted">Referans kuralı olmayan işlemler (beklenen davranış üretilmedi)</summary>
          <ul className="mt-2 flex flex-col gap-1">
            {g.reference_coverage.uncovered.map((u) => (
              <li key={`${u.endpoint_id}-${u.method}`} className="break-all">
                <code className="font-mono text-xs">{`${u.method} ${u.path}`}</code> <span className="text-xs text-muted">{u.action}</span>
              </li>
            ))}
          </ul>
        </details>
      ) : null}
      {g && g.skipped_scenarios.length > 0 ? (
        <details className="text-sm">
          <summary className="cursor-pointer text-muted">Atlanan senaryolar (eksik test verisi uydurulmadı)</summary>
          <ul className="mt-2 flex flex-col gap-1">
            {g.skipped_scenarios.map((s) => (
              <li key={s.scenario_id} className="break-all">
                <code className="font-mono text-xs">{s.scenario_id}</code> <span className="text-xs text-muted">{s.code}</span>
              </li>
            ))}
          </ul>
        </details>
      ) : null}
    </Card>
  );
}

const STATE_META: Record<StageState, { label: string; tone: 'pass' | 'process' | 'error' | 'muted' }> = {
  done: { label: 'Tamamlandı', tone: 'process' },
  active: { label: 'Devam ediyor', tone: 'process' },
  waiting: { label: 'Bekliyor', tone: 'muted' },
  failed: { label: 'Başarısız', tone: 'error' },
  skipped: { label: 'Atlandı', tone: 'muted' },
  not_available: { label: 'Henüz yok', tone: 'muted' },
};

/** Üretim, statik doğrulama ve gerçek yürütme üç ayrı kart: "üretildi" asla "geçti" anlamına gelmez. */
export function PipelineStages({ stages }: { stages: PipelineStage[] }) {
  return (
    <ol className="grid gap-3 md:grid-cols-3" aria-label="Üretim, doğrulama ve yürütme aşamaları">
      {stages.map((stage, i) => {
        const meta = STATE_META[stage.state];
        return (
          <li key={stage.key} className="flex flex-col gap-2 rounded-lg border border-border bg-surface p-4" data-stage={stage.key} data-state={stage.state}>
            <span className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-sm font-semibold text-fg">{`${i + 1}. ${stage.title}`}</span>
              <Badge tone={meta.tone}>{meta.label}</Badge>
            </span>
            <span className="text-xs text-muted">{stage.detail}</span>
          </li>
        );
      })}
    </ol>
  );
}
