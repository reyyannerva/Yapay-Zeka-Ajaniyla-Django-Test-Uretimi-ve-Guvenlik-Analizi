// H7-02 / #53 — Güvenlik analizi ve test yürütme MVP akışı, gerçek uçtan uca test.
// Gerçek Chromium + Vite + Django/DRF + PostgreSQL + Redis + Celery worker; API taklidi yok.
//
// ÖNEMLİ: Bu ortamda Docker daemon yoktur; sandbox KAPALI (SANDBOX_ENABLED=false) çalıştırılır. Bu test gerçek
// sandbox yürütmesini KANITLAMAZ; sandbox kapalıyken sistemin sahte sonuç üretmediğini, statik güvenlik
// taramasının (Bandit + Django checklist + AST) gerçek kayıt ürettiğini, API sözleşmesini ve sahipliği doğrular.
// Gerçek Docker kanıtı: backend/core/tests/test_h7_02_real_docker.py (TK_REAL_DOCKER=1).
'use strict';

const { chromium } = require('playwright');
const { spawn, execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../..');
const BACKEND = path.join(ROOT, 'backend');
const FRONT = process.env.E2E_FRONT_URL || 'http://localhost:5173';
const API = process.env.E2E_API_URL || 'http://127.0.0.1:8000';
const CREDS = JSON.parse(fs.readFileSync(process.env.E2E_CREDS, 'utf8'));
const PROBE = process.env.E2E_PROBE || path.join(ROOT, 'e2e/h5-03/db_probe.py');
const DEMO = path.join(ROOT, 'docs/demo/h5-06/demo-verileri');
const EVIDENCE = process.env.E2E_EVIDENCE || path.join(ROOT, 'docs/integration/h7-02/evidence');
const SHOTS = path.join(EVIDENCE, 'ekran-goruntuleri');
const WORK_DIR = process.env.E2E_WORK_DIR || fs.mkdtempSync(path.join(require('node:os').tmpdir(), 'e2e-'));
const backendEnv = { ...process.env, ...JSON.parse(process.env.E2E_BACKEND_ENV || '{}') };

fs.mkdirSync(SHOTS, { recursive: true });
const results = [];
const apiExamples = [];
const consoleIssues = [];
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
  worker = spawn('celery', ['-A', 'config', 'worker', '--pool=solo', '--loglevel=INFO', '-n', `h702e2e-${process.pid}@%h`,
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
  const res = await fetch(`${API}${url}`, { method,
    headers: { ...(token ? { authorization: `Bearer ${token}` } : {}), ...(body ? { 'content-type': 'application/json' } : {}) },
    body: body ? JSON.stringify(body) : undefined });
  let json = null;
  try { json = await res.json(); } catch { /* gövdesiz */ }
  const pattern = url.replace(/\/\d+\//g, '/{id}/');
  if (!apiExamples.some((e) => e.endpoint === pattern && e.method === method && e.status === res.status)) {
    const sample = Array.isArray(json) ? json.slice(0, 3) : json;
    apiExamples.push({ method, endpoint: pattern, status: res.status, authorization: token ? 'Bearer <redakte>' : 'yok', request: body ?? null, response: sample });
  }
  return { status: res.status, body: json };
}

async function newPage(browser) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 });
  const page = await ctx.newPage();
  page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') consoleIssues.push(`${m.type()}: ${m.text()}`); });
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
async function shot(page, name) {
  await page.waitForTimeout(300);
  await page.screenshot({ path: path.join(SHOTS, `${name}.png`), fullPage: true });
}

const SECRETISH = /(SECRET_KEY\s*=\s*['"][^'"]{8,}|gsk_[A-Za-z0-9]{20,}|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.|postgres(ql)?:\/\/[^:\s]+:[^@\s]+@|\/home\/|\/root\/|\/tmp\/tk-)/;

(async () => {
  const tag = Date.now().toString(36);
  const A = CREDS.A;
  const B = CREDS.B;
  const st = {};
  await startBackend();
  await startWorker();
  const browser = await chromium.launch();
  const page = await newPage(browser);
  activePage = page;

  await step('H702-01', 'Kullanıcı A demo projeyi + referans JSON\'u yükler, kural tabanlı analizi başlatır', async () => {
    await login(page, A);
    await page.goto(`${FRONT}/projects/new`);
    await page.getByLabel('Proje adı').fill(`H7-02 Güvenlik ${tag}`);
    await page.getByLabel('Proje arşivi').setInputFiles(path.join(DEMO, 'ornek-proje.zip'));
    await page.getByRole('button', { name: 'Projeyi yükle' }).click();
    await page.waitForURL(/\/projects\/\d+$/, { timeout: 20000 });
    st.projectId = Number(page.url().split('/').pop());
    await page.getByRole('button', { name: 'JSON yükle' }).click();
    await page.locator('input[type=file][accept*=json]').setInputFiles(path.join(DEMO, 'referans-gereksinimler.json'));
    await page.getByRole('button', { name: 'Doğrula ve kaydet' }).click();
    await page.getByRole('button', { name: 'REQ-ART-DELETE' }).waitFor({ timeout: 10000 });
    const form = page.getByRole('form', { name: 'Analiz başlat' });
    await form.getByLabel('Yöntem').selectOption('RULE_BASED');
    await form.getByRole('button', { name: 'Analiz başlat' }).click();
    await page.waitForURL(/\/analyses\/\d+(\/summary)?$/, { timeout: 15000 });
    st.runId = Number(page.url().match(/\/analyses\/(\d+)/)[1]);
    for (let i = 0; i < 240; i += 1) {
      const r = probe('run', st.runId);
      if (r.finished) { st.db = r; break; }
      await sleep(1000);
    }
    expect(st.db && st.db.status === 'GENERATED', `durum ${st.db && st.db.status}`);
    expect(st.db.test_executions === 0, 'sandbox kapalıyken TestExecution oluşmamalı');
    return { run: st.runId, status: st.db.status, generated_tests: st.db.generated_tests, test_executions: st.db.test_executions };
  });

  await step('H702-02', 'Detay: yürütme UNAVAILABLE (sahte yürütme yok); statik araçlar gerçek ve başarılı', async () => {
    st.token = await apiToken(A);
    const d = await api(st.token, 'GET', `/api/analysis-runs/${st.runId}/`);
    expect(d.status === 200, `detay ${d.status}`);
    const ex = d.body.execution;
    const sec = d.body.security;
    expect(ex && ex.state === 'UNAVAILABLE' && /Docker/.test(ex.message || ''), JSON.stringify(ex));
    expect(ex.eta_seconds === null && ex.counts === null, 'ETA/sayım uydurulmamalı');
    expect(sec && sec.tools.bandit.status === 'OK' && sec.tools.django_checklist.status === 'OK' && sec.tools.ast_access.status === 'OK',
      JSON.stringify(sec && sec.tools));
    expect(sec.total > 0 && !(sec.by_classification || {}).VERIFIED, `bulgu özeti ${JSON.stringify(sec)}`);
    return { execution: ex, security: sec };
  });

  await step('H702-03', 'Bulgular: OWASP yalnızca API 2023 veya null; sınıf/önem/güven ayrı; sır/host yolu yok; öneri var', async () => {
    const f = await api(st.token, 'GET', `/api/analysis-runs/${st.runId}/findings/`);
    expect(f.status === 200 && f.body.length > 0, `bulgular ${f.status}`);
    const raw = JSON.stringify(f.body);
    expect(!SECRETISH.test(raw), 'bulgu yanıtında sır/host yolu benzeri değer var');
    for (const x of f.body) {
      expect(x.owasp_category === null || /^API([1-9]|10):2023$/.test(x.owasp_category), `OWASP ${x.owasp_category}`);
      expect(['VERIFIED', 'POSSIBLE', 'UNCERTAIN'].includes(x.classification) && x.severity && 'confidence' in x, x.rule_id);
      expect(!x.file_path.startsWith('/') && !x.file_path.includes('..'), `yol ${x.file_path}`);
      expect(x.classification !== 'VERIFIED', 'sandbox olmadan VERIFIED bulgu olmamalı');
    }
    const rules = f.body.map((x) => x.rule_id);
    expect(rules.includes('DEBUG_ENABLED') && rules.includes('SECRET_KEY_HARDCODED'), rules.join());
    // H7-02 tekilleştirme: aynı satırdaki Bandit B105 ve checklist SECRET_KEY bulgusu tek kayıtta, iki kaynakla.
    const secret = f.body.find((x) => x.rule_id === 'SECRET_KEY_HARDCODED');
    expect(secret.sources.includes('BANDIT') && secret.sources.includes('DJANGO_CHECKLIST'), `SECRET_KEY kaynakları ${secret.sources}`);
    expect(f.body.every((x) => !x.recommendation_key || x.recommendation), 'öneri metni eksik');
    const verified = await api(st.token, 'GET', `/api/analysis-runs/${st.runId}/findings/?classification=VERIFIED`);
    const bad = await api(st.token, 'GET', `/api/analysis-runs/${st.runId}/findings/?severity=CRITICAL`);
    expect(verified.status === 200 && verified.body.length === 0, 'VERIFIED filtresi');
    expect(bad.status === 400 && bad.body.code === 'validation_error' && typeof bad.body.detail === 'string', JSON.stringify(bad.body));
    return { findings: f.body.length, rules: [...new Set(rules)].sort(), sources: [...new Set(f.body.flatMap((x) => x.sources))].sort() };
  });

  await step('H702-04', 'Sandbox kapalı: POST execute 503 sandbox_unavailable; durum ve DB değişmez; gövde parametresi 400', async () => {
    const r = await api(st.token, 'POST', `/api/analysis-runs/${st.runId}/execute/`);
    expect(r.status === 503 && r.body.code === 'sandbox_unavailable' && r.body.request_id, JSON.stringify(r.body));
    const body = await api(st.token, 'POST', `/api/analysis-runs/${st.runId}/execute/`, { image: 'alpine', command: ['sh'] });
    expect(body.status === 400 && body.body.code === 'validation_error', JSON.stringify(body.body));
    const db = probe('run', st.runId);
    expect(db.status === 'GENERATED' && db.test_executions === 0, JSON.stringify(db));
    const ex = await api(st.token, 'GET', `/api/analysis-runs/${st.runId}/executions/`);
    expect(ex.status === 200 && ex.body.length === 0, 'yürütme satırı olmamalı');
    return { execute: r.body.code, executions: ex.body.length };
  });

  await step('H702-05', 'Arayüz: Sonuçlar sekmesi sandbox nedenini söyler, PASS/FAIL göstermez', async () => {
    await page.goto(`${FRONT}/analyses/${st.runId}/results`);
    await page.getByText('Testler henüz çalıştırılmadı').first().waitFor({ timeout: 15000 });
    await page.getByText(/bu ortamda kullanılamıyor/).first().waitFor();
    expect(!(await page.getByText('Geçti', { exact: true }).count()) && !(await page.getByText('Kaldı', { exact: true }).count()), 'sahte sonuç');
    await shot(page, '01-sonuclar-sandbox-yok');
  });

  await step('H702-06', 'Arayüz: Güvenlik bulguları gerçek kayıtlardan; araç durumları, OWASP ve öneri gösterilir', async () => {
    await page.goto(`${FRONT}/analyses/${st.runId}/findings`);
    await page.getByText('Araç durumları').first().waitFor({ timeout: 15000 });
    await page.getByText(/DEBUG açık \(literal True\)/).first().waitFor();
    await page.getByText(/OWASP API 2023: API8:2023/).first().waitFor();
    await page.getByText(/Öneri:/).first().waitFor();
    await shot(page, '02-guvenlik-bulgulari');
  });

  await step('H702-07', 'Kullanıcı B, A\'nın bulgu/yürütme/execute uçlarına erişemez (404); anonim 401', async () => {
    const tb = await apiToken(B);
    const out = {};
    for (const [m, u] of [['GET', 'findings'], ['GET', 'executions'], ['POST', 'execute']]) {
      const r = await api(tb, m, `/api/analysis-runs/${st.runId}/${u}/`);
      expect(r.status === 404 && r.body.code === 'not_found', `${u}: ${r.status}`);
      out[u] = r.status;
    }
    const anon = await api(null, 'GET', `/api/analysis-runs/${st.runId}/findings/`);
    expect(anon.status === 401, `anonim ${anon.status}`);
    return { ...out, anonymous: anon.status };
  });

  await step('CLEAN', 'E2E projesi API ile silinir', async () => {
    const r = await api(st.token, 'DELETE', `/api/projects/${st.projectId}/`);
    expect(r.status === 204, `silme ${r.status}`);
  });

  await browser.close();
  await stop(worker);
  await stop(backend);
  const relevant = consoleIssues.filter((m) => !/status of (400|401|403|404|409|503)/.test(m));
  const out = {
    generated_at: new Date().toISOString(),
    environment: { database: 'PostgreSQL (gerçek)', broker: 'Redis (gerçek, geçici)', worker: 'Celery (gerçek, solo)',
      browser: 'Chromium (Playwright)', sandbox: 'KAPALI — Docker daemon bu ortamda yok; gerçek sandbox yürütmesi bu testte YOK',
      llm: 'Kullanılmadı (RULE_BASED)' },
    passed: results.filter((r) => r.status === 'PASS').length,
    failed: results.filter((r) => r.status === 'FAIL').length,
    results,
    console_issues: relevant,
  };
  fs.writeFileSync(path.join(EVIDENCE, 'e2e-sonuclari.json'), `${JSON.stringify(out, null, 2)}\n`);
  fs.writeFileSync(path.join(EVIDENCE, 'api-ornekleri.json'), `${JSON.stringify(apiExamples, null, 2)}\n`);
  log(`\nSONUÇ: ${out.passed} PASS / ${out.failed} FAIL; konsol sorunları: ${relevant.length}`);
  process.exit(out.failed === 0 && relevant.length === 0 ? 0 : 1);
})().catch(async (e) => {
  log(`BEKLENMEYEN HATA: ${e.stack || e}`);
  await stop(worker);
  await stop(backend);
  process.exit(2);
});
