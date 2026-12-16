// H7-01 / #52 — Frontend–Backend–AI uçtan uca MVP entegrasyon testi.
// Gerçek tarayıcı (Chromium) + Vite frontend + Django/DRF + PostgreSQL + Redis + Celery worker. API yolları taklit
// EDİLMEZ. Analiz sonuçları gerçek worker tarafından üretilir; test YÜRÜTMESİ (H7-02) bu sürümde yoktur ve bu test
// yürütme/bulgu sonucu varmış gibi davranmaz. Çalıştırma: bash e2e/h7-01/run.sh (ayrıntı: e2e/h7-01/README.md).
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
const EVIDENCE = process.env.E2E_EVIDENCE || path.join(ROOT, 'docs/integration/h7-01/evidence');
const SHOTS = path.join(EVIDENCE, 'ekran-goruntuleri');
const BASE_ENV = JSON.parse(process.env.E2E_BACKEND_ENV || '{}');
const REAL_GROQ = process.env.E2E_REAL_GROQ === '1';
// AC05: gerçek, yerel Ollama sunucusu (anahtar gerektirmez; ücretli çağrı yok). Model sunucu izin listesindedir.
const REAL_OLLAMA = process.env.E2E_REAL_OLLAMA === '1';
const OLLAMA_URL = process.env.E2E_OLLAMA_URL || 'http://127.0.0.1:11434';
const OLLAMA_MODEL = process.env.E2E_OLLAMA_MODEL || '';
const WORK_DIR = process.env.E2E_WORK_DIR || fs.mkdtempSync(path.join(require('node:os').tmpdir(), 'e2e-'));

fs.mkdirSync(SHOTS, { recursive: true });

const results = [];
const apiExamples = [];
const consoleIssues = [];
let backendEnv = { ...process.env, ...BASE_ENV };
let backend = null;
let worker = null;
let activePage = null; // hata anında tanı için ekran görüntüsü alınan sayfa

// ---------------------------------------------------------------- yardımcılar
const log = (m) => process.stdout.write(`${m}\n`);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
function expect(condition, message) {
  if (!condition) throw new Error(message);
}

async function step(id, title, fn) {
  const started = Date.now();
  try {
    const detail = await fn();
    results.push({ id, title, status: 'PASS', detail: detail ?? null, ms: Date.now() - started });
    log(`PASS ${id} ${title}`);
  } catch (error) {
    let where = '';
    if (activePage) {
      where = ` [url: ${activePage.url()}]`;
      await activePage.screenshot({ path: path.join(WORK_DIR, `fail-${id}.png`), fullPage: true }).catch(() => {});
    }
    results.push({ id, title, status: 'FAIL', detail: `${String(error && error.message ? error.message : error).split('\n')[0]}${where}`, ms: Date.now() - started });
    log(`FAIL ${id} ${title}: ${error && error.message}`);
  }
}

function probe(...args) {
  const out = execFileSync('python', [PROBE, ...args.map(String)], { cwd: BACKEND, env: backendEnv, encoding: 'utf8' });
  return JSON.parse(out.trim().split('\n').pop());
}

function startBackend() {
  backend = spawn('python', ['manage.py', 'runserver', '127.0.0.1:8000', '--noreload'], {
    cwd: BACKEND, env: backendEnv, stdio: ['ignore', 'ignore', 'pipe'],
  });
  backend.stderr.on('data', () => {});
}
async function waitForBackend() {
  for (let i = 0; i < 60; i += 1) {
    try {
      if ((await fetch(`${API}/api/auth/me/`)).status === 401) return;
    } catch { /* henüz açılmadı */ }
    await sleep(500);
  }
  throw new Error('backend başlamadı');
}
async function stopBackend() {
  if (!backend) return;
  const b = backend;
  backend = null;
  b.kill('SIGTERM');
  await new Promise((r) => { b.once('exit', r); setTimeout(r, 10000); });
}

async function startWorker() {
  if (worker) return;
  const logPath = path.join(WORK_DIR, 'celery-worker.log');
  worker = spawn('celery', ['-A', 'config', 'worker', '--pool=solo', '--loglevel=INFO', '-n', `h7e2e-${process.pid}@%h`,
    '--without-gossip', '--without-mingle', '--without-heartbeat'], {
    cwd: BACKEND, env: backendEnv, stdio: ['ignore', fs.openSync(logPath, 'a'), 'pipe'],
  });
  let ready = false;
  worker.stderr.on('data', (chunk) => {
    fs.appendFileSync(logPath, chunk);
    if (/\bready\./.test(String(chunk))) ready = true;
  });
  for (let i = 0; i < 120 && !ready; i += 1) {
    if (worker.exitCode !== null) throw new Error(`Celery worker başlamadı (çıkış ${worker.exitCode})`);
    await sleep(250);
  }
  if (!ready) throw new Error('Celery worker 30 sn içinde hazır olmadı');
}
async function stopWorker() {
  if (!worker) return;
  const w = worker;
  worker = null;
  if (w.exitCode !== null) return;
  w.kill('SIGTERM');
  await new Promise((r) => { w.once('exit', r); setTimeout(r, 10000); });
}

async function waitRunFinished(runId, timeoutMs = 240000) {
  const started = Date.now();
  for (;;) {
    const run = probe('run', runId);
    if (!run.exists || run.finished) return run;
    if (Date.now() - started > timeoutMs) throw new Error(`analiz ${runId} ${timeoutMs} ms içinde bitmedi: ${run.status}`);
    await sleep(1000);
  }
}

// Doğrudan API çağrıları (yetki ve sözleşme denetimleri için). Token yalnızca bellekte tutulur.
async function apiToken(user) {
  const res = await fetch(`${API}/api/auth/login/`, {
    method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ username: user.username, password: user.password }),
  });
  expect(res.status === 200, `API girişi ${res.status}`);
  return (await res.json()).access;
}
async function api(token, method, url, body) {
  const res = await fetch(`${API}${url}`, {
    method,
    headers: { ...(token ? { authorization: `Bearer ${token}` } : {}), ...(body ? { 'content-type': 'application/json' } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  let json = null;
  try { json = await res.json(); } catch { /* gövdesiz */ }
  return { status: res.status, body: json };
}

const SENSITIVE = /^(access|refresh|password|new_password|token|uid|api_key)$/;
function redact(value) {
  if (Array.isArray(value)) return value.map(redact);
  if (value && typeof value === 'object') {
    return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, SENSITIVE.test(k) ? '<redakte>' : redact(v)]));
  }
  return value;
}
// Örnek kayıtlarda kod gövdesi kısaltılır (kanıt dosyası okunur kalsın).
function trimCode(value) {
  if (Array.isArray(value)) return value.map(trimCode);
  if (value && typeof value === 'object') {
    return Object.fromEntries(Object.entries(value).map(([k, v]) => [k,
      /code$/.test(k) && typeof v === 'string' && v.length > 600 ? `${v.slice(0, 600)}\n… (${v.length} karakter; kısaltıldı)` : trimCode(v)]));
  }
  return value;
}

const RECORDED = /^\/api\/(analysis-runs|generated-tests|projects\/\d+\/reference-requirements)/;
function recordApi(page) {
  page.on('response', async (response) => {
    const request = response.request();
    const url = new URL(request.url());
    if (!RECORDED.test(url.pathname)) return;
    try {
      const status = response.status();
      const pattern = url.pathname.replace(/\/\d+\//g, '/{id}/');
      const key = `${request.method()} ${pattern} ${status}`;
      if (apiExamples.some((e) => e.key === key)) return;
      let requestBody = null;
      if (request.postData()) {
        try { requestBody = redact(JSON.parse(request.postData())); } catch { requestBody = '<JSON değil>'; }
      }
      let responseBody = null;
      try { responseBody = trimCode(redact(await response.json())); } catch { responseBody = null; }
      apiExamples.push({ key, method: request.method(), endpoint: pattern + (url.search ? url.search.replace(/=[^&]+/g, '=…') : ''),
        status, authorization: request.headers().authorization ? 'Bearer <redakte>' : 'yok', request: requestBody, response: responseBody });
    } catch { /* sayfa kapanırken gelen olaylar yok sayılır */ }
  });
}

async function newPage(browser, viewport = { width: 1440, height: 900 }) {
  const context = await browser.newContext({ viewport, deviceScaleFactor: 2 });
  const page = await context.newPage();
  page.on('console', (m) => {
    if (m.type() === 'error' || m.type() === 'warning') consoleIssues.push(`${m.type()}: ${m.text()}`);
  });
  page.on('pageerror', (e) => consoleIssues.push(`pageerror: ${e.message}`));
  recordApi(page);
  return page;
}

async function login(page, user) {
  await page.goto('about:blank');
  await page.goto(`${FRONT}/login`);
  await page.getByLabel('Kullanıcı adı').fill(user.username);
  await page.getByLabel('Parola').fill(user.password);
  await page.getByRole('button', { name: 'Giriş yap' }).click();
  await page.waitForURL(/\/dashboard$/, { timeout: 15000 });
}
async function logout(page) {
  await page.getByRole('button', { name: /Kullanıcı menüsü/ }).click();
  await page.getByRole('menuitem', { name: /Çıkış yap/ }).click();
  await page.waitForURL(/\/login$/);
}

async function shot(page, name, locator) {
  await page.waitForTimeout(300);
  const file = path.join(SHOTS, `${name}.png`);
  if (locator) await locator.screenshot({ path: file });
  else await page.screenshot({ path: file, fullPage: true });
}

async function uploadProject(page, name) {
  await page.goto(`${FRONT}/projects/new`);
  await page.getByLabel('Proje adı').fill(name);
  await page.getByLabel('Proje arşivi').setInputFiles(path.join(DEMO, 'ornek-proje.zip'));
  await page.getByRole('button', { name: 'Projeyi yükle' }).click();
  await page.waitForURL(/\/projects\/\d+$/, { timeout: 20000 });
  return Number(page.url().split('/').pop());
}

const startForm = (page) => page.getByRole('form', { name: 'Analiz başlat' });
async function startAnalysis(page, projectId, { method, provider, model, fallback = true }) {
  await page.goto(`${FRONT}/projects/${projectId}`);
  const form = startForm(page);
  await form.getByLabel('Yöntem').selectOption(method);
  if (provider) await form.getByLabel('LLM sağlayıcı').selectOption(provider);
  if (model) await form.getByLabel('Model', { exact: true }).selectOption(model);
  const box = form.getByLabel('Birincil model erişilemezse yedeğe (fallback) geçilsin');
  if (fallback) await box.check(); else await box.uncheck();
  await form.getByRole('button', { name: 'Analiz başlat' }).click();
}
async function startedRunId(page) {
  await page.waitForURL(/\/analyses\/\d+(\/summary)?$/, { timeout: 15000 });
  return Number(page.url().match(/\/analyses\/(\d+)/)[1]);
}
const summary = (page) => page.getByRole('region', { name: 'Analiz özeti' });
const genPanel = (page) => page.getByLabel('Üretim yöntemi ve model');

// İstemci tarafı gezinme: tam sayfa yüklemesi (ve refresh token rotasyonu) olmadan rota değiştirir.
async function nav(page, to) {
  await page.evaluate((p) => {
    window.history.pushState({}, '', p);
    window.dispatchEvent(new PopStateEvent('popstate'));
  }, to);
  await page.waitForTimeout(300);
}

async function overflowAt(page) {
  return page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
}

// ---------------------------------------------------------------- senaryolar
(async () => {
  const tag = Date.now().toString(36);
  const A = CREDS.A;
  const B = CREDS.B;
  const state = {};

  startBackend();
  await waitForBackend();
  const browser = await chromium.launch();

  await step('ENV-1', 'Backend PostgreSQL kullanır; Celery broker (Redis) erişilebilir', async () => {
    const info = probe('backend');
    const broker = probe('broker');
    expect(info.vendor === 'postgresql' && broker.reachable && broker.transport === 'redis', JSON.stringify({ info, broker }));
    return { ...info, broker };
  });

  const page = await newPage(browser);
  activePage = page;
  await step('MVP-01', 'Gerçek kullanıcı A ile giriş', async () => {
    await login(page, A);
  });

  // ---- Referans yokken analiz başlatılamaz ----
  await step('MVP-02', 'Gerçek ZIP yüklenir; referans gereksinimi yokken analiz 400 ile reddedilir, kayıt oluşmaz', async () => {
    state.noRefProject = await uploadProject(page, `H7 Referanssız ${tag}`);
    await startAnalysis(page, state.noRefProject, { method: 'RULE_BASED' });
    const alert = startForm(page).getByRole('alert');
    await alert.waitFor({ timeout: 10000 });
    const text = await alert.innerText();
    expect(/referans/i.test(text), `uyarı: ${text}`);
    await shot(page, '02-referans-eksik-uyarisi', page.getByRole('form', { name: 'Analiz başlat' }));
    const db = probe('project', state.noRefProject);
    expect(db.analysis_runs === 0, JSON.stringify(db));
    return { alert: text, analysis_runs: db.analysis_runs };
  });

  // ---- Ana proje: ZIP + bağımsız referans JSON ----
  await step('MVP-03', 'Demo ZIP + bağımsız referans JSON (5 HTTP metodu) yüklenir ve PostgreSQL\'e yazılır', async () => {
    state.projectId = await uploadProject(page, `H7 Mağaza API ${tag}`);
    await page.getByRole('button', { name: 'JSON yükle' }).click();
    await page.locator('input[type=file][accept*=json]').setInputFiles(path.join(DEMO, 'referans-gereksinimler.json'));
    await page.getByRole('button', { name: 'Doğrula ve kaydet' }).click();
    await page.getByRole('button', { name: 'REQ-ART-DELETE' }).waitFor({ timeout: 10000 });
    const db = probe('requirements', state.projectId);
    const methods = [...new Set(db.items.map((i) => i.method))].sort();
    expect(db.items.length === 5 && methods.join() === 'DELETE,GET,PATCH,POST,PUT', JSON.stringify(methods));
    return { requirements: db.items.map((i) => `${i.method} ${i.code}`) };
  });

  await step('MVP-04', 'Model seçimi sunucu izin listesinden gelir; anahtar/adres dönmez; izinsiz model API\'de 400', async () => {
    const token = await apiToken(A);
    const opts = await api(token, 'GET', '/api/analysis-runs/generation-options/');
    expect(opts.status === 200, `options ${opts.status}`);
    const raw = JSON.stringify(opts.body);
    expect(!/api_key|base_url|http:\/\/|https:\/\//i.test(raw), 'seçeneklerde anahtar/adres olmamalı');
    const groq = opts.body.providers.find((p) => p.provider === 'GROQ');
    const ollama = opts.body.providers.find((p) => p.provider === 'OLLAMA');
    expect(groq && groq.configured === false && ollama && ollama.configured === true, raw);
    await page.goto(`${FRONT}/projects/${state.projectId}`);
    const form = startForm(page);
    await form.getByLabel('Yöntem').selectOption('HYBRID');
    await form.getByLabel('LLM sağlayıcı').selectOption('GROQ');
    const uiModels = await form.getByLabel('Model', { exact: true }).locator('option').allTextContents();
    expect(JSON.stringify(uiModels) === JSON.stringify(groq.models), `UI modelleri ${uiModels} ≠ ${groq.models}`);
    await form.getByRole('note').getByText(/sunucuda yapılandırılmamış/).waitFor();
    await shot(page, '01-yontem-ve-model-secimi', form);
    const bad = await api(token, 'POST', '/api/analysis-runs/', { project: state.projectId, method: 'DIRECT_LLM',
      llm_provider: 'GROQ', llm_model: 'izinsiz-model-xyz', fallback_enabled: true });
    expect(bad.status === 400 && bad.body && bad.body.llm_model, `izinsiz model: ${bad.status} ${JSON.stringify(bad.body)}`);
    expect(probe('project', state.projectId).analysis_runs === 0, 'izinsiz model kaydı oluşmamalı');
    return { providers: opts.body.providers.map((p) => ({ provider: p.provider, models: p.models, configured: p.configured })),
      invalid_model_status: bad.status };
  });

  await step('MVP-05', 'Yapılandırılmamış sağlayıcı + fallback kapalı: sunucu reddeder (503), arayüz güvenli mesaj gösterir', async () => {
    await startAnalysis(page, state.projectId, { method: 'DIRECT_LLM', provider: 'GROQ', model: 'openai/gpt-oss-120b', fallback: false });
    const alert = startForm(page).getByRole('alert');
    await alert.waitFor({ timeout: 10000 });
    const text = await alert.innerText();
    expect(!/Traceback|api_key|GROQ_API_KEY|llm_provider_unavailable/.test(text), `ham hata sızdı: ${text}`);
    expect(probe('project', state.projectId).analysis_runs === 0, 'reddedilen istek kayıt oluşturmamalı');
    return { alert: text };
  });

  // ---- Kural tabanlı ana akış: kuyruk → polling → GENERATED ----
  const pollHits = [];
  page.on('response', (r) => {
    const m = new URL(r.url()).pathname.match(/^\/api\/analysis-runs\/(\d+)\/$/);
    if (m && r.request().method() === 'GET') pollHits.push({ id: Number(m[1]), t: Date.now() });
  });
  let posts = 0;
  page.on('request', (r) => {
    if (r.method() === 'POST' && new URL(r.url()).pathname === '/api/analysis-runs/') posts += 1;
  });

  await step('MVP-06', 'Kural tabanlı analiz başlatılır; worker yokken gerçek QUEUED durumu görünür', async () => {
    await startAnalysis(page, state.projectId, { method: 'RULE_BASED' });
    state.runId = await startedRunId(page);
    await summary(page).getByText('Kuyrukta').first().waitFor({ timeout: 10000 });
    const db = probe('run', state.runId);
    expect(db.status === 'QUEUED' && db.has_celery_task_id && db.snapshot_codes.length === 5, JSON.stringify(db));
    await shot(page, '03-analiz-kuyrukta');
    return db;
  });

  await step('MVP-07', 'Aktif analiz varken ikinci başlatma 409; arayüz devam eden analize bağlantı verir', async () => {
    const before = posts;
    await startAnalysis(page, state.projectId, { method: 'RULE_BASED' });
    const link = startForm(page).getByRole('link', { name: 'Devam eden analizi görüntüle' });
    await link.waitFor({ timeout: 10000 });
    await shot(page, '04-mukerrer-analiz-409', startForm(page));
    expect(posts - before === 1, `tek tıklamada ${posts - before} POST`);
    expect(probe('project', state.projectId).analysis_runs === 1, 'ikinci analiz oluşmamalı');
  });

  await step('MVP-08', 'Gerçek worker çalışır; özet sayfası yenilenmeden polling ile GENERATED olur; polling durur', async () => {
    await page.goto(`${FRONT}/analyses/${state.runId}/summary`);
    await summary(page).getByText('Kuyrukta').first().waitFor();
    const startHits = pollHits.filter((h) => h.id === state.runId).length;
    await startWorker();
    await summary(page).getByText('Testler üretildi (çalıştırılmadı)').first().waitFor({ timeout: 240000 });
    const hitsAtTerminal = pollHits.filter((h) => h.id === state.runId).length;
    expect(hitsAtTerminal - startHits >= 1, 'durum değişikliği polling isteği olmadan görünmemeli');
    await page.waitForTimeout(7000); // 2 polling aralığından uzun
    const hitsAfter = pollHits.filter((h) => h.id === state.runId).length;
    expect(hitsAfter === hitsAtTerminal, `uç durumdan sonra polling sürdü: ${hitsAfter - hitsAtTerminal}`);
    const db = probe('run', state.runId);
    const g = db.generation || {};
    expect(db.status === 'GENERATED' && db.generated_tests > 0 && db.test_executions === 0 && g.method_used === 'RULE_BASED'
      && g.fallback_applied === false, JSON.stringify(db));
    await genPanel(page).getByText('Dil modeli kullanılmadı').waitFor();
    const stages = page.getByRole('list', { name: 'Üretim, doğrulama ve yürütme aşamaları' });
    const exec = await stages.locator('[data-stage="execution"]').getAttribute('data-state');
    expect(exec === 'not_available', `yürütme aşaması ${exec}`);
    await shot(page, '05-analiz-ozeti-uretildi');
    return { status: db.status, generated_tests: db.generated_tests, test_executions: db.test_executions,
      poll_requests_during_run: hitsAtTerminal - startHits, poll_requests_after_terminal: hitsAfter - hitsAtTerminal };
  });

  await step('MVP-09', 'AST ekranı gerçek kaynak kod analizini gösterir: 5 HTTP metodu, view, kimlik doğrulama/yetkilendirme', async () => {
    const token = await apiToken(A);
    const ast = await api(token, 'GET', `/api/analysis-runs/${state.runId}/ast/`);
    expect(ast.status === 200 && ast.body.available, `ast ${ast.status}`);
    const methods = [...new Set(ast.body.operations.map((o) => o.http_method))].sort();
    expect(methods.join() === 'DELETE,GET,PATCH,POST,PUT', `metotlar ${methods}`);
    await page.goto(`${FRONT}/analyses/${state.runId}/endpoints`);
    const section = page.getByRole('region', { name: 'Kaynak kod analizi' });
    await section.waitFor();
    await section.getByText(`${ast.body.operations.length} / ${ast.body.operations.length} işlem gösteriliyor`).waitFor();
    await section.getByText('ArticleViewSet').first().waitFor();
    await section.getByText('IsAuthenticatedOrReadOnly').first().waitFor();
    await shot(page, '06-ast-bes-metot');
    await section.getByRole('group', { name: 'HTTP metodu' }).getByRole('button', { name: /^DELETE/ }).click();
    const del = ast.body.operations.filter((o) => o.http_method === 'DELETE').length;
    await section.getByText(`${del} / ${ast.body.operations.length} işlem gösteriliyor`).waitFor();
    await shot(page, '07-ast-metot-filtresi');
    return { operations: ast.body.operations.length, methods, status: ast.body.status,
      settings_findings: ast.body.settings_findings.length, unresolved: ast.body.unresolved.length };
  });

  await step('MVP-10', 'Üretilen Pytest kodu ve doğrulama bilgisi gösterilir; yürütme "Çalıştırılmadı"', async () => {
    await page.goto(`${FRONT}/analyses/${state.runId}/tests`);
    const list = page.getByRole('list', { name: 'Üretilen testler' });
    await list.waitFor({ timeout: 15000 });
    const count = await list.getByRole('button').count();
    expect(count === probe('run', state.runId).generated_tests, `listede ${count} test`);
    await list.getByRole('button').first().click();
    const detail = page.getByRole('region', { name: 'Test ayrıntısı' });
    await detail.getByText(/def test_/).first().waitFor({ timeout: 10000 });
    await detail.getByText('Yürütmeye hazır').first().waitFor();
    await detail.getByText('Çalıştırılmadı').first().waitFor();
    await shot(page, '08-uretilen-pytest-kodu');
    return { listed_tests: count };
  });

  await step('MVP-11', 'Yürütme/bulgu/rapor sekmeleri sahte sonuç göstermez (H7-02: sandbox kapalı nedeni açıkça belirtilir)', async () => {
    await page.goto(`${FRONT}/analyses/${state.runId}/results`);
    await page.getByText('Testler henüz çalıştırılmadı').first().waitFor();
    await shot(page, '09-yurutme-henuz-yok');
    await page.goto(`${FRONT}/analyses/${state.runId}/findings`);
    // H7-02 / #53: statik güvenlik taraması gerçek kayıttır; araç durumları gösterilir (örnek bulgu yok).
    await page.getByText('Araç durumları').first().waitFor();
    await page.goto(`${FRONT}/analyses/${state.runId}/report`);
    // PDQ-REPORT (İST-09): rapor sekmesi gerçek rapor servisine bağlıdır. Hazır/sahte rapor yoktur; yalnızca bölüm
    // seçimi ve boş rapor listesi görünür. Bölüm açıklamasındaki "PASS / FAIL / ERROR / TIMEOUT ayrıntıları" metni bir
    // sonuç değil, bölüm tanımıdır; onun dışında PASS/FAIL görünmemelidir.
    const raporlama = page.getByRole('region', { name: 'Raporlama' });
    await raporlama.waitFor();
    await raporlama.getByText('Bu analiz için henüz rapor oluşturulmadı').waitFor();
    const metin = (await raporlama.innerText()).replace('PASS / FAIL / ERROR / TIMEOUT ayrıntıları', '');
    expect(!/\b(PASS|FAIL)\b/.test(metin), 'gerçek yürütme olmadan PASS/FAIL gösterilmemeli');
  });

  await step('MVP-12', 'Sayfa yenilemede sonuçlar backend\'den yeniden okunur; yeni analiz (POST) oluşmaz', async () => {
    const before = posts;
    // Not: tam sayfa yüklemesi açılışta refresh token'ı döndürür (rotation + kara liste). Önceki yükleme bitmeden
    // yenilemek eski token'ı yeniden gönderir; bu nedenle her yenileme sayfa yüklendikten sonra yapılır
    // (bilinen sınırlama: docs/integration/h7-01/devir-notlari.md).
    await page.goto(`${FRONT}/analyses/${state.runId}/tests`);
    await page.getByRole('list', { name: 'Üretilen testler' }).waitFor({ timeout: 15000 });
    await page.waitForLoadState('networkidle');
    await page.reload();
    await page.getByRole('list', { name: 'Üretilen testler' }).waitFor({ timeout: 15000 });
    await page.waitForLoadState('networkidle');
    await nav(page, `/analyses/${state.runId}/summary`);
    await summary(page).waitFor();
    await page.waitForLoadState('networkidle');
    await page.reload();
    await summary(page).getByText('Testler üretildi (çalıştırılmadı)').first().waitFor();
    expect(posts === before, `yenilemede ${posts - before} POST`);
    expect(probe('project', state.projectId).analysis_runs === 1, 'yenileme yeni analiz oluşturmamalı');
  });

  // ---- LLM istenir, sağlayıcı yapılandırılmamış → fallback açıkça gösterilir ----
  await step('MVP-13', 'HYBRID + yapılandırılmamış Groq + fallback açık: kural tabanlı fallback kaydedilir ve gösterilir', async () => {
    await startAnalysis(page, state.projectId, { method: 'HYBRID', provider: 'GROQ', model: 'openai/gpt-oss-120b', fallback: true });
    state.fallbackRun = await startedRunId(page);
    await page.goto(`${FRONT}/analyses/${state.fallbackRun}/summary`);
    await summary(page).getByText('Testler üretildi (çalıştırılmadı)').first().waitFor({ timeout: 240000 });
    const db = probe('run', state.fallbackRun);
    const g = db.generation || {};
    expect(db.status === 'GENERATED' && g.method_requested === 'HYBRID' && g.method_used === 'RULE_BASED' && g.fallback_applied === true,
      JSON.stringify(db));
    const panel = genPanel(page);
    await panel.getByText('Uygulandı').waitFor();
    await panel.getByText(/bu testler LLM çıktısı değildir/).waitFor();
    const usedText = await panel.innerText();
    expect(!/Kullanılan sağlayıcı \/ model\s*Groq/.test(usedText), 'fallback koşusunda Groq "kullanılan" gösterilmemeli');
    await shot(page, '10-fallback-acikca-gosterilir');
    return { generation: g };
  });

  // ---- Erişilemeyen sağlayıcı + fallback kapalı → FAILED ----
  await step('MVP-14', 'DIRECT_LLM + erişilemeyen Ollama + fallback kapalı: analiz FAILED; güvenli mesaj ve hata kodu', async () => {
    const ollamaModel = (await api(await apiToken(A), 'GET', '/api/analysis-runs/generation-options/'))
      .body.providers.find((p) => p.provider === 'OLLAMA').default_model;
    await startAnalysis(page, state.projectId, { method: 'DIRECT_LLM', provider: 'OLLAMA', model: ollamaModel, fallback: false });
    state.failedRun = await startedRunId(page);
    await page.goto(`${FRONT}/analyses/${state.failedRun}/summary`);
    const db = await waitRunFinished(state.failedRun);
    expect(db.status === 'FAILED' && db.error_code && db.generated_tests === 0, JSON.stringify(db));
    await summary(page).getByText(`Hata kodu: ${db.error_code}`).waitFor({ timeout: 15000 });
    const text = await summary(page).innerText();
    expect(!/Traceback|127\.0\.0\.1|Connection refused|litellm/i.test(text), 'ham sağlayıcı hatası sızdı');
    await shot(page, '11-basarisiz-analiz');
    return { status: db.status, error_code: db.error_code };
  });

  // ---- Yetkisiz erişim ----
  await step('MVP-15', 'Kullanıcı B, A\'nın analizine/AST\'ine/testlerine erişemez (404); anonim 401', async () => {
    const tokenB = await apiToken(B);
    const ast = await api(tokenB, 'GET', `/api/analysis-runs/${state.runId}/ast/`);
    const run = await api(tokenB, 'GET', `/api/analysis-runs/${state.runId}/`);
    const tests = await api(tokenB, 'GET', `/api/generated-tests/?analysis_run=${state.runId}`);
    const anon = await api(null, 'GET', `/api/analysis-runs/${state.runId}/ast/`);
    expect(ast.status === 404 && run.status === 404 && anon.status === 401, `ast=${ast.status} run=${run.status} anon=${anon.status}`);
    // H7-05 (H703-OWN-01): başkasının analiziyle filtreleme 404 döner (önceden 200 + boş liste).
    expect(tests.status === 404 && !Array.isArray(tests.body) && !(tests.body && tests.body.results),
      `B, A testlerini filtreledi: ${tests.status} ${JSON.stringify(tests.body).slice(0, 200)}`);
    const pageB = await newPage(browser);
    await login(pageB, B);
    await pageB.goto(`${FRONT}/analyses/${state.runId}/endpoints`);
    await pageB.getByText('Analiz bulunamadı').waitFor({ timeout: 10000 });
    expect(!(await pageB.getByText('ArticleViewSet').count()), 'B ekranında A verisi görünmemeli');
    await shot(pageB, '12-yetkisiz-erisim-engeli');
    await pageB.context().close();
    return { ast: ast.status, run: run.status, tests_filter_status_for_b: tests.status, tests_visible_to_b: 0, anonymous_ast: anon.status };
  });

  // ---- DEMO ayrımı ----
  await step('MVP-16', 'DEMO rotası "Örnek veri" uyarısı taşır; gerçek analiz ekranları taşımaz', async () => {
    await page.goto(`${FRONT}/analyses/${state.runId}/summary`);
    await summary(page).waitFor();
    expect(!(await page.getByText(/^Örnek veri/).count()), 'gerçek ekranda Örnek veri uyarısı olmamalı');
    await page.goto(`${FRONT}/demo/analyses`);
    const first = page.getByRole('link', { name: /^#\d+/ }).first();
    await first.click();
    await page.getByText(/Örnek veri/).first().waitFor({ timeout: 10000 });
    expect(/\/demo\/analyses\//.test(page.url()), page.url());
    await shot(page, '13-demo-ayrimi');
  });

  // ---- Responsive ----
  await step('MVP-17', '375/768/1024/1440 px: özet, AST ve test ekranlarında yatay sayfa taşması yok', async () => {
    const problems = [];
    for (const width of [375, 768, 1024, 1440]) {
      const p = await newPage(browser, { width, height: 900 });
      await login(p, A);
      for (const tab of ['summary', 'endpoints', 'tests']) {
        await p.goto(`${FRONT}/analyses/${state.runId}/${tab}`);
        await p.waitForLoadState('networkidle');
        await p.waitForTimeout(400);
        const o = await overflowAt(p);
        if (o > 0) problems.push(`${width}px ${tab}: ${o}px`);
        if (width === 375 && tab === 'endpoints') await shot(p, '14-mobil-375-ast');
        if (width === 768 && tab === 'summary') await shot(p, '15-tablet-768-ozet');
      }
      await p.context().close();
    }
    expect(problems.length === 0, problems.join(', '));
  });

  await step('JWT-RACE', 'H7-05: hızlı ardışık sayfa yenilemelerinde (refresh rotasyon yarışı) oturum düşmez', async () => {
    // Her yükleme refresh token'ı döndürür; önceki yüklemenin yanıtı gelmeden yenilenen sayfa eski token'ı tekrar
    // gönderir. H7-05 öncesi bu durum "Oturum süreniz doldu" ekranına düşüyordu (H7-01 devir §3.1).
    await page.goto(`${FRONT}/dashboard`);
    await page.waitForURL(/\/dashboard$/, { timeout: 15000 });
    for (let i = 0; i < 5; i += 1) {
      page.reload({ waitUntil: 'commit' }).catch(() => {});
      await sleep(150);
    }
    await page.reload();
    await page.waitForTimeout(2500);
    const expired = await page.getByText('Oturum süreniz doldu').count();
    expect(!expired && /\/dashboard$/.test(page.url()), `oturum düştü: ${page.url()}`);
    return { url: page.url().replace(FRONT, ''), session_expired_screen: expired > 0 };
  });

  await step('MVP-18', 'Çıkış yapılır; korumalı analiz sayfası tekrar açılamaz', async () => {
    await logout(page);
    await page.goto(`${FRONT}/analyses/${state.runId}/tests`);
    await page.waitForURL(/\/login$/);
    expect(!(await page.getByText(/def test_/).count()), 'çıkıştan sonra test kodu görünmemeli');
  });

  // ---- İsteğe bağlı: tek sınırlı gerçek Groq koşusu ----
  if (REAL_GROQ) {
    await step('LLM-REAL', 'Gerçek Groq (HYBRID, tek koşu): kullanılan sağlayıcı/model gerçek kayıttan gösterilir', async () => {
      await stopWorker();
      await stopBackend();
      // Anahtar ajan proxy'si tarafından enjekte edilir; buradaki değer yalnızca yer tutucudur.
      backendEnv = { ...backendEnv, GROQ_API_KEY: 'proxy-injected', LLM_REQUEST_TIMEOUT: '90' };
      startBackend();
      await waitForBackend();
      await startWorker();
      await login(page, A);
      await startAnalysis(page, state.projectId, { method: 'HYBRID', provider: 'GROQ', model: 'openai/gpt-oss-120b', fallback: true });
      state.groqRun = await startedRunId(page);
      await page.goto(`${FRONT}/analyses/${state.groqRun}/summary`);
      const db = await waitRunFinished(state.groqRun, 600000);
      await summary(page).getByText(/Testler üretildi|Başarısız/).first().waitFor({ timeout: 20000 });
      const g = db.generation || {};
      await shot(page, '16-gercek-groq-kota-fallback');
      // Gerçek sonuç olduğu gibi raporlanır; LLM başarılı sayılması için fallback uygulanmamış olmalı.
      expect(db.status === 'GENERATED' && g.method_used === 'HYBRID' && g.fallback_applied === false,
        `gerçek Groq sonucu: ${JSON.stringify(db)}`);
      await genPanel(page).getByText(/Groq/).first().waitFor();
      return { status: db.status, generation: g, generated_tests: db.generated_tests, test_executions: db.test_executions };
    });
  }

  // ---- İsteğe bağlı: gerçek Ollama koşusu (AC05) ----
  if (REAL_OLLAMA) {
    await step('LLM-OLLAMA', 'Gerçek Ollama (HYBRID): LLM çağrıları başarılı; istenen ve kullanılan sağlayıcı/model kayıt, API ve arayüzde', async () => {
      expect(OLLAMA_MODEL, 'E2E_OLLAMA_MODEL verilmedi');
      const tags = await (await fetch(`${OLLAMA_URL}/api/tags`)).json();
      expect((tags.models || []).some((m) => m.name === OLLAMA_MODEL), `Ollama'da model yok: ${OLLAMA_MODEL}`);
      await stopWorker();
      await stopBackend();
      backendEnv = { ...backendEnv, OLLAMA_BASE_URL: OLLAMA_URL, OLLAMA_MODEL, OLLAMA_ALLOWED_MODELS: OLLAMA_MODEL,
        LLM_REQUEST_TIMEOUT: '600' };
      startBackend();
      await waitForBackend();
      await startWorker();
      await login(page, A);
      // Seçenekler API'si yalnızca izin listesindeki modeli sunar (istemci model adı uyduramaz).
      const token = await apiToken(A);
      const opts = await api(token, 'GET', '/api/analysis-runs/generation-options/');
      const ollama = JSON.stringify(opts.body);
      expect(opts.status === 200 && ollama.includes(OLLAMA_MODEL), `seçenekler: ${opts.status} ${ollama.slice(0, 300)}`);
      await startAnalysis(page, state.projectId, { method: 'HYBRID', provider: 'OLLAMA', model: OLLAMA_MODEL, fallback: true });
      state.ollamaRun = await startedRunId(page);
      await page.goto(`${FRONT}/analyses/${state.ollamaRun}/summary`);
      const db = await waitRunFinished(state.ollamaRun, 2400000);
      const llm = probe('llm-run', state.ollamaRun);
      const g = llm.generation;
      // Başarı ölçütü: fallback YOK, hata sınıfı YOK, her LLM çağrısı SUCCESS ve kayıtlı model = istenen model.
      expect(db.status === 'GENERATED' && g.method_used === 'HYBRID' && g.fallback_applied === false && !g.error_kind,
        `gerçek Ollama sonucu: ${JSON.stringify(llm)}`);
      expect(llm.llm_calls > 0 && llm.llm_calls_success === llm.llm_calls && llm.completion_tokens > 0, JSON.stringify(llm));
      expect(JSON.stringify(llm.llm_call_models) === JSON.stringify([`OLLAMA/${OLLAMA_MODEL}`]), JSON.stringify(llm.llm_call_models));
      expect(llm.generated_by_engine.LLM > 0, `LLM motorlu test kaydı yok: ${JSON.stringify(llm)}`);
      const detail = await api(token, 'GET', `/api/analysis-runs/${state.ollamaRun}/`);
      const gen = detail.body.generation;
      expect(gen.provider_requested === 'OLLAMA' && gen.model_requested === OLLAMA_MODEL && gen.provider_used === 'OLLAMA'
        && gen.model_used === OLLAMA_MODEL && gen.fallback_applied === false && !gen.llm_error_code, JSON.stringify(gen));
      expect(!/11434|127\.0\.0\.1|localhost/.test(JSON.stringify(detail.body)), 'API yanıtında sunucu adresi var');
      await page.reload();
      const panel = genPanel(page);
      await panel.getByText('Kullanılan sağlayıcı / model').waitFor({ timeout: 20000 });
      await panel.getByText(OLLAMA_MODEL).first().waitFor();
      await panel.getByText(/Ollama/).first().waitFor();
      expect(!(await panel.getByText('Dil modeli kullanılmadı').count()), 'başarılı LLM koşusu "kullanılmadı" gösteriyor');
      await shot(page, '17-gercek-ollama-kullanilan-model');
      await page.goto(`${FRONT}/analyses/${state.ollamaRun}/tests`);
      // H7-05 (D08): hibritte yürütülemeyen LLM adayları kural tabanlıyla değiştirildiği için ilk test kural tabanlı
      // olabilir; model bilgisi yalnızca LLM motorlu testte gösterilir. Motor filtresiyle LLM testi seçilir.
      await page.getByRole('group', { name: 'Üretim motoru' }).getByRole('button', { name: 'LLM', exact: true }).click();
      await page.getByText(OLLAMA_MODEL).first().waitFor({ timeout: 20000 });
      await shot(page, '18-gercek-ollama-uretilen-testler');
      return { run: state.ollamaRun, requested: { provider: gen.provider_requested, model: gen.model_requested },
        used: { provider: gen.provider_used, model: gen.model_used }, method_used: gen.method_used,
        fallback_applied: gen.fallback_applied, llm_calls: llm.llm_calls, llm_calls_success: llm.llm_calls_success,
        completion_tokens: llm.completion_tokens, generated_tests: llm.generated_tests,
        generated_by_engine: llm.generated_by_engine, validation: llm.validation };
    });
  }

  await step('CLEAN', 'E2E projeleri API ile silinir', async () => {
    await startWorker();
    const token = await apiToken(A);
    for (const id of [state.noRefProject, state.projectId]) {
      if (!id || !probe('project', id).exists) continue;
      const res = await api(token, 'DELETE', `/api/projects/${id}/`);
      expect(res.status === 204, `silme ${id}: ${res.status}`);
    }
  });

  await browser.close();
  await stopWorker();
  await stopBackend();

  const relevantConsole = consoleIssues.filter(
    (m) => !/Failed to load resource: the server responded with a status of (400|401|403|404|409|503)/.test(m),
  );
  const out = {
    generated_at: new Date().toISOString(),
    environment: {
      frontend: FRONT, api: API, database: 'PostgreSQL (gerçek)', broker: 'Redis (gerçek, geçici)',
      worker: 'Celery (gerçek, solo havuz)', browser: 'Chromium (Playwright)',
      llm: REAL_OLLAMA
        ? `Groq/Gemini anahtarsız; ana adımlarda Ollama erişilemez adres; son adımda gerçek Ollama sunucusu (${OLLAMA_MODEL}, yerel container, ücretsiz)`
        : REAL_GROQ
        ?'Groq/Gemini anahtarsız, Ollama erişilemez adres; son adımda tek gerçek Groq koşusu (anahtar proxy tarafından enjekte)'
        : 'Groq/Gemini anahtarsız (yapılandırılmamış), Ollama erişilemez yerel adres; dış/ücretli LLM çağrısı yok',
      execution: 'Test yürütmesi (H7-02) bu sürümde yok; TestExecution kaydı beklenmez',
    },
    passed: results.filter((r) => r.status === 'PASS').length,
    failed: results.filter((r) => r.status === 'FAIL').length,
    results,
    console_issues: relevantConsole,
    expected_http_error_console_lines: consoleIssues.length - relevantConsole.length,
  };
  fs.writeFileSync(path.join(EVIDENCE, 'e2e-sonuclari.json'), `${JSON.stringify(out, null, 2)}\n`);
  fs.writeFileSync(path.join(EVIDENCE, 'api-ornekleri.json'), `${JSON.stringify(apiExamples.map(({ key: _k, ...e }) => e)
    .sort((a, b) => a.endpoint.localeCompare(b.endpoint) || a.method.localeCompare(b.method) || a.status - b.status), null, 2)}\n`);
  log(`\nSONUÇ: ${out.passed} PASS / ${out.failed} FAIL; konsol sorunları: ${relevantConsole.length}`);
  process.exit(out.failed === 0 && relevantConsole.length === 0 ? 0 : 1);
})().catch(async (error) => {
  log(`BEKLENMEYEN HATA: ${error.stack || error}`);
  await stopWorker();
  await stopBackend();
  process.exit(2);
});
