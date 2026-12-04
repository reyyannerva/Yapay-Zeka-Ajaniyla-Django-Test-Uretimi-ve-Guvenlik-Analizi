// H7-06 / #57 — canlı demo provası (gerçek bileşenler; API taklidi yok).
// Gerçek Chromium + Vite + Django/DRF + PostgreSQL + Redis + Celery worker + Docker sandbox.
// Demo projesi: H7-03 kontrollü `destek_api` ailesi (5 HTTP metodu, rol/sahiplik kuralları, kontrollü BOLA kusuru
// DST-04). Fixture ve bağımsız referans yalnızca OKUNUR; değiştirilmez. Mühürlü değerlendirme kümesi kullanılmaz.
// Akış: giriş → arşiv yükleme → referans JSON → RULE_BASED analiz → AST → üretilen testler/doğrulama → gerçek
// Docker yürütmesi (zaman damgalı ilerleme + ETA) → sonuçlar → güvenlik bulguları → yenileme kalıcılığı →
// sahiplik yalıtımı → HYBRID + erişilemeyen Ollama + fallback (kontrollü sağlayıcı hatası; gerçek LLM çağrısı YOK).
'use strict';

const { chromium } = require('playwright');
const { spawn, execFileSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const BACKEND = path.join(ROOT, 'backend');
const FRONT = process.env.E2E_FRONT_URL || 'http://localhost:5173';
const API = process.env.E2E_API_URL || 'http://127.0.0.1:8000';
const CREDS = JSON.parse(fs.readFileSync(process.env.E2E_CREDS, 'utf8'));
const PROBE = path.join(ROOT, 'e2e/h7-02/sandbox_probe.py');
const H703 = path.join(ROOT, 'experiments/h7_03_surprise_inputs');
const DEMO_SRC = path.join(H703, 'fixtures/destek_api');
const DEMO_REF = path.join(H703, 'references/destek_api.json');
const EVIDENCE = process.env.E2E_EVIDENCE || path.join(ROOT, 'docs/integration/h7-06/evidence');
const SHOTS = path.join(EVIDENCE, 'ekran-goruntuleri');
const WORK_DIR = process.env.E2E_WORK_DIR || fs.mkdtempSync(path.join(os.tmpdir(), 'e2e-'));
const backendEnv = { ...process.env, ...JSON.parse(process.env.E2E_BACKEND_ENV || '{}') };
const TERMINAL = ['COMPLETED', 'FAILED', 'CANCELLED'];
const DONE = ['PASS', 'FAIL', 'ERROR', 'TIMEOUT', 'SKIPPED', 'STOPPED', 'NOT_RUN'];
const METHODS = ['DELETE', 'GET', 'PATCH', 'POST', 'PUT'];

fs.mkdirSync(SHOTS, { recursive: true });
const results = [];
const apiExamples = [];
const consoleIssues = [];
const snapshotsOut = {};
const shotIndex = [];
let backend = null;
let worker = null;
let activePage = null;

const log = (m) => process.stdout.write(`${m}\n`);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
function expect(c, m) { if (!c) throw new Error(m); }

async function step(id, title, fn) {
  const t = Date.now();
  try {
    const detail = await fn();
    results.push({ id, title, status: 'PASS', detail: detail ?? null, ms: Date.now() - t });
    log(`PASS ${id} ${title}`);
  } catch (e) {
    if (activePage) await activePage.screenshot({ path: path.join(WORK_DIR, `fail-${id}.png`), fullPage: true }).catch(() => {});
    results.push({ id, title, status: 'FAIL', detail: String(e && e.message ? e.message : e).split('\n')[0], ms: Date.now() - t });
    log(`FAIL ${id} ${title}: ${e && e.message}`);
  }
}

const probe = (...a) => JSON.parse(execFileSync('python', [PROBE, ...a.map(String)], { cwd: BACKEND, env: backendEnv, encoding: 'utf8' }).trim().split('\n').pop());
const docker = (...a) => execFileSync('docker', a, { encoding: 'utf8' }).trim();

async function startBackend() {
  backend = spawn('python', ['manage.py', 'runserver', '127.0.0.1:8000', '--noreload'], { cwd: BACKEND, env: backendEnv, stdio: ['ignore', fs.openSync(path.join(WORK_DIR, 'backend.log'), 'a'), fs.openSync(path.join(WORK_DIR, 'backend.log'), 'a')] });
  for (let i = 0; i < 60; i += 1) {
    try { if ((await fetch(`${API}/api/auth/me/`)).status === 401) return; } catch { /* açılıyor */ }
    await sleep(500);
  }
  throw new Error('backend başlamadı');
}
async function startWorker() {
  const logPath = path.join(WORK_DIR, 'celery-worker.log');
  worker = spawn('celery', ['-A', 'config', 'worker', '--pool=solo', '--loglevel=INFO', '-n', `h706demo-${process.pid}@%h`,
    '--without-gossip', '--without-mingle', '--without-heartbeat'], { cwd: BACKEND, env: backendEnv, stdio: ['ignore', fs.openSync(logPath, 'a'), 'pipe'] });
  let ready = false;
  worker.stderr.on('data', (c) => { fs.appendFileSync(logPath, c); if (/\bready\./.test(String(c))) ready = true; });
  for (let i = 0; i < 120 && !ready; i += 1) await sleep(250);
  if (!ready) throw new Error('Celery worker hazır olmadı');
}
async function stop(proc) {
  if (!proc || proc.exitCode !== null) return;
  proc.kill('SIGTERM');
  await new Promise((r) => { proc.once('exit', r); setTimeout(r, 10000); });
}

async function apiToken(user) {
  const res = await fetch(`${API}/api/auth/login/`, { method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ username: user.username, password: user.password }) });
  expect(res.status === 200, `API girişi ${res.status}`);
  return (await res.json()).access;
}
async function api(token, method, url, body) {
  const headers = { ...(token ? { authorization: `Bearer ${token}` } : {}) };
  if (body) headers['content-type'] = 'application/json';
  const res = await fetch(`${API}${url}`, { method, headers, body: body ? JSON.stringify(body) : undefined });
  let json = null;
  try { json = await res.json(); } catch { /* gövdesiz */ }
  const pattern = url.replace(/\/\d+\//g, '/{id}/').replace(/=\d+/g, '={id}');
  if (!apiExamples.some((e) => e.endpoint === pattern && e.method === method && e.status === res.status)) {
    apiExamples.push({ method, endpoint: pattern, status: res.status, authorization: token ? 'Bearer <redakte>' : 'yok',
      request: body ?? null, response: Array.isArray(json) ? json.slice(0, 3) : json });
  }
  return { status: res.status, body: json };
}
const items = (b) => (b && Array.isArray(b.results) ? b.results : (Array.isArray(b) ? b : []));

/** Durum terminal olana dek 250 ms aralıkla gerçek API anlık görüntüsü alır; isteğe bağlı olarak ekran görüntüsü. */
async function watch(token, runId, key, { seconds = 600, page = null, shotPrefix = null } = {}) {
  const snaps = [];
  const t0 = Date.now();
  let body = null;
  let shots = 0;
  let lastShot = 0;
  while (Date.now() - t0 < seconds * 1000) {
    const r = await api(token, 'GET', `/api/analysis-runs/${runId}/`);
    body = r.body;
    const ex = body.execution || {};
    const counts = ex.counts || null;
    const done = counts ? Object.entries(counts).filter(([k]) => DONE.includes(k)).reduce((s, [, v]) => s + v, 0) : null;
    const total = counts ? Object.values(counts).reduce((s, v) => s + v, 0) : null;
    snaps.push({ at: new Date().toISOString(), t_ms: Date.now() - t0, status: body.status, state: ex.state ?? null,
      done, total, counts, percent: ex.percent ?? null, eta_seconds: ex.eta_seconds ?? null });
    if (page && shotPrefix && body.status === 'EXECUTING' && total && shots < 3 && Date.now() - lastShot > 1200) {
      shots += 1;
      lastShot = Date.now();
      await page.reload().catch(() => {});
      await page.waitForTimeout(400);
      await shot(page, `${shotPrefix}-${shots}`, `Canlı ilerleme anlık görüntüsü ${shots} (${done}/${total}, ETA ${ex.eta_seconds ?? 'bilinmiyor'})`);
    }
    if (TERMINAL.includes(body.status)) break;
    await sleep(250);
  }
  snapshotsOut[key] = snaps;
  return { snaps, final: body };
}

async function newPage(browser) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  page.on('console', (m) => { if (m.type() === 'error') consoleIssues.push(`${m.type()}: ${m.text()}`); });
  page.on('pageerror', (e) => consoleIssues.push(`pageerror: ${e.message}`));
  return page;
}
async function login(page, user) {
  await page.goto(`${FRONT}/login`);
  await page.getByLabel('Kullanıcı adı').fill(user.username);
  await page.getByLabel('Parola').fill(user.password);
  await page.getByRole('button', { name: 'Giriş yap' }).click();
  await page.waitForURL(/\/dashboard$/, { timeout: 15000 });
}
async function shot(page, name, caption) {
  await page.waitForTimeout(300);
  await page.screenshot({ path: path.join(SHOTS, `${name}.png`), fullPage: true });
  shotIndex.push({ file: `ekran-goruntuleri/${name}.png`, caption, url: page.url().replace(FRONT, '') });
}
function zipDir(root, prefix) {
  const out = path.join(WORK_DIR, `${path.basename(root)}.zip`);
  execFileSync('python', ['-c', [
    'import sys,zipfile,pathlib', 'root=pathlib.Path(sys.argv[1]); pre=sys.argv[3]',
    'z=zipfile.ZipFile(sys.argv[2],"w",zipfile.ZIP_DEFLATED)',
    '[z.write(p, pre+p.relative_to(root).as_posix()) for p in sorted(root.rglob("*")) if p.is_file() and "__pycache__" not in p.parts]',
    'z.close()'].join('\n'), root, out, prefix]);
  return out;
}
const startForm = (page) => page.getByRole('form', { name: 'Analiz başlat' });
async function startAnalysis(page, projectId, { method, provider, fallback = true }) {
  await page.goto(`${FRONT}/projects/${projectId}`);
  const form = startForm(page);
  await form.getByLabel('Yöntem').selectOption(method);
  if (provider) await form.getByLabel('LLM sağlayıcı').selectOption(provider);
  const box = form.getByLabel('Birincil model erişilemezse yedeğe (fallback) geçilsin');
  if (fallback) await box.check(); else await box.uncheck();
  await form.getByRole('button', { name: 'Analiz başlat' }).click();
  await page.waitForURL(/\/analyses\/\d+(\/summary)?$/, { timeout: 15000 });
  return Number(page.url().match(/\/analyses\/(\d+)/)[1]);
}

const SECRETISH = /(gsk_[A-Za-z0-9]{20,}|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.|postgres(ql)?:\/\/[^:\s]+:[^@\s]+@|ci-only-ephemeral-db-password|\/tmp\/tk-|tk-run-|E2e-[A-Za-z0-9_-]{12,})/;

(async () => {
  const tag = Date.now().toString(36);
  const A = CREDS.A;
  const B = CREDS.B;
  const st = {};
  const environment = {};

  await step('DEMO-00', 'Ortam: gerçek Docker daemon ve sandbox image erişilebilir; sandbox etkin', async () => {
    expect(backendEnv.SANDBOX_ENABLED === 'true', 'SANDBOX_ENABLED=true değil');
    environment.docker_server = docker('version', '--format', '{{.Server.Version}}');
    environment.image = backendEnv.SANDBOX_IMAGE;
    return environment;
  });

  await startBackend();
  await startWorker();
  const browser = await chromium.launch();
  const page = await newPage(browser);
  activePage = page;
  const tokenA = await apiToken(A);

  await step('DEMO-01', 'Giriş ve gösterge paneli (kontrollü demo hesabı)', async () => {
    await page.goto(`${FRONT}/login`);
    await shot(page, '01-giris', 'Giriş ekranı');
    await login(page, A);
    await shot(page, '02-gosterge-paneli', 'Gösterge paneli (gerçek API verisi)');
    return { user: 'e2e_kullanici_a (kontrollü, parola her çalıştırmada rastgele)' };
  });

  await step('DEMO-02', 'Kontrollü Django/DRF projesi (destek_api) arşivle yüklenir', async () => {
    await page.goto(`${FRONT}/projects/new`);
    await page.getByLabel('Proje adı').fill(`Destek API demo ${tag}`);
    await page.getByLabel('Proje arşivi').setInputFiles(zipDir(DEMO_SRC, 'destek_api/'));
    await shot(page, '03-proje-yukleme', 'Proje yükleme formu (arşiv seçildi)');
    await page.getByRole('button', { name: 'Projeyi yükle' }).click();
    await page.waitForURL(/\/projects\/\d+$/, { timeout: 20000 });
    st.project = Number(page.url().split('/').pop());
    const p = await api(tokenA, 'GET', `/api/projects/${st.project}/`);
    expect(p.status === 200, `proje ${p.status}`);
    return { project: st.project, source_type: p.body.source_type ?? null };
  });

  await step('DEMO-03', 'Bağımsız referans JSON arayüzden yüklenir ve şemayla doğrulanır (beş HTTP metodu)', async () => {
    await page.getByRole('button', { name: 'JSON yükle' }).click();
    await page.locator('input[type=file][accept*=json]').setInputFiles(DEMO_REF);
    await page.getByRole('button', { name: 'Doğrula ve kaydet' }).click();
    await page.getByRole('button', { name: 'DST-04' }).waitFor({ timeout: 15000 });
    await shot(page, '04-referans-gereksinimler', 'Bağımsız referans gereksinimleri (doğrulandı ve kaydedildi)');
    const r = await api(tokenA, 'GET', `/api/reference-requirements/?project=${st.project}`);
    const list = items(r.body);
    const methods = [...new Set(list.map((x) => x.http_method).filter(Boolean))].sort();
    expect(methods.join() === METHODS.join(), `referans metotları ${methods}`);
    return { requirements: list.length, methods };
  });

  await step('DEMO-04', 'RULE_BASED analiz arayüzden başlatılır; gerçek Docker yürütmesi zaman damgalı ilerleme ve ETA ile izlenir', async () => {
    st.run = await startAnalysis(page, st.project, { method: 'RULE_BASED' });
    const w = await watch(tokenA, st.run, 'rule_based', { page, shotPrefix: '05-canli-ilerleme' });
    expect(w.final.status === 'COMPLETED', `son durum ${w.final.status}`);
    const states = [...new Set(w.snaps.map((s) => s.status))];
    const etaKnown = w.snaps.filter((s) => s.status === 'EXECUTING' && s.eta_seconds !== null).length;
    const etaUnknownEarly = w.snaps.some((s) => s.status === 'EXECUTING' && s.eta_seconds === null);
    const last = w.snaps[w.snaps.length - 1];
    expect(states.includes('EXECUTING'), `EXECUTING gözlenmedi: ${states}`);
    expect(last.done === last.total, `son anlık görüntü tamamlanmamış: ${last.done}/${last.total}`);
    return { run: st.run, states_observed: states, snapshots: w.snaps.length, executing_snapshots_with_eta: etaKnown,
      eta_unknown_before_enough_data: etaUnknownEarly, final_counts: last.counts };
  });

  await step('DEMO-05', 'Gerçek AST: uç noktalar ve beş HTTP metodu', async () => {
    await page.goto(`${FRONT}/analyses/${st.run}/endpoints`);
    await page.waitForTimeout(800);
    await shot(page, '06-ast-uc-noktalar', 'Kaynak kod (AST) analizi: uç noktalar ve metotlar');
    const ast = await api(tokenA, 'GET', `/api/analysis-runs/${st.run}/ast/`);
    expect(ast.status === 200, `ast ${ast.status}`);
    const s = JSON.stringify(ast.body);
    const found = METHODS.filter((m) => s.includes(`"${m}"`));
    expect(found.length === 5, `AST metotları: ${found}`);
    return { methods_in_ast: found };
  });

  await step('DEMO-06', 'Üretilen Pytest kodu, doğrulama ve düzeltme bilgisi', async () => {
    await page.goto(`${FRONT}/analyses/${st.run}/tests`);
    await page.waitForTimeout(800);
    await shot(page, '07-uretilen-testler', 'Üretilen Pytest testleri; doğrulama sonucu ve kod');
    const t = await api(tokenA, 'GET', `/api/generated-tests/?analysis_run=${st.run}`);
    const list = items(t.body);
    const by = (k) => list.reduce((o, x) => ({ ...o, [x[k]]: (o[x[k]] || 0) + 1 }), {});
    expect(list.length > 0, 'üretilen test yok');
    return { generated: list.length, by_validation: by('validation_status'), by_method: by('http_method'),
      by_engine: by('generation_method'), repaired: list.filter((x) => x.repair_count > 0).length,
      security_tests: list.filter((x) => x.is_security_test).length };
  });

  await step('DEMO-07', 'Gerçek yürütme sonuçları (PostgreSQL ve API aynı)', async () => {
    await page.goto(`${FRONT}/analyses/${st.run}/results`);
    await page.waitForTimeout(800);
    await shot(page, '08-yurutme-sonuclari', 'Test sonuçları (gerçek Docker sandbox)');
    const ex = await api(tokenA, 'GET', `/api/analysis-runs/${st.run}/executions/`);
    const list = items(ex.body);
    const counts = list.reduce((o, x) => ({ ...o, [x.status]: (o[x.status] || 0) + 1 }), {});
    const db = probe('run', st.run);
    expect(JSON.stringify(Object.entries(counts).sort()) === JSON.stringify(Object.entries(db.attempts[String(db.latest_attempt)] || {}).sort()),
      `API ${JSON.stringify(counts)} ≠ DB ${JSON.stringify(db.attempts)}`);
    expect(db.executed_missing_duration === 0, 'süresi eksik yürütme var');
    const fails = list.filter((x) => x.status === 'FAIL').map((x) => ({ req: x.requirement_code, security: x.is_security_test,
      observed: x.observed_status, summary: (x.error_summary || '').split('\n')[0].slice(0, 160) }));
    return { api_counts: counts, db_methods_latest: db.methods_latest, fails, db_vendor: db.vendor };
  });

  await step('DEMO-08', 'Güvenlik bulguları: sınıflandırma, OWASP API 2023 ve bulguya özel öneri', async () => {
    await page.goto(`${FRONT}/analyses/${st.run}/findings`);
    await page.waitForTimeout(800);
    await shot(page, '09-guvenlik-bulgulari', 'Güvenlik bulguları: güven sınıfı, OWASP, kanıt ve öneri');
    const f = await api(tokenA, 'GET', `/api/analysis-runs/${st.run}/findings/`);
    const list = items(f.body);
    const behavioural = list.filter((x) => x.source === 'AUTH_TEST');
    expect(behavioural.some((x) => x.classification === 'VERIFIED' && x.owasp_category === 'API1:2023'),
      'DST-04 için VERIFIED API1 davranışsal bulgu yok');
    const byCls = list.reduce((o, x) => ({ ...o, [x.classification]: (o[x.classification] || 0) + 1 }), {});
    const db = probe('run', st.run);
    expect(db.duplicate_fingerprints === 0, 'yinelenen bulgu parmak izi');
    return { findings: list.length, by_classification: byCls, by_source: db.findings_by_source,
      behavioural: behavioural.map((x) => ({ rule: x.rule_id, owasp: x.owasp_category, cls: x.classification, title: x.title })),
      examples: list.slice(0, 6).map((x) => ({ rule: x.rule_id, cls: x.classification, severity: x.severity,
        owasp: x.owasp_category, recommendation: (x.recommendation || '').slice(0, 140) })) };
  });

  await step('DEMO-09', 'Sayfa yenilemede durum ve sonuçlar korunur', async () => {
    await page.goto(`${FRONT}/analyses/${st.run}/summary`);
    await page.reload();
    await page.waitForTimeout(1200);
    expect(!(await page.getByText('Oturum süreniz doldu').count()), 'oturum düştü');
    await shot(page, '10-ozet-yenileme-sonrasi', 'Analiz özeti (sayfa yenilendikten sonra; tamamlandı)');
    const r = await api(tokenA, 'GET', `/api/analysis-runs/${st.run}/`);
    expect(r.body.status === 'COMPLETED', `durum ${r.body.status}`);
    return { status: r.body.status, generated_test_count: r.body.generated_test_count };
  });

  await step('DEMO-10', 'Sahiplik yalıtımı: ikinci kullanıcı 404, anonim 401', async () => {
    const tokenB = await apiToken(B);
    const urls = [`/api/projects/${st.project}/`, `/api/analysis-runs/${st.run}/`, `/api/analysis-runs/${st.run}/ast/`,
      `/api/analysis-runs/${st.run}/executions/`, `/api/analysis-runs/${st.run}/findings/`,
      `/api/generated-tests/?analysis_run=${st.run}`, `/api/reference-requirements/?project=${st.project}`];
    const out = {};
    for (const u of urls) out[u.replace(/\d+/g, '{id}')] = (await api(tokenB, 'GET', u)).status;
    const anon = (await api(null, 'GET', `/api/analysis-runs/${st.run}/`)).status;
    expect(Object.values(out).every((s) => s === 404) && anon === 401, `B: ${JSON.stringify(out)} anonim: ${anon}`);
    return { user_b: out, anonymous: anon };
  });

  await step('DEMO-11', 'HYBRID + erişilemeyen Ollama + fallback: kural tabanlıya kontrollü geçiş açıkça gösterilir', async () => {
    st.hybrid = await startAnalysis(page, st.project, { method: 'HYBRID', provider: 'OLLAMA', fallback: true });
    const w = await watch(tokenA, st.hybrid, 'hybrid_fallback');
    const g = (await api(tokenA, 'GET', `/api/analysis-runs/${st.hybrid}/`)).body.generation || {};
    expect(g.fallback_applied === true && g.method_used === 'RULE_BASED', `fallback: ${JSON.stringify(g)}`);
    await page.goto(`${FRONT}/analyses/${st.hybrid}/summary`);
    await page.getByLabel('Üretim yöntemi ve model').waitFor({ timeout: 15000 });
    await shot(page, '11-hibrit-fallback', 'HYBRID istendi; sağlayıcı erişilemedi; kural tabanlı yedek kullanıldı (kayıtlı neden)');
    return { run: st.hybrid, final_status: w.final.status, method_requested: g.method_requested ?? null,
      method_used: g.method_used, fallback_applied: g.fallback_applied, provider_requested: g.provider_requested ?? null,
      model_requested: g.model_requested ?? null, llm_error_code: g.llm_error_code ?? null,
      note: 'Kontrollü sağlayıcı hatası (OLLAMA_BASE_URL kapalı port); gerçek LLM çağrısı yapılmadı' };
  });

  await step('CLEAN', 'Demo projeleri API ile silinir', async () => {
    const r = await api(tokenA, 'DELETE', `/api/projects/${st.project}/`);
    expect(r.status === 204, `silme ${r.status}`);
  });

  await browser.close();
  await stop(worker);
  await stop(backend);
  const out = {
    generated_at: new Date().toISOString(),
    commit: process.env.GITHUB_SHA || null,
    workflow_run: process.env.GITHUB_RUN_ID ? `${process.env.GITHUB_SERVER_URL}/${process.env.GITHUB_REPOSITORY}/actions/runs/${process.env.GITHUB_RUN_ID}` : null,
    environment: { ...environment, database: 'PostgreSQL (gerçek)', broker: 'Redis (gerçek)', worker: 'Celery (gerçek, solo)',
      browser: 'Chromium (Playwright)', llm: 'Gerçek LLM çağrısı yok (RULE_BASED + kontrollü sağlayıcı hatası)' },
    demo_project: 'experiments/h7_03_surprise_inputs/fixtures/destek_api (salt okunur)',
    reference: 'experiments/h7_03_surprise_inputs/references/destek_api.json (salt okunur)',
    passed: results.filter((r) => r.status === 'PASS').length,
    failed: results.filter((r) => r.status === 'FAIL').length,
    steps: results,
    screenshots: shotIndex,
    console_errors: consoleIssues.slice(0, 20),
  };
  const files = {
    'demo-sonuclari.json': out,
    'api-ornekleri.json': apiExamples,
    'ilerleme-anlik-goruntuleri.json': snapshotsOut,
  };
  for (const [name, data] of Object.entries(files)) {
    const text = JSON.stringify(data, null, 2);
    if (SECRETISH.test(text)) throw new Error(`${name}: sır benzeri değer içeriyor`);
    fs.writeFileSync(path.join(EVIDENCE, name), `${text}\n`);
  }
  log(`SONUÇ: ${out.passed} PASS / ${out.failed} FAIL; konsol hataları: ${consoleIssues.length}`);
  process.exit(out.failed ? 1 : 0);
})().catch(async (e) => {
  log(`ÖLÜMCÜL: ${e && e.stack}`);
  await stop(worker);
  await stop(backend);
  process.exit(2);
});
