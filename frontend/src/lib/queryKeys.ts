export const queryKeys = {
  auth: {
    me: () => ['auth', 'me'] as const,
  },
  projects: {
    all: () => ['projects'] as const,
    list: (params?: { page?: number; page_size?: number }) =>
      ['projects', 'list', params ?? {}] as const,
    detail: (id: number) => ['projects', 'detail', id] as const,
  },
  /** Gerçek backend analiz kayıtları (H5-03 / #41). */
  analysisRuns: {
    all: () => ['analysis-runs'] as const,
    list: () => ['analysis-runs', 'list'] as const,
    detail: (id: number) => ['analysis-runs', 'detail', id] as const,
    /** H7-01: gerçek AST sonucu ve üretilen testler (analiz kimliğine göre ayrık önbellek). */
    ast: (id: number) => ['analysis-runs', 'detail', id, 'ast'] as const,
    tests: (id: number) => ['analysis-runs', 'detail', id, 'tests'] as const,
    /** H7-02: yürütme satırları ve güvenlik bulguları. */
    executions: (id: number) => ['analysis-runs', 'detail', id, 'executions'] as const,
    findings: (id: number) => ['analysis-runs', 'detail', id, 'findings'] as const,
    generationOptions: () => ['analysis-runs', 'generation-options'] as const,
  },
  generatedTests: {
    detail: (id: number) => ['generated-tests', 'detail', id] as const,
  },
  /** PDQ-REPORT: kullanıcının raporları (tümü / analiz başına). */
  reports: {
    all: () => ['reports'] as const,
    list: () => ['reports', 'list'] as const,
    run: (runId: number) => ['reports', 'run', runId] as const,
  },
  /** Gerçek backend referans gereksinim kayıtları (H5-03 / #41). */
  referenceRequirements: {
    all: () => ['reference-requirements'] as const,
    list: () => ['reference-requirements', 'list'] as const,
  },
  /**
   * DEMO (H5-02 prototipi) verileri ayrı bir ad alanındadır; gerçek kayıtların önbelleğiyle karışmaz.
   */
  demo: {
    projects: () => ['demo', 'projects'] as const,
    analysisRuns: {
      list: () => ['demo', 'analysis-runs', 'list'] as const,
      detail: (id: number) => ['demo', 'analysis-runs', 'detail', id] as const,
      endpoints: (id: number) => ['demo', 'analysis-runs', 'detail', id, 'endpoints'] as const,
      tests: (id: number) => ['demo', 'analysis-runs', 'detail', id, 'tests'] as const,
      results: (id: number) => ['demo', 'analysis-runs', 'detail', id, 'results'] as const,
      findings: (id: number) => ['demo', 'analysis-runs', 'detail', id, 'findings'] as const,
      evaluation: (id: number) => ['demo', 'analysis-runs', 'detail', id, 'evaluation'] as const,
    },
  },
};
