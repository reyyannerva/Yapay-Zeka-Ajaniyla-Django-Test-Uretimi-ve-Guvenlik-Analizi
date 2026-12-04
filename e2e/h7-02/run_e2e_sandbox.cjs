// H7-02 / #53 — GERÇEK Docker sandbox ile uçtan uca test (sandbox AÇIK).
// Gerçek Chromium + Vite + Django/DRF + PostgreSQL + Redis + Celery worker + Docker daemon; API taklidi yok.
// Üretim yolu: ZIP + bağımsız referans → AnalysisRun → AST → kural tabanlı üretim → H6-04 doğrulama →
// otomatik yürütme (Celery: run_test_execution) → Docker container'ında gerçek Pytest → SCANNING (check --deploy)
// → COMPLETED. LLM çağrısı yok (RULE_BASED). Çıktılar E2E_EVIDENCE dizinine yazılır.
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
const PROBE = path.join(__dirname, 'sandbox_probe.py');
const DEMO = path.join(ROOT, 'docs/demo/h5-06/demo-verileri');
const KTP = path.join(BACKEND, 'core/tests/ast_projects/kutuphane_api');
const KTP_REF = path.join(BACKEND, 'core/tests/ast_projects/references/kutuphane_api.json');
const SAMPLE_APP = path.join(ROOT, 'benchmarks/drf_fixtures/sample_app');
const EVIDENCE = process.env.E2E_EVIDENCE || path.join(ROOT, 'docs/integration/h7-02/evidence/gercek-docker');
const SHOTS = path.join(EVIDENCE, 'ekran-goruntuleri');
const WORK_DIR = process.env.E2E_WORK_DIR || fs.mkdtempSync(path.join(os.tmpdir(), 'e2e-'));
const backendEnv = { ...process.env, ...JSON.parse(process.env.E2E_BACKEND_ENV || '{}') };
const SANDBOX_WORK = backendEnv.SANDBOX_WORK_ROOT;
const TERMINAL = ['GENERATED', 'COMPLETED', 'FAILED', 'CANCELLED'];
const DONE = ['PASS', 'FAIL', 'ERROR', 'TIMEOUT', 'SKIPPED', 'STOPPED', 'NOT_RUN'];

fs.mkdirSync(SHOTS, { recursive: true });
const results = [];
const apiExamples = [];
const consoleIssues = [];
const snapshotsOut = {};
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
const sandboxContainers = () => docker('ps', '-a', '--filter', 'label=testkalkan.role=sandbox', '--format', '{{.Names}}').split('\n').filter(Boolean);
const workDirs = () => (SANDBOX_WORK && fs.existsSync(SANDBOX_WORK) ? fs.readdirSync(SANDBOX_WORK).filter((n) => n.startsWith('tk-run-')) : []);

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
  worker = spawn('celery', ['-A', 'config', 'worker', '--pool=solo', '--loglevel=INFO', '-n', `h702docker-${process.pid}@%h`,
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
async function api(token, method, url, body, raw) {
  const headers = { ...(token ? { authorization: `Bearer ${token}` } : {}) };
  if (body && !raw) headers['content-type'] = 'application/json';
  const res = await fetch(`${API}${url}`, { method, headers, body: raw ? body : (body ? JSON.stringify(body) : undefined) });
  let json = null;
  try { json = await res.json(); } catch { /* gövdesiz */ }
  const pattern = url.replace(/\/\d+\//g, '/{id}/');
  if (!raw && !apiExamples.some((e) => e.endpoint === pattern && e.method === method && e.status === res.status)) {
    apiExamples.push({ method, endpoint: pattern, status: res.status, authorization: token ? 'Bearer <redakte>' : 'yok',
      request: body ?? null, response: Array.isArray(json) ? json.slice(0, 3) : json });
  }
  return { status: res.status, body: json };
}

/** Durum terminal olana dek 200 ms aralıkla API anlık görüntüsü alır (gerçek, zaman damgalı). */
async function watch(token, runId, key, seconds = 420) {
  const snaps = [];
  const t0 = Date.now();
  let body = null;
  while (Date.now() - t0 < seconds * 1000) {
    const r = await api(token, 'GET', `/api/analysis-runs/${runId}/`);
    body = r.body;
    const ex = body.execution || {};
    const counts = ex.counts || null;
    const done = counts ? Object.entries(counts).filter(([k]) => DONE.includes(k)).reduce((s, [, v]) => s + v, 0) : null;
    const total = counts ? Object.values(counts).reduce((s, v) => s + v, 0) : null;
    snaps.push({ at: new Date().toISOString(), t_ms: Date.now() - t0, status: body.status, state: ex.state ?? null,
      phase: ex.phase ?? null, collected: ex.collected ?? null, done, total, counts, percent: ex.percent ?? null,
      eta_seconds: ex.eta_seconds ?? null });
    if (TERMINAL.includes(body.status) && !(body.status === 'GENERATED' && (!ex.state || ex.state === 'QUEUED'))) break;
    await sleep(200);
  }
  snapshotsOut[key] = snaps;
  return { snaps, final: body };
}

async function newPage(browser) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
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
// sampleApp=true: H6-07 `sample_zip` ile aynı içerik (tests/ hariç, yalnızca .py/.json) — kontrollü H3 ground truth
// eşleşmesi içerik özetine bağlıdır.
function zipDir(root, prefix, sampleApp = false) {
  const out = path.join(WORK_DIR, `${path.basename(root)}.zip`);
  execFileSync('python', ['-c', [
    'import sys,zipfile,pathlib', 'root=pathlib.Path(sys.argv[1]); pre=sys.argv[3]; sample=sys.argv[4]=="1"',
    'z=zipfile.ZipFile(sys.argv[2],"w",zipfile.ZIP_DEFLATED)',
    'ok=lambda p: p.is_file() and "__pycache__" not in p.parts and (not sample or ("tests" not in p.relative_to(root).parts and p.suffix in (".py",".json")))',
    '[z.write(p, pre+p.relative_to(root).as_posix()) for p in sorted(root.rglob("*")) if ok(p)]',
    'z.close()'].join('\n'), root, out, prefix, sampleApp ? '1' : '0']);
  return out;
}

const SECRETISH = /(SECRET_KEY\s*=\s*['"][^'"]{8,}|demo-only-not-a-real-secret|gsk_[A-Za-z0-9]{20,}|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.|postgres(ql)?:\/\/[^:\s]+:[^@\s]+@|\/home\/|\/root\/|\/tmp\/tk-|tk-run-)/;

(async () => {
  const tag = Date.now().toString(36);
  const A = CREDS.A;
  const B = CREDS.B;
  const st = {};

  await step('H702D-00', 'Ortam: Docker daemon erişilebilir, sandbox image var, sandbox etkin, artık container yok', async () => {
    const server = docker('version', '--format', '{{.Server.Version}}');
    const image = docker('image', 'inspect', backendEnv.SANDBOX_IMAGE, '--format', '{{.Id}}');
    expect(backendEnv.SANDBOX_ENABLED === 'true', 'SANDBOX_ENABLED=true değil');
    expect(sandboxContainers().length === 0, 'başlangıçta artık sandbox container var');
    return { docker_server: server, image: backendEnv.SANDBOX_IMAGE, image_id: image.slice(0, 19) };
  });

  await startBackend();
  await startWorker();
  const browser = await chromium.launch();
  const page = await newPage(browser);
  activePage = page;
  st.token = await apiToken(A);

  await step('H702D-01', 'Kullanıcı A (arayüz): demo ZIP + bağımsız referans JSON → RULE_BASED analiz; canlı izleme', async () => {
    await login(page, A);
    await page.goto(`${FRONT}/projects/new`);
    await page.getByLabel('Proje adı').fill(`H7-02 Docker ${tag}`);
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
    // Arayüz canlı sonuç sekmesinde kalır; API izleme paralel yürür.
    await page.goto(`${FRONT}/analyses/${st.runId}/results`);
    const uiLive = (async () => {
      for (let i = 0; i < 600; i += 1) {
        if (await page.getByText('Tahmini kalan süre', { exact: true }).count()) {
          st.uiLiveSeen = true;
          await shot(page, '03-canli-ilerleme-gercek-docker');
          return;
        }
        if (st.watchDone) return;
        await sleep(100);
      }
    })();
    const w = await watch(st.token, st.runId, 'demo');
    st.watchDone = true;
    await uiLive;
    st.snaps = w.snaps;
    st.final = w.final;
    expect(st.final.status === 'COMPLETED', `son durum ${st.final.status} (${JSON.stringify(st.final.execution)})`);
    return { run: st.runId, statuses: [...new Set(w.snaps.map((s) => s.status))], snapshots: w.snaps.length, ui_live_seen: !!st.uiLiveSeen };
  });

  await step('H702D-02', 'Canlı ilerleme: yürütme sırasında ara sayımlar; ETA yetersiz veride null, sonra gerçek; uçta 100/null', async () => {
    const live = st.snaps.filter((s) => s.status === 'EXECUTING' && s.total && s.done > 0 && s.done < s.total);
    const anyExecuting = st.snaps.filter((s) => s.status === 'EXECUTING');
    expect(anyExecuting.length > 0, 'EXECUTING anlık görüntüsü yok');
    expect(live.length > 0, 'yürütme sırasında ara ilerleme gözlenmedi');
    const early = st.snaps.filter((s) => s.status === 'EXECUTING' && s.done !== null && s.done < 3);
    expect(early.every((s) => s.eta_seconds === null), 'yetersiz veriyle ETA uyduruldu');
    const withEta = live.filter((s) => s.eta_seconds !== null);
    expect(withEta.every((s) => Number.isInteger(s.eta_seconds) && s.eta_seconds > 0), 'geçersiz ETA');
    const ex = st.final.execution;
    expect(ex.percent === 100 && ex.eta_seconds === null && ex.state === 'COMPLETED', JSON.stringify(ex));
    expect(ex.collected > 0 && ex.integrity && ex.integrity.tamper_suspected === false, JSON.stringify(ex.integrity));
    expect(ex.isolation && ex.isolation.executor === 'docker' && ex.isolation.network_mode === 'none'
      && ex.isolation.privileged === false && ex.isolation.readonly_rootfs === true && ex.isolation.docker_socket_mounted === false
      && ex.isolation.container_removed === true, JSON.stringify(ex.isolation));
    return { executing_snapshots: anyExecuting.length, partial_snapshots: live.length, eta_snapshots: withEta.length,
      sample: live.slice(0, 4), collected: ex.collected, isolation: ex.isolation };
  });

  await step('H702D-03', 'Test bazında gerçek sonuçlar: her satır uç durumda; yürütülenlerin süresi var; 5 HTTP metodu PostgreSQL\'de', async () => {
    const r = await api(st.token, 'GET', `/api/analysis-runs/${st.runId}/executions/`);
    expect(r.status === 200 && r.body.length > 0, `executions ${r.status}`);
    expect(r.body.every((x) => DONE.includes(x.status)), 'uç durumda olmayan satır');
    const executed = r.body.filter((x) => ['PASS', 'FAIL', 'ERROR', 'TIMEOUT', 'SKIPPED'].includes(x.status));
    expect(executed.length > 0 && executed.every((x) => x.duration_ms !== null && x.started_at && x.finished_at), 'süre/zaman eksik');
    const db = probe('run', st.runId);
    st.db1 = db;
    expect(db.vendor === 'postgresql' && db.executed_missing_duration === 0 && db.original_code_preserved, JSON.stringify(db));
    const counts = {};
    for (const x of r.body) counts[x.status] = (counts[x.status] || 0) + 1;
    // Teknik/setup hatası PASS veya FAIL sayılmaz: ERROR satırlarının türü, kaynağı ve güvenli özeti olmalı.
    const errs = r.body.filter((x) => x.status === 'ERROR');
    expect(errs.every((x) => x.error_type && x.error_origin && x.error_summary), 'ERROR satırında tür/kaynak/özet eksik');
    // Hedef projedeki dosyadan (ör. bozuk fixture JSON'u) kaynaklanan setup hatası hedefe atfedilir.
    expect(errs.filter((x) => x.error_summary.includes('/sandbox/work/project/')).every((x) => x.error_origin === 'TARGET_APP'),
      'hedef proje kaynaklı hata TEST_CODE olarak işaretlendi');
    expect(!SECRETISH.test(JSON.stringify(r.body)), 'yürütme satırlarında sır/host yolu benzeri değer');
    return { counts, methods: db.methods_latest, executed: executed.length, error_types: [...new Set(r.body.map((x) => x.error_type).filter(Boolean))] };
  });

  await step('H702D-04', 'Güvenlik: Bandit, checklist, AST ve gerçek check --deploy OK; VERIFIED yalnızca yürütme kanıtıyla; tekilleştirme', async () => {
    const sec = st.final.security;
    for (const t of ['bandit', 'django_checklist', 'ast_access', 'check_deploy', 'behavioural']) {
      expect(sec.tools[t] && sec.tools[t].status === 'OK', `${t}: ${JSON.stringify(sec.tools[t])}`);
    }
    const f = await api(st.token, 'GET', `/api/analysis-runs/${st.runId}/findings/`);
    expect(f.status === 200 && f.body.length > 0, `bulgular ${f.status}`);
    expect(!SECRETISH.test(JSON.stringify(f.body)), 'bulgu yanıtında sır/host yolu benzeri değer var');
    for (const x of f.body) {
      expect(x.owasp_category === null || /^API([1-9]|10):2023$/.test(x.owasp_category), `OWASP ${x.owasp_category}`);
      expect(['VERIFIED', 'POSSIBLE', 'UNCERTAIN'].includes(x.classification), x.rule_id);
      if (x.classification === 'VERIFIED') {
        expect(x.sources.includes('CHECK_DEPLOY') || x.sources.includes('AUTH_TEST'), `VERIFIED ama yürütme kanıtı yok: ${x.rule_id}`);
      }
      expect(!x.recommendation_key || x.recommendation, `öneri eksik: ${x.rule_id}`);
    }
    const debug = f.body.find((x) => x.sources.includes('CHECK_DEPLOY') && x.sources.includes('DJANGO_CHECKLIST') && /DEBUG/.test(x.title + x.rule_id));
    expect(debug && debug.classification === 'VERIFIED', 'DEBUG checklist + check --deploy W018 tek VERIFIED bulguda birleşmedi');
    const secret = f.body.find((x) => x.rule_id === 'SECRET_KEY_HARDCODED');
    expect(secret && secret.sources.includes('BANDIT') && secret.sources.includes('DJANGO_CHECKLIST'), `SECRET_KEY: ${secret && secret.sources}`);
    expect(!f.body.some((x) => x.rule_id === 'B105' && x.file_path === secret.file_path && x.line_number === secret.line_number), 'B105 kopyası kaldı');
    for (const x of f.body.filter((y) => y.classification === 'VERIFIED')) {
      expect(!/doğrulanmış açık değildir/.test(x.description), `VERIFIED bulguda statik ifade: ${x.rule_id}`);
    }
    const csrf = f.body.filter((x) => /CsrfViewMiddleware|security\.W003/.test(`${x.rule_id} ${x.title} ${x.description}`));
    expect(csrf.length <= 1, `CSRF middleware bulgusu ${csrf.length} kez`);
    expect(st.db1.duplicate_fingerprints === 0 && st.db1.findings_linked_to_other_run === 0, JSON.stringify(st.db1));
    st.findingCount = f.body.length;
    return { tools: sec.tools, total: f.body.length, by_classification: sec.by_classification, by_source: sec.by_source,
      verified: f.body.filter((x) => x.classification === 'VERIFIED').map((x) => ({ rule: x.rule_id, sources: x.sources, owasp: x.owasp_category })) };
  });

  await step('H702D-05', 'Arayüz: gerçek test satırları (durum, süre) ve bulgular (sınıf, önem, OWASP, öneri); yenilemede kalıcı', async () => {
    await page.goto(`${FRONT}/analyses/${st.runId}/results`);
    await page.getByText('Sonuçlanan test').first().waitFor({ timeout: 15000 });
    await page.getByText(/\d+ ms/).first().waitFor();
    expect(!(await page.getByText('Testler henüz çalıştırılmadı').count()), 'yürütülmüş analiz boş durum gösteriyor');
    await shot(page, '04-sonuclar-gercek-docker');
    await page.reload();
    await page.getByText('Sonuçlanan test').first().waitFor({ timeout: 15000 });
    await page.goto(`${FRONT}/analyses/${st.runId}/findings`);
    await page.getByText('Araç durumları').first().waitFor({ timeout: 15000 });
    await page.getByText('manage.py check --deploy').first().waitFor();
    expect(!(await page.getByText('Bazı araçlar çalışamadı').count()), 'araç hatası uyarısı görünüyor');
    await page.getByText('Doğrulanmış').first().waitFor();
    await page.getByText(/OWASP API 2023: API8:2023/).first().waitFor();
    await page.getByText(/Öneri:/).first().waitFor();
    await shot(page, '05-bulgular-gercek-docker');
    return { ui_live_seen: !!st.uiLiveSeen };
  });

  await step('H702D-06', 'İkinci kontrollü proje (H6-06 kutuphane_api) API ile: gerçek yürütme + check --deploy; proje koda bağlı değil', async () => {
    const zip = zipDir(KTP, 'kutuphane_api/');
    const form = new FormData();
    form.append('name', `H7-02 Docker kütüphane ${tag}`);
    form.append('archive', new Blob([fs.readFileSync(zip)], { type: 'application/zip' }), 'kutuphane.zip');
    const up = await api(st.token, 'POST', '/api/projects/', form, true);
    expect(up.status === 201, `yükleme ${up.status} ${JSON.stringify(up.body)}`);
    st.project2 = up.body.id;
    for (const item of JSON.parse(fs.readFileSync(KTP_REF, 'utf8'))) {
      const r = await api(st.token, 'POST', '/api/reference-requirements/', { ...item, project: st.project2, source: 'JSON_UPLOAD' });
      expect(r.status === 201, `referans ${r.status} ${JSON.stringify(r.body)}`);
    }
    const run = await api(st.token, 'POST', '/api/analysis-runs/', { project: st.project2, method: 'RULE_BASED' });
    expect(run.status === 201, `analiz ${run.status}`);
    st.run2 = run.body.id;
    const w = await watch(st.token, st.run2, 'kutuphane');
    expect(w.final.status === 'COMPLETED', `kutuphane son durum ${w.final.status} ${JSON.stringify(w.final.execution)}`);
    expect(w.final.security.tools.check_deploy.status === 'OK', JSON.stringify(w.final.security.tools));
    const db = probe('run', st.run2);
    st.db2 = db;
    expect(db.executed_latest > 0 && db.duplicate_fingerprints === 0, JSON.stringify(db));
    expect((db.attempts['1'] || {}).PASS > 0, `kutuphane PASS yok: ${JSON.stringify(db.attempts)}`);
    return { run: st.run2, attempts: db.attempts, methods: db.methods_latest, findings: db.findings_by_source,
      execution: { collected: w.final.execution.collected, counts: w.final.execution.counts } };
  });

  await step('H702D-06B', 'Orijinal kontrollü sample_app (H3, bilinen BOLA): gerçek PASS ve FAIL; davranışsal VERIFIED bulgu; 5 metot hedefe ulaştı', async () => {
    const zip = zipDir(SAMPLE_APP, 'sample_app/', true);
    const form = new FormData();
    form.append('name', `H7-02 Docker sample_app ${tag}`);
    form.append('archive', new Blob([fs.readFileSync(zip)], { type: 'application/zip' }), 'sample_app.zip');
    const up = await api(st.token, 'POST', '/api/projects/', form, true);
    expect(up.status === 201, `yükleme ${up.status} ${JSON.stringify(up.body)}`);
    st.project3 = up.body.id;
    const run = await api(st.token, 'POST', '/api/analysis-runs/', { project: st.project3, method: 'RULE_BASED' });
    expect(run.status === 201, `analiz ${run.status} ${JSON.stringify(run.body)}`);
    st.run3 = run.body.id;
    const w = await watch(st.token, st.run3, 'sample_app');
    expect(w.final.status === 'COMPLETED', `sample_app son durum ${w.final.status} ${JSON.stringify(w.final.execution)}`);
    const db = probe('run', st.run3);
    const a1 = db.attempts['1'] || {};
    expect(a1.PASS > 0 && a1.FAIL > 0, `gerçek PASS ve FAIL beklenir: ${JSON.stringify(a1)}`);
    expect(db.duplicate_fingerprints === 0 && db.findings_linked_to_other_run === 0, JSON.stringify(db));
    const f = await api(st.token, 'GET', `/api/analysis-runs/${st.run3}/findings/?source=AUTH_TEST`);
    expect(f.status === 200 && f.body.length > 0 && f.body.every((x) => x.classification === 'VERIFIED' && x.owasp_category),
      `davranışsal bulgu ${f.status} ${JSON.stringify(f.body).slice(0, 300)}`);
    // Bağımsız referans (H3 ground truth): SC-FLW-001/002 sahip olmayan kullanıcı → BOLA, OWASP API1:2023.
    expect(f.body.every((x) => x.rule_id === 'AUTHZ_OBJECT_ACCESS' && x.owasp_category === 'API1:2023'),
      `OWASP eşlemesi referansla uyumsuz: ${f.body.map((x) => `${x.rule_id}/${x.owasp_category}`).join()}`);
    const ex = await api(st.token, 'GET', `/api/analysis-runs/${st.run3}/executions/?status=FAIL`);
    expect(ex.status === 200 && ex.body.length === a1.FAIL && ex.body.every((x) => x.error_summary), 'FAIL satırları');
    // HTTP metot kapsamı: yalnızca hedef uygulamaya ulaşıp PASS/FAIL ile sonuçlanan testler sayılır.
    const reached = new Set();
    for (const d of [st.db2, db]) {
      for (const [m, c] of Object.entries(d.methods_latest)) if ((c.PASS || 0) + (c.FAIL || 0) > 0) reached.add(m);
    }
    for (const m of ['GET', 'POST', 'PUT', 'PATCH', 'DELETE']) expect(reached.has(m), `HTTP metodu hedefe ulaşmadı: ${m}`);
    await page.goto(`${FRONT}/analyses/${st.run3}/results`);
    await page.getByText('Sonuçlanan test').first().waitFor({ timeout: 15000 });
    await page.getByText('Kaldı', { exact: true }).first().waitFor();
    await shot(page, '06-sample-app-pass-fail-gercek-docker');
    await page.goto(`${FRONT}/analyses/${st.run3}/findings`);
    await page.getByText(/API1:2023|API2:2023|API5:2023/).first().waitFor({ timeout: 15000 });
    await shot(page, '07-sample-app-davranissal-bulgu');
    return { run: st.run3, attempts: db.attempts, methods: db.methods_latest, reached_methods: [...reached].sort(),
      behavioural: f.body.map((x) => ({ rule: x.rule_id, owasp: x.owasp_category, title: x.title })),
      findings: db.findings_by_source };
  });

  await step('H702D-07', 'Tekrar: tamamlanmış analiz yeniden yürütülemez (409); aynı görevin yeniden teslimi kayıtları çoğaltmaz', async () => {
    const before = probe('run', st.runId);
    const r = await api(st.token, 'POST', `/api/analysis-runs/${st.runId}/execute/`);
    expect(r.status === 409 && r.body.code === 'execution_not_allowed', `execute ${r.status} ${JSON.stringify(r.body)}`);
    // Gerçek Celery yeniden teslimi: aynı deneme için görev broker'a tekrar yayınlanır, gerçek worker işler.
    const q = probe('redeliver', st.runId);
    expect(q.queued && q.attempt === before.latest_attempt, JSON.stringify(q));
    await sleep(8000);
    const after = probe('run', st.runId);
    const same = JSON.stringify([after.status, after.attempts, after.findings, after.findings_by_source]) ===
      JSON.stringify([before.status, before.attempts, before.findings, before.findings_by_source]);
    expect(same && after.duplicate_fingerprints === 0, `önce ${JSON.stringify(before)} sonra ${JSON.stringify(after)}`);
    expect(sandboxContainers().length === 0, 'yeniden teslim yeni container başlattı');
    return { execute_status: r.status, redelivered_attempt: q.attempt, attempts: after.attempts, findings: after.findings,
      status: after.status };
  });

  await step('H702D-08', 'Sahiplik: kullanıcı B 404, anonim 401 (detay, yürütme, bulgu, execute)', async () => {
    const tb = await apiToken(B);
    const out = {};
    for (const [m, u] of [['GET', ''], ['GET', 'executions/'], ['GET', 'findings/'], ['POST', 'execute/']]) {
      const r = await api(tb, m, `/api/analysis-runs/${st.runId}/${u}`);
      expect(r.status === 404, `${u || 'detay'}: ${r.status}`);
      out[u || 'detail'] = r.status;
    }
    const anon = await api(null, 'GET', `/api/analysis-runs/${st.runId}/executions/`);
    expect(anon.status === 401, `anonim ${anon.status}`);
    return { ...out, anonymous: anon.status };
  });

  await step('H702D-09', 'Temizlik: sandbox container ve tk-run çalışma alanı kalmadı', async () => {
    const left = sandboxContainers();
    const dirs = workDirs();
    expect(left.length === 0 && dirs.length === 0, `container: ${left.join()} dizin: ${dirs.join()}`);
    return { containers: 0, workspaces: 0, work_root_checked: !!SANDBOX_WORK };
  });

  await step('H702D-10', 'H7-05 demo v2 (created_at düzeltilmiş ayrı sürüm): fixture kurulum hatası yok; gerçek dağılım kaydedilir', async () => {
    const DEMO2 = path.join(ROOT, 'docs/demo/h7-05/demo-verileri');
    const form = new FormData();
    form.append('name', `H7-05 demo v2 ${tag}`);
    form.append('archive', new Blob([fs.readFileSync(path.join(DEMO2, 'ornek-proje.zip'))], { type: 'application/zip' }), 'ornek-proje.zip');
    const up = await api(st.token, 'POST', '/api/projects/', form, true);
    expect(up.status === 201, `yükleme ${up.status}`);
    st.project4 = up.body.id;
    for (const item of JSON.parse(fs.readFileSync(path.join(DEMO2, 'referans-gereksinimler.json'), 'utf8'))) {
      const r = await api(st.token, 'POST', '/api/reference-requirements/', { ...item, project: st.project4, source: 'JSON_UPLOAD' });
      expect(r.status === 201, `referans ${r.status}`);
    }
    const run = await api(st.token, 'POST', '/api/analysis-runs/', { project: st.project4, method: 'RULE_BASED' });
    expect(run.status === 201, `analiz ${run.status}`);
    const w = await watch(st.token, run.body.id, 'demo-v2');
    expect(w.final.status === 'COMPLETED', `demo v2 son durum ${w.final.status}`);
    const ex = await api(st.token, 'GET', `/api/analysis-runs/${run.body.id}/executions/`);
    const counts = {};
    for (const x of ex.body) counts[x.status] = (counts[x.status] || 0) + 1;
    const fixtureErrors = ex.body.filter((x) => x.status === 'ERROR' && x.error_type === 'FIXTURE');
    expect(fixtureErrors.length === 0, `fixture kurulum hatası: ${fixtureErrors.length}`);
    const db = probe('run', run.body.id);
    const findings = await api(st.token, 'GET', `/api/analysis-runs/${run.body.id}/findings/?source=AUTH_TEST`);
    // Sonuç olmayan her satırın gerekçesi (beklenen/gözlenen durum, güvenlik testi mi) kanıta yazılır: "bulgu yok"
    // sonucunun nedeni denetlenebilir olmalı.
    const nonPass = ex.body.filter((x) => x.status !== 'PASS').map((x) => {
      const m = /expected=(\d+) observed=(\d+)/.exec(x.error_summary || '');
      return { req: x.requirement_code, status: x.status, security: x.is_security_test,
        expected: m ? Number(m[1]) : null, observed: m ? Number(m[2]) : x.observed_status,
        error_type: x.error_type, error_origin: x.error_origin,
        summary: (x.error_summary || '').split('\n')[0].slice(0, 200) };
    });
    return { run: run.body.id, counts, methods: db.methods_latest, non_pass: nonPass,
      behavioural: findings.body.map((x) => ({ rule: x.rule_id, owasp: x.owasp_category, cls: x.classification })),
      original_h5_06_demo: 'değiştirilmedi (tarihsel 15 ERROR korunur)' };
  });

  await step('CLEAN', 'E2E projeleri API ile silinir', async () => {
    for (const p of [st.projectId, st.project2, st.project3, st.project4].filter(Boolean)) {
      const r = await api(st.token, 'DELETE', `/api/projects/${p}/`);
      expect(r.status === 204, `silme ${r.status}`);
    }
  });

  await browser.close();
  await stop(worker);
  await stop(backend);
  const relevant = consoleIssues.filter((m) => !/status of (400|401|403|404|409|503)/.test(m));
  const out = {
    generated_at: new Date().toISOString(),
    commit: process.env.GITHUB_SHA || null,
    workflow_run: process.env.GITHUB_RUN_ID ? `${process.env.GITHUB_SERVER_URL}/${process.env.GITHUB_REPOSITORY}/actions/runs/${process.env.GITHUB_RUN_ID}` : null,
    environment: { database: 'PostgreSQL (gerçek)', broker: 'Redis (gerçek)', worker: 'Celery (gerçek, solo)',
      browser: 'Chromium (Playwright)', sandbox: `Docker (gerçek) — ${backendEnv.SANDBOX_IMAGE}`, llm: 'Kullanılmadı (RULE_BASED)' },
    passed: results.filter((r) => r.status === 'PASS').length,
    failed: results.filter((r) => r.status === 'FAIL').length,
    results,
    console_issues: relevant,
  };
  fs.writeFileSync(path.join(EVIDENCE, 'e2e-gercek-docker-sonuclari.json'), `${JSON.stringify(out, null, 2)}\n`);
  fs.writeFileSync(path.join(EVIDENCE, 'canli-ilerleme-anlik-goruntuleri.json'), `${JSON.stringify(snapshotsOut, null, 2)}\n`);
  fs.writeFileSync(path.join(EVIDENCE, 'api-ornekleri-gercek-docker.json'), `${JSON.stringify(apiExamples, null, 2)}\n`);
  log(`\nSONUÇ: ${out.passed} PASS / ${out.failed} FAIL; konsol sorunları: ${relevant.length}`);
  process.exit(out.failed === 0 && relevant.length === 0 ? 0 : 1);
})().catch(async (e) => {
  log(`BEKLENMEYEN HATA: ${e.stack || e}`);
  await stop(worker);
  await stop(backend);
  process.exit(2);
});
