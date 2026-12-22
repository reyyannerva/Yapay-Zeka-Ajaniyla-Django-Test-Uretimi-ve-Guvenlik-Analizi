import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';

import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { Select } from '../../components/ui/Select';
import { useToast } from '../../components/ui/Toast';
import { createAnalysisRun, getGenerationOptions } from '../../lib/api/analysis-runs';
import { errorMessage, flattenFieldErrors } from '../../lib/api/errors';
import { isApiError } from '../../lib/api/client';
import { METHOD_LABEL, PROVIDER_LABEL } from '../../lib/analysis-labels';
import { queryKeys } from '../../lib/queryKeys';
import type { AnalysisMethod, LlmProvider, Project } from '../../types';

const METHODS: AnalysisMethod[] = ['RULE_BASED', 'DIRECT_LLM', 'HYBRID'];

export const METHOD_HELP: Record<AnalysisMethod, string> = {
  RULE_BASED: 'Referans gereksinimlerinden şablonla test üretir; dil modeli kullanmaz, ücretsiz ve tekrarlanabilir.',
  DIRECT_LLM: 'Testleri seçilen dil modeli yazar; model erişilemezse (fallback açıksa) kural tabanlı yönteme geçilir.',
  HYBRID: 'Kural tabanlı iskeleti dil modeliyle zenginleştirir; model erişilemezse (fallback açıksa) kural tabanlıya geçilir.',
};

/**
 * Analiz başlatma (POST /api/analysis-runs/, H6-01 → H7-01 / #52). Kayıt QUEUED açılır ve test üretimi arka plan
 * görevine (Celery + Redis) gönderilir. Sağlayıcı/model seçenekleri sunucu izin listesinden gelir; geçersiz
 * kombinasyon gönderilemez. Proje sahipliği ve referans kontrolü sunucuda yapılır.
 */
export function StartAnalysisCard({ project }: { project: Project }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const toast = useToast();
  const options = useQuery({
    queryKey: queryKeys.analysisRuns.generationOptions(),
    queryFn: ({ signal }) => getGenerationOptions(signal),
    staleTime: 5 * 60_000,
  });
  const [method, setMethod] = useState<AnalysisMethod>('RULE_BASED');
  const [provider, setProvider] = useState<LlmProvider | ''>('');
  const [model, setModel] = useState('');
  const [fallback, setFallback] = useState(true);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [activeConflict, setActiveConflict] = useState(false);
  // Aynı olay döngüsündeki çift tıklama (state güncellenmeden ikinci submit) için senkron kilit.
  const submitting = useRef(false);

  const usesLlm = method !== 'RULE_BASED';
  const providers = options.data?.providers ?? [];
  const effectiveProvider: LlmProvider | '' = provider || options.data?.default_provider || '';
  const providerOption = providers.find((p) => p.provider === effectiveProvider);
  const models = providerOption?.models ?? [];
  const effectiveModel = model && models.includes(model) ? model : providerOption?.default_model ?? '';
  const llmUnavailable = usesLlm && (!options.data || models.length === 0);

  function selectProvider(next: LlmProvider) {
    setProvider(next);
    setModel(''); // sağlayıcı değişince uyumsuz model seçimi temizlenir (varsayılan model yeniden seçilir)
  }

  const mutation = useMutation({
    mutationFn: createAnalysisRun,
    retry: false, // bağlantı hatasında POST otomatik tekrarlanmaz (mükerrer analiz önlenir)
    onSuccess: async (run) => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: queryKeys.analysisRuns.all() }),
        queryClient.invalidateQueries({ queryKey: queryKeys.projects.all() }),
      ]);
      toast.show(`Analiz #${run.id} başlatıldı; durum otomatik izleniyor.`, 'success');
      navigate(`/analyses/${run.id}`);
    },
    onSettled: () => {
      submitting.current = false;
    },
    onError: (error) => {
      setActiveConflict(isApiError(error) && error.status === 409);
      const fields = isApiError(error) && error.status === 400 ? flattenFieldErrors(error.body) : {};
      setFieldErrors(fields);
      const generic = fields.project ?? fields.non_field_errors;
      setFormError(Object.keys(fields).length === 0 ? errorMessage(error) : generic ?? null);
    },
  });

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (mutation.isPending || submitting.current) return; // çift gönderim engeli
    setFieldErrors({});
    setFormError(null);
    setActiveConflict(false);
    if (usesLlm && (!effectiveProvider || !effectiveModel || !models.includes(effectiveModel))) {
      setFieldErrors({ llm_model: 'Sunucu izin listesinden bir model seçin.' });
      return;
    }
    submitting.current = true;
    mutation.mutate({
      project: project.id,
      method,
      llm_provider: usesLlm ? (effectiveProvider as LlmProvider) : null,
      llm_model: usesLlm ? effectiveModel : null,
      fallback_enabled: fallback,
    });
  }

  return (
    <Card className="flex flex-col gap-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="font-display text-lg font-semibold">Analizler</h2>
        <Link
          to={`/analyses?project=${project.id}`}
          className="text-sm font-medium text-accent hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent"
        >
          {`Analizleri görüntüle (${project.analysis_run_count})`}
        </Link>
      </div>
      <p className="text-sm text-muted">
        Analiz arka planda çalışır: kaynak kod statik olarak analiz edilir, bağımsız referans gereksinimlerine göre Pytest
        testleri üretilir ve doğrulanır; ardından testler izole Docker sandbox'ında çalıştırılır ve güvenlik analizi yapılır.
        Sunucuda sandbox kapalıysa testler çalıştırılmaz ve bu durum sonuçta açıkça gösterilir.
      </p>
      <form noValidate onSubmit={onSubmit} className="flex flex-col gap-4" aria-label="Analiz başlat">
        {formError ? (
          <div role="alert" className="flex flex-col gap-1 rounded-md border border-error bg-error-bg p-3 text-sm">
            <span>{formError}</span>
            {activeConflict ? (
              <Link to={`/analyses?project=${project.id}`} className="font-medium text-accent hover:underline">
                Devam eden analizi görüntüle
              </Link>
            ) : null}
          </div>
        ) : null}
        <div className="grid gap-3 sm:grid-cols-3">
          <Select label="Yöntem" value={method} onChange={(e) => setMethod(e.target.value as AnalysisMethod)}>
            {METHODS.map((m) => (
              <option key={m} value={m}>
                {METHOD_LABEL[m]}
              </option>
            ))}
          </Select>
          <Select
            label="LLM sağlayıcı"
            value={usesLlm ? effectiveProvider : ''}
            disabled={!usesLlm || providers.length === 0}
            onChange={(e) => selectProvider(e.target.value as LlmProvider)}
          >
            {!usesLlm ? <option value="">Kural tabanlıda kullanılmaz</option> : null}
            {providers.map((p) => (
              <option key={p.provider} value={p.provider}>
                {p.configured ? PROVIDER_LABEL[p.provider] : `${PROVIDER_LABEL[p.provider]} (sunucuda yapılandırılmamış)`}
              </option>
            ))}
          </Select>
          <Select
            label="Model"
            value={usesLlm ? effectiveModel : ''}
            disabled={!usesLlm || models.length === 0}
            error={fieldErrors.llm_model ?? fieldErrors.llm_provider}
            onChange={(e) => setModel(e.target.value)}
          >
            {!usesLlm ? <option value="">Kural tabanlıda kullanılmaz</option> : null}
            {usesLlm && models.length === 0 ? <option value="">İzinli model yok</option> : null}
            {models.map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </Select>
        </div>
        <p className="text-xs text-muted" data-testid="method-help">
          {METHOD_HELP[method]}
        </p>
        {usesLlm && options.isError ? (
          <p role="alert" className="text-sm text-error">
            Model seçenekleri alınamadı; LLM yöntemleri şu an başlatılamaz. Kural tabanlı yöntemi seçebilirsiniz.
          </p>
        ) : null}
        {usesLlm && providerOption && !providerOption.configured ? (
          <p role="note" className="text-sm text-muted">
            {fallback
              ? 'Bu sağlayıcı sunucuda yapılandırılmamış; analiz başlarsa testler kural tabanlı yöntemle üretilir (fallback) ve bu durum sonuçta açıkça gösterilir.'
              : 'Bu sağlayıcı sunucuda yapılandırılmamış ve fallback kapalı; sunucu isteği reddedecektir.'}
          </p>
        ) : null}
        {usesLlm && providerOption?.configured ? (
          <p className="text-xs text-muted">Sağlayıcının seçilebilmesi erişilebilir olduğunu garanti etmez; erişim sorunu olursa sonuçta gösterilir.</p>
        ) : null}
        <label className="inline-flex items-center gap-2 text-sm text-fg">
          <input
            type="checkbox"
            checked={fallback}
            onChange={(e) => setFallback(e.target.checked)}
            className="h-4 w-4 accent-[var(--accent)]"
          />
          Birincil model erişilemezse yedeğe (fallback) geçilsin
        </label>
        <div className="flex justify-end">
          <Button type="submit" disabled={mutation.isPending || llmUnavailable} aria-busy={mutation.isPending}>
            {mutation.isPending ? 'Başlatılıyor…' : 'Analiz başlat'}
          </Button>
        </div>
      </form>
    </Card>
  );
}
