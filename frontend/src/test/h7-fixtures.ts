// H7-01 testleri için backend biçiminde örnek yanıtlar (yalnızca testlerde; ürün kodunda kullanılmaz).
import type {
  AnalysisRunAst,
  ApiGeneratedTestDetail,
  AstOperation,
  GenerationSummary,
  HttpMethod,
} from '../types';

export function op(method: HttpMethod, path: string, patch: Partial<AstOperation> = {}): AstOperation {
  return {
    endpoint: 1,
    endpoint_id: 'EP-X',
    path,
    http_method: method,
    url_name: 'article-detail',
    view: { name: 'ArticleViewSet', module: 'catalog.views', type: 'ViewSet', kind: 'drf_viewset', file: 'sample_app/catalog/views.py', line: 19 },
    route_source: { file: 'sample_app/catalog/urls.py', line: 18 },
    action: 'retrieve',
    authentication: { classes: ['SessionAuthentication'], classes_source: 'settings', evidence: 'framework_rule', required_safe: true, required_unsafe: true },
    authorization: { permission_classes: ['IsAuthenticated'], source: 'view_attribute', evidence: 'framework_rule', object_level: 'none', staff_only: false, django_permissions: [] },
    csrf_exempt: false,
    uncertainties: [],
    is_supported: true,
    unsupported_reason: null,
    ...patch,
  };
}

export const FIVE_METHOD_AST: AnalysisRunAst = {
  available: true,
  status: 'complete',
  analyzer: { name: 'testkalkan-django-drf-ast', version: '1.0.0', mode: 'static_ast_no_import_no_execution' },
  root_urlconf: 'config.urls',
  stats: { endpoints: 2, operations: 6, unresolved: 0 },
  error_code: null,
  operations: [
    op('GET', '/api/articles/', { view: { name: 'ArticleList', module: 'catalog.views', type: 'GenericAPIView', kind: 'drf_generic_view', file: 'sample_app/catalog/views.py', line: 40 } }),
    op('POST', '/api/articles/', {
      authorization: { permission_classes: null, source: null, evidence: 'unknown', object_level: 'unknown', staff_only: null, django_permissions: null },
      authentication: { classes: null, classes_source: null, evidence: 'unknown', required_safe: null, required_unsafe: null },
      uncertainties: ['DYNAMIC_PERMISSIONS'],
    }),
    op('GET', '/api/articles/{pk}/'),
    op('PUT', '/api/articles/{pk}/'),
    op('PATCH', '/api/articles/{pk}/', { view: { name: 'article_patch', module: 'catalog.views', type: 'function', kind: 'function', file: 'sample_app/catalog/views.py', line: 90 } }),
    op('DELETE', '/api/insecure/articles/{pk}/', { is_supported: false, unsupported_reason: 'CUSTOM_PERMISSION', authorization: { permission_classes: [], source: 'view_attribute', evidence: 'observed', object_level: 'none', staff_only: false, django_permissions: [] } }),
  ],
  settings_findings: [
    { rule: 'ALLOWED_HOSTS_WILDCARD', setting: 'ALLOWED_HOSTS', observed: "literal ['*']", context: 'gözlem', file: 'sample_app/config/settings.py', line: 21, verified_vulnerability: false },
  ],
  unresolved: [],
  excluded_count: 0,
};

const BASE_TEST = {
  analysis_run: 4,
  test_module: 'test_articles_generated.py',
  generation_method: 'RULE_BASED' as const,
  requirement_code: 'REQ-ART-RETRIEVE',
  role: 'user',
  expected_status: 403,
  is_security_test: true,
  validation_status: 'VALID' as const,
  repair_count: 0,
  has_original_source: false,
  latest_execution_status: null,
  created_at: '2026-12-03T10:00:00Z',
  updated_at: '2026-12-03T10:00:00Z',
  original_source_code: '',
  code_sha256: 'x',
  validation_errors: [],
  executions: [],
};

export const SAFE_CODE = "def test_a(api_client):\n    # <script>alert('x')</script>\n    assert 1 == 1\n";

export function tests(): ApiGeneratedTestDetail[] {
  return [
    {
      ...BASE_TEST,
      id: 11,
      test_name: 'test_get_user_403',
      http_method: 'GET',
      source_code: SAFE_CODE,
      generation_metadata: { http_method: 'GET', validation: { outcome: 'VALID', execution_ready: true, reference_alignment: { status_consistency: 'certain' } } },
    },
    {
      ...BASE_TEST,
      id: 12,
      test_name: 'test_patch_owner_200',
      http_method: 'PATCH',
      expected_status: 200,
      generation_method: 'LLM',
      repair_count: 1,
      has_original_source: true,
      source_code: 'def test_patch_owner_200():\n    assert True\n',
      original_source_code: 'def test_patch_owner_200(:\n    assert True\n',
      generation_metadata: { http_method: 'PATCH', validation: { outcome: 'REPAIRED', first_pass_outcome: 'INVALID', execution_ready: true, reference_alignment: { status_consistency: 'partial' } } },
    },
    {
      ...BASE_TEST,
      id: 13,
      test_name: 'test_delete_anon_401',
      http_method: 'DELETE',
      expected_status: 401,
      validation_status: 'INVALID_SYNTAX',
      source_code: 'def test_delete_anon_401(:\n',
      validation_errors: [{ type: 'SYNTAX_ERROR', message: 'invalid syntax', location: 'line 1' }],
      generation_metadata: { http_method: 'DELETE', validation: { outcome: 'INVALID', execution_ready: false } },
    },
  ];
}

export function generation(patch: Partial<GenerationSummary> = {}): GenerationSummary {
  return {
    method_requested: 'HYBRID',
    method_used: 'HYBRID',
    provider_requested: 'GROQ',
    model_requested: 'openai/gpt-oss-120b',
    provider_used: 'GROQ',
    model_used: 'openai/gpt-oss-120b',
    fallback_applied: false,
    llm_error_code: '',
    llm_error_message: '',
    generated_count: 3,
    scenario_count: 3,
    input_source: 'ast_analysis',
    skipped_scenarios: [],
    ast: { status: 'complete', endpoints: 2, operations: 6, unresolved: 0, excluded: 0 },
    ...patch,
  };
}
