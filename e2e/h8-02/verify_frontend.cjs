// H8-02 / #59 — Compose'daki production frontend (nginx + Vite build) üzerinden gerçek tarayıcı doğrulaması.
// Tüm istekler frontend kökenine gider; /api/ nginx tarafından backend'e iletilir. API taklidi yoktur.
// Çalıştırma: e2e/h8-02/run.py (kullanıcıları, kontrollü projeyi ve ortamı hazırlar). Parolalar dosyaya/çıktıya yazılmaz.
'use strict';
const { chromium } = require('playwright');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');

const E = process.env;
const FRONT = E.H802_FRONT.replace(/\/+$/, '');
const ORIGIN = new URL(FRONT).origin;
const CREDS = JSON.parse(fs.readFileSync(E.H802_CREDS, 'utf8'));
const OUT = E.H802_OUT;
const SHOTS = E.H802_SHOTS;
const ROOT = path.resolve(__dirname, '../..');
const DEMO_ZIP = path.join(ROOT, 'docs/demo/h5-06/demo-verileri/ornek-proje.zip');
const DEMO_REF = path.join(ROOT, 'docs/demo/h5-06/demo-verileri/referans-gereksinimler.json');
const PROJECT2 = Number(E.H802_PROJECT2);
const PROJECT_EMPTY = Number(E.H802_PROJECT_EMPTY);
const MAILPIT = (E.H802_MAILPIT || '').replace(/\/+$/, '');
const OLLAMA = E.H802_OLLAMA === '1';
const FINAL = new Set(['COMPLETED', 'FAILED', 'CANCELLED']);
const EXECUTION_ACTIVE = new Set(['QUEUED', 'RUNNING', 'SCANNING']);
// GENERATED, sandbox açık dağıtımda geçicidir (ardından EXECUTING gelir). Backend GENERATED'i commit ettikten hemen
// sonra yürütme durumunu yazar (core/tasks.py maybe_start_execution); bu kısa pencerede execution.state boştur.
// GENERATED yalnızca yürütme durumu yazılmış ve etkin değilse (ör. sandbox kapalı: UNAVAILABLE) uç durumdur.
const isTerminal = (run) => {
  if (FINAL.has(run.status)) return true;
  const state = run.execution && run.execution.state;
  return run.status === 'GENERATED' && Boolean(state) && !EXECUTION_ACTIVE.has(state);
};

const steps = [];
const consoleIssues = [];
const foreignRequests = new Set();
const apiCalls = { total: 0, sameOrigin: 0 };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function expect(cond, msg) { if (!cond) throw new Error(msg); }
async function step(id, title, fn) {
  const started = Date.now();
  try {
    const observed = (await fn()) ?? null;
    steps.push({ id, title, ok: true, ms: Date.now() - started, observed });
    console.log(`[PASS] ${id} ${title}`);
  } catch (error) {
    steps.push({ id, title, ok: false, ms: Date.now() - started, error: String(error && error.message || error).slice(0, 600) });
    console.log(`[FAIL] ${id} ${title}: ${error && error.message}`);
    if (activePage) await activePage.screenshot({ path: path.join(SHOTS, `fail-${id}.png`), fullPage: true }).catch(() => {});
  }
}
let activePage = null;

// Giriş ucu istemci IP'si başına 10/dk ile sınırlı (üretim değeri). Doğrulayıcı kendi girişlerini sayar ve sınıra
// yaklaşınca bekler; sınır test için gevşetilmez.
const loginTimes = [];
async function loginBudget() {
  for (;;) {
    const now = Date.now();
    while (loginTimes.length && now - loginTimes[0] > 61000) loginTimes.shift();
    if (loginTimes.length < 8) { loginTimes.push(now); return; }
    await sleep(61000 - (now - loginTimes[0]) + 500);
  }
}

async function api(token, method, p, body) {
  const headers = { Accept: 'application/json' };
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  const res = await fetch(`${FRONT}${p}`, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  let json = null;
  try { json = await res.json(); } catch { /* gövdesiz */ }
  return { status: res.status, body: json, type: res.headers.get('content-type') || '' };
}
const tokens = {};
async function apiToken(user) {
  if (tokens[user.username]) return tokens[user.username];
  await loginBudget();
  const r = await api(null, 'POST', '/api/auth/login/', { username: user.username, password: user.password });
  expect(r.status === 200, `API girişi ${user.username}: ${r.status}`);
  tokens[user.username] = r.body.access;
  return r.body.access;
}
async function waitRun(token, id, timeoutMs = 600000) {
  const until = Date.now() + timeoutMs;
  for (;;) {
    const r = await api(token, 'GET', `/api/analysis-runs/${id}/`);
    if (r.status === 200 && isTerminal(r.body)) return r.body;
    expect(Date.now() < until, `analiz ${id} zaman aşımı (${r.body && r.body.status})`);
    await sleep(1500);
  }
}

async function newPage(browser, viewport = { width: 1440, height: 900 }) {
  const context = await browser.newContext({ viewport, acceptDownloads: true });
  const page = await context.newPage();
  page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') consoleIssues.push(`${m.type()}: ${m.text()}`); });
  page.on('pageerror', (e) => consoleIssues.push(`pageerror: ${e.message}`));
  page.on('request', (r) => {
    const u = new URL(r.url());
    if (u.protocol === 'data:' || u.protocol === 'blob:') return;
    if (u.origin !== ORIGIN) foreignRequests.add(u.origin);
    if (u.pathname.startsWith('/api/')) { apiCalls.total += 1; if (u.origin === ORIGIN) apiCalls.sameOrigin += 1; }
  });
  return page;
}
async function login(page, user, { expectDashboard = true } = {}) {
  await loginBudget();
  await page.goto(`${FRONT}/login`);
  await page.getByLabel('Kullanıcı adı').fill(user.username);
  await page.getByLabel('Parola', { exact: true }).fill(user.password);
  await page.getByRole('button', { name: 'Giriş yap' }).click();
  if (expectDashboard) {
    await page.waitForURL((u) => !/^\/(login|forgot-password|reset-password|session-expired)/.test(u.pathname),
      { timeout: 20000 });
  }
}
async function logout(page) {
  await page.getByRole('button', { name: /Kullanıcı menüsü/ }).click();
  await page.getByRole('menuitem', { name: /Çıkış yap/ }).click();
  await page.waitForURL(/\/login$/);
}
async function shot(page, name) {
  await page.waitForTimeout(300);
  await page.screenshot({ path: path.join(SHOTS, `${name}.png`), fullPage: true });
}
// İstemci tarafı gezinme: tam sayfa yüklemesi olmadan rota değiştirir (bellekteki access token korunur).
async function nav(page, to) {
  await page.evaluate((p) => { window.history.pushState({}, '', p); window.dispatchEvent(new PopStateEvent('popstate')); }, to);
  await page.waitForTimeout(300);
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
  await page.waitForURL(/\/analyses\/\d+(\/summary)?$/, { timeout: 20000 });
  return Number(page.url().match(/\/analyses\/(\d+)/)[1]);
}
const summary = (page) => page.getByRole('region', { name: 'Analiz özeti' });
const compose = (...args) => execFileSync('docker', ['compose', ...args], { cwd: ROOT, stdio: 'pipe', timeout: 180000 });

(async () => {
  const { A, B, L, R } = CREDS;
  const state = {};
  const browser = await chromium.launch();
  const page = await newPage(browser);
  activePage = page;

  await step('FE-01', 'Production build nginx\'ten sunulur (Vite geliştirme sunucusu yok); giriş ekranı açılır', async () => {
    const res = await page.goto(`${FRONT}/login`);
    expect(res.status() === 200, `HTTP ${res.status()}`);
    const scripts = await page.locator('script[src]').evaluateAll((els) => els.map((e) => e.getAttribute('src')));
    expect(scripts.some((s) => /^\/assets\/index-[\w-]+\.js$/.test(s)) && !scripts.some((s) => s.includes('@vite')),
      `betikler: ${scripts}`);
    await page.getByRole('button', { name: 'Giriş yap' }).waitFor();
    return { status: res.status(), server: res.headers().server, scripts };
  });

  await step('FE-02', 'Gerçek kullanıcı A ile giriş (JWT); panel gerçek API verisiyle yüklenir', async () => {
    await login(page, A);
    await page.goto(`${FRONT}/projects`);
    await page.getByText(state.p2name = (await api(await apiToken(A), 'GET', `/api/projects/${PROJECT2}/`)).body.name).first()
      .waitFor({ timeout: 15000 });
    await shot(page, '01-proje-listesi');
    return { project_listed: state.p2name };
  });

  await step('FE-03', 'Doğrudan URL ve sayfa yenileme: oturum refresh token ile nginx üzerinden yenilenir', async () => {
    const refreshes = [];
    const onResp = (r) => { if (new URL(r.url()).pathname === '/api/auth/refresh/') refreshes.push(r.status()); };
    page.on('response', onResp);
    const visited = [];
    for (const p of [`/projects/${PROJECT2}`, '/projects', '/dashboard']) {
      const res = await page.goto(`${FRONT}${p}`);
      await page.waitForLoadState('networkidle');
      expect(res.status() === 200 && new URL(page.url()).pathname === p, `${p} → ${res.status()} ${page.url()}`);
      visited.push(p);
    }
    await page.reload();
    await page.waitForLoadState('networkidle');
    page.off('response', onResp);
    expect(refreshes.length >= 3 && refreshes.every((s) => s === 200), `refresh yanıtları: ${refreshes}`);
    expect(!(await page.getByText('Oturum süreniz doldu').count()), 'oturum düştü');
    return { visited, refresh_statuses: refreshes };
  });

  await step('FE-04', 'Arayüzden proje oluşturma (ZIP yükleme) ve bağımsız referans JSON yükleme (5 HTTP metodu)', async () => {
    await page.goto(`${FRONT}/projects/new`);
    state.p1name = `H8-02 Demo ${Date.now().toString(36)}`;
    await page.getByLabel('Proje adı').fill(state.p1name);
    await page.getByLabel('Proje arşivi').setInputFiles(DEMO_ZIP);
    await page.getByRole('button', { name: 'Projeyi yükle' }).click();
    await page.waitForURL(/\/projects\/\d+$/, { timeout: 30000 });
    state.p1 = Number(page.url().split('/').pop());
    await page.getByRole('button', { name: 'JSON yükle' }).click();
    await page.locator('input[type=file][accept*=json]').setInputFiles(DEMO_REF);
    await page.getByRole('button', { name: 'Doğrula ve kaydet' }).click();
    await page.getByRole('button', { name: 'REQ-ART-DELETE' }).waitFor({ timeout: 15000 });
    const refs = await api(await apiToken(A), 'GET', '/api/reference-requirements/');
    const items = (Array.isArray(refs.body) ? refs.body : (refs.body.results || [])).filter((r) => r.project === state.p1);
    await shot(page, '02-proje-ve-referans');
    expect(items.length === 5, `referans sayısı ${items.length}`);
    return { project_id: state.p1, reference_requirements: items.length };
  });

  await step('FE-05', 'Arayüzden proje güncelleme; liste gerçek kayıttan yeni adı gösterir', async () => {
    await page.goto(`${FRONT}/projects/${state.p1}/edit`);
    const name = page.getByLabel('Proje adı');
    await name.waitFor();
    state.p1name = `${state.p1name} (güncellendi)`;
    await name.fill(state.p1name);
    await page.getByRole('button', { name: 'Kaydet' }).click();
    await page.waitForURL(new RegExp(`/projects/${state.p1}$`), { timeout: 15000 });
    const db = await api(await apiToken(A), 'GET', `/api/projects/${state.p1}/`);
    expect(db.body.name === state.p1name, `API adı: ${db.body.name}`);
    await page.goto(`${FRONT}/projects`);
    await page.getByText(state.p1name).first().waitFor({ timeout: 10000 });
    return { name: db.body.name };
  });

  await step('FE-06', 'Model seçenekleri sunucudan gelir; anahtarsız Groq/Gemini "yapılandırılmamış", Ollama seçilebilir', async () => {
    const opts = await api(await apiToken(A), 'GET', '/api/analysis-runs/generation-options/');
    expect(opts.status === 200, `options ${opts.status}`);
    const raw = JSON.stringify(opts.body);
    expect(!/api_key|base_url|https?:\/\//i.test(raw), 'seçeneklerde anahtar/adres olmamalı');
    const byName = Object.fromEntries(opts.body.providers.map((p) => [p.provider, p]));
    await page.goto(`${FRONT}/projects/${state.p1}`);
    const form = startForm(page);
    await form.getByLabel('Yöntem').selectOption('HYBRID');
    const providerOptions = await form.getByLabel('LLM sağlayıcı').locator('option').allTextContents();
    for (const prov of ['GROQ', 'GEMINI']) {
      if (byName[prov] && !byName[prov].configured) {
        await form.getByLabel('LLM sağlayıcı').selectOption(prov);
        await form.getByRole('note').getByText(/sunucuda yapılandırılmamış/).waitFor({ timeout: 5000 });
      }
    }
    await form.getByLabel('LLM sağlayıcı').selectOption('OLLAMA');
    const uiModels = await form.getByLabel('Model', { exact: true }).locator('option').allTextContents();
    expect(JSON.stringify(uiModels) === JSON.stringify(byName.OLLAMA.models), `UI ${uiModels} ≠ API ${byName.OLLAMA.models}`);
    await shot(page, '03-yontem-ve-model-secimi');
    return { providers: opts.body.providers.map((p) => ({ provider: p.provider, configured: p.configured, models: p.models })),
      ui_provider_options: providerOptions };
  });

  await step('FE-07', 'Kural tabanlı analiz (demo projesi): AST ekranı GET/POST/PUT/PATCH/DELETE işlemlerini gösterir', async () => {
    const token = await apiToken(A);
    state.run1 = await startAnalysis(page, state.p1, { method: 'RULE_BASED' });
    const run = await waitRun(token, state.run1);
    expect(['COMPLETED', 'GENERATED'].includes(run.status), `durum ${run.status} ${run.error_code}`);
    const ast = await api(token, 'GET', `/api/analysis-runs/${state.run1}/ast/`);
    const methods = [...new Set(ast.body.operations.map((o) => o.http_method))].sort();
    expect(methods.join() === 'DELETE,GET,PATCH,POST,PUT', `metotlar ${methods}`);
    await page.goto(`${FRONT}/analyses/${state.run1}/endpoints`);
    const section = page.getByRole('region', { name: 'Kaynak kod analizi' });
    const n = ast.body.operations.length;
    await section.getByText(`${n} / ${n} işlem gösteriliyor`).waitFor({ timeout: 15000 });
    for (const m of ['GET', 'POST', 'PUT', 'PATCH', 'DELETE']) {
      await section.getByRole('group', { name: 'HTTP metodu' }).getByRole('button', { name: new RegExp(`^${m}`) }).waitFor();
    }
    await shot(page, '04-ast-bes-metot');
    return { run: state.run1, status: run.status, operations: n, methods };
  });

  await step('FE-08', 'Gerçek sandbox yürütmesi (destek_api): canlı ilerleme, test sonuçları, Pytest kodu ve güvenlik bulguları', async () => {
    const token = await apiToken(A);
    state.run2 = await startAnalysis(page, PROJECT2, { method: 'RULE_BASED' });
    // Arayüzden bağımsız, vekil üzerinden ~50 ms aralıkla API yoklaması: canlı ilerleme verisinin (sayaç, aşama, ETA)
    // dağıtımda gerçekten aktığını gösterir. Arayüz kendi yoklamasını 3 sn'de bir yapar.
    const snaps = [];
    const poller = (async () => {
      for (;;) {
        const r = (await api(token, 'GET', `/api/analysis-runs/${state.run2}/`)).body;
        const pr = r.progress || {};
        const ex = r.execution || {};
        const snap = { status: r.status, completed: pr.completed ?? null, running: pr.running ?? null, total: pr.total ?? null,
          phase: ex.phase ?? null, collected: ex.collected ?? null, eta_seconds: ex.eta_seconds ?? null };
        const key = JSON.stringify(snap);
        if (!snaps.length || snaps[snaps.length - 1].key !== key) snaps.push({ key, ...snap });
        if (isTerminal(r)) return;
        await sleep(50);
      }
    })();
    await page.goto(`${FRONT}/analyses/${state.run2}/results`);
    const live = new Set();
    const etaTexts = new Set();
    const uiStates = [];   // çalışma sürerken arayüzün gösterdiği durum etiketleri (sırayla, tekrarsız)
    const apiStates = [];  // aynı anlarda API'nin döndürdüğü durumlar
    const LABELS = ['Kuyrukta', 'Analiz ediliyor', 'Test üretiliyor', 'Doğrulanıyor', 'Çalıştırılıyor', 'Taranıyor', 'Tamamlandı', 'Başarısız'];
    const until = Date.now() + 600000;
    let run;
    for (;;) {
      const text = await page.locator('main').innerText().catch(() => '');
      for (const m of text.matchAll(/\b(\d+) \/ (\d+)\b/g)) live.add(m[0]);
      const eta = text.match(/Tahmini kalan süre\s*\n?\s*([^\n]+)/);
      if (eta) etaTexts.add(eta[1].trim());
      const label = LABELS.find((l) => text.includes(l));
      if (label && uiStates[uiStates.length - 1] !== label) uiStates.push(label);
      run = (await api(token, 'GET', `/api/analysis-runs/${state.run2}/`)).body;
      if (apiStates[apiStates.length - 1] !== run.status) apiStates.push(run.status);
      if (isTerminal(run)) break;
      expect(Date.now() < until, 'yürütme zaman aşımı');
      await sleep(400);
    }
    await poller;
    expect(run.status === 'COMPLETED', `durum ${run.status} ${run.error_code}`);
    const counts = run.execution && run.execution.counts || {};
    const executed = Object.values(counts).reduce((a, b) => a + b, 0);
    await page.reload();
    await page.getByText(`${executed} / ${executed}`).first().waitFor({ timeout: 15000 });
    await shot(page, '05-yurutme-sonuclari');
    const execs = await api(token, 'GET', `/api/analysis-runs/${state.run2}/executions/`);
    const rows = Array.isArray(execs.body) ? execs.body : (execs.body.results || []);
    await page.goto(`${FRONT}/analyses/${state.run2}/tests`);
    const list = page.getByRole('list', { name: 'Üretilen testler' });
    await list.waitFor({ timeout: 15000 });
    await list.getByRole('button').first().click();
    await page.getByRole('region', { name: 'Test ayrıntısı' }).getByText(/def test_/).first().waitFor({ timeout: 10000 });
    const f = await api(token, 'GET', `/api/analysis-runs/${state.run2}/findings/`);
    const findings = Array.isArray(f.body) ? f.body : (f.body.results || []);
    await page.goto(`${FRONT}/analyses/${state.run2}/findings`);
    await page.getByText('Araç durumları').first().waitFor({ timeout: 15000 });
    const classes = [...new Set(findings.map((x) => x.classification))].sort();
    for (const x of findings.slice(0, 3)) await page.getByText(x.title).first().waitFor({ timeout: 10000 });
    await shot(page, '06-guvenlik-bulgulari');
    // Her bulgu kartı bulguya özel bir düzeltme önerisi ("Öneri: …") taşımalı.
    const mainText = await page.locator('main').innerText();
    const remediation = mainText.split('\n').filter((l) => /^Öneri:/.test(l.trim()))
      .map((l) => ({ shown: l.trim().length > 'Öneri: '.length + 10, recommendation: l.trim().slice(0, 160) }));
    expect(remediation.length === findings.length, `${findings.length} bulgu, ${remediation.length} öneri`);
    for (const x of findings) expect(mainText.includes(x.title), `bulgu başlığı yok: ${x.title}`);
    expect(remediation.length && remediation.every((r) => r.shown), `öneri gösterilmeyen bulgu: ${JSON.stringify(remediation)}`);
    await shot(page, '06b-bulgu-duzeltme-onerisi');
    // Arayüz çalışmayı canlı izler: en az bir ara (terminal olmayan) durum etiketi gösterilmiş olmalı. destek_api'nin
    // 17 testi tek pytest oturumunda ~0,4 sn sürer; test bazındaki ara sayaçlar 3 sn'lik yoklamadan kısadır (README §5).
    const terminalLabels = new Set(['Tamamlandı', 'Başarısız']);
    expect(uiStates.some((l) => !terminalLabels.has(l)), `arayüz ara durum göstermedi: ${uiStates}`);
    return { run: state.run2, status: run.status, counts, executions_api: rows.length, live_progress_texts: [...live].slice(0, 12),
      eta_texts_seen: [...etaTexts].slice(0, 12), ui_states_seen: uiStates, api_states_seen: apiStates,
      findings: findings.length, classifications: classes, remediation,
      api_live_snapshots: snaps.map(({ key, ...rest }) => rest).slice(0, 40),
      api_live_intermediate_counts: [...new Set(snaps.filter((x) => x.status === 'EXECUTING' && x.completed !== null)
        .map((x) => `${x.completed}/${x.total}`))],
      api_eta_values_seen: [...new Set(snaps.map((x) => x.eta_seconds).filter((v) => v !== null))] };
  });

  if (OLLAMA) {
    await step('FE-09', 'HYBRID + gerçek Ollama (Compose ollama servisi): kullanılan sağlayıcı/model gerçek kayıttan gösterilir', async () => {
      const token = await apiToken(A);
      const opts = (await api(token, 'GET', '/api/analysis-runs/generation-options/')).body;
      const model = opts.providers.find((p) => p.provider === 'OLLAMA').default_model;
      state.run3 = await startAnalysis(page, PROJECT2, { method: 'HYBRID', provider: 'OLLAMA', model, fallback: true });
      const run = await waitRun(token, state.run3, 1500000);
      const g = run.generation || {};
      expect(['COMPLETED', 'GENERATED'].includes(run.status), `durum ${run.status} ${run.error_code}`);
      await page.goto(`${FRONT}/analyses/${state.run3}/summary`);
      const panel = page.getByLabel('Üretim yöntemi ve model');
      await panel.waitFor({ timeout: 15000 });
      const text = await panel.innerText();
      if (g.provider_used === 'OLLAMA') expect(text.includes(model), `panelde model yok: ${text.slice(0, 300)}`);
      await shot(page, '07-hibrit-ollama');
      return { run: state.run3, status: run.status, generation: { method_requested: g.method_requested, method_used: g.method_used,
        provider_used: g.provider_used, model_used: g.model_used, fallback_applied: g.fallback_applied, llm_calls: g.llm_calls } };
    });
  }

  await step('FE-10', 'Raporlama: JSON ve PDF raporu oluşturulur ve indirilir (gerçek rapor API\'si)', async () => {
    const out = {};
    for (const format of ['JSON', 'PDF']) {
      await page.goto(`${FRONT}/analyses/${state.run2}/report`);
      await page.getByRole('heading', { name: 'Bu analizin raporları' }).waitFor({ timeout: 15000 });
      await page.getByLabel(format).check();
      await page.getByRole('button', { name: `${format} raporu oluştur` }).click();
      const ready = page.getByTestId('report-ready');
      await ready.waitFor({ timeout: 120000 });
      const [dl] = await Promise.all([page.waitForEvent('download'), ready.getByRole('button', { name: `${format} indir` }).click()]);
      const file = await dl.path();
      const head = fs.readFileSync(file).subarray(0, 5).toString('latin1');
      out[format] = { name: dl.suggestedFilename(), bytes: fs.statSync(file).size, head: format === 'PDF' ? head : head[0] };
      expect(format === 'PDF' ? head === '%PDF-' : head[0] === '{', `${format} içeriği: ${head}`);
    }
    await shot(page, '08-rapor');
    return out;
  });

  await step('FE-11', 'Yetkisiz erişim: kullanıcı B, A\'nın analizini göremez ("bulunamadı"; veri sızmaz)', async () => {
    const pageB = await newPage(browser);
    await login(pageB, B);
    await pageB.goto(`${FRONT}/analyses/${state.run2}/summary`);
    await pageB.getByText('Analiz bulunamadı').waitFor({ timeout: 15000 });
    expect(!(await pageB.getByText(state.p2name).count()), 'B ekranında A verisi');
    const tokenB = await apiToken(B);
    const st = (await api(tokenB, 'GET', `/api/analysis-runs/${state.run2}/`)).status;
    const anon = (await api(null, 'GET', `/api/analysis-runs/${state.run2}/`)).status;
    await shot(pageB, '09-yetkisiz-erisim');
    await pageB.context().close();
    expect(st === 404 && anon === 401, `B=${st} anonim=${anon}`);
    return { user_b: st, anonymous: anon };
  });

  await step('FE-12', 'DEMO ayrımı: gerçek analiz ekranı "Örnek veri" uyarısı taşımaz; DEMO rotası taşır', async () => {
    await page.goto(`${FRONT}/analyses/${state.run2}/summary`);
    await summary(page).waitFor({ timeout: 15000 });
    expect(!(await page.getByText(/^Örnek veri/).count()), 'gerçek ekranda Örnek veri uyarısı');
    await page.goto(`${FRONT}/demo/analyses`);
    await page.getByRole('link', { name: /^#\d+/ }).first().click();
    await page.getByText(/Örnek veri/).first().waitFor({ timeout: 10000 });
  });

  await step('FE-13', 'Backend kesintisi: arayüz anlaşılır hata gösterir (ham HTML/iz yok); backend dönünce toparlanır', async () => {
    await page.goto(`${FRONT}/dashboard`);
    await page.waitForLoadState('networkidle');
    compose('stop', 'backend');
    let alertText = '';
    try {
      await nav(page, '/projects');
      // Hata, sayfanın boş/hata durumu bileşeniyle bildirilir (ör. "Projeler alınamadı").
      const alert = page.getByText(/alınamadı|kullanılamıyor|ulaşılamıyor/i).first();
      await alert.waitFor({ timeout: 30000 });
      alertText = await alert.innerText();
      await shot(page, '10-backend-kesintisi');
    } finally {
      compose('start', 'backend');
    }
    expect(alertText && !/<html|nginx|Traceback|502 Bad Gateway/i.test(alertText), `uyarı: ${alertText}`);
    for (let i = 0; i < 60; i += 1) { if ((await api(null, 'GET', '/api/health/ready/')).status === 200) break; await sleep(2000); }
    await page.goto(`${FRONT}/projects`);
    await page.getByText(state.p1name).first().waitFor({ timeout: 30000 });
    return { alert: alertText };
  });

  await step('FE-14', 'Oturum süresi dolması: geçersiz refresh token ile açılış oturum ekranına düşer; veri gösterilmez', async () => {
    const p = await newPage(browser);
    activePage = p;
    await login(p, A);
    await p.evaluate(() => window.sessionStorage.setItem('testkalkan.refresh', 'gecersiz.token.degeri'));
    await p.goto(`${FRONT}/projects/${state.p1}`);
    await p.waitForURL(/\/(login|session-expired)/, { timeout: 15000 });
    const url = new URL(p.url()).pathname;
    expect(!(await p.getByText(state.p1name).count()), 'oturum yokken proje verisi görünmemeli');
    await shot(p, '11-oturum-suresi-doldu');
    await p.context().close();
    return { landed: url };
  });

  activePage = page;
  await step('FE-15', 'Çıkış: korumalı sayfa açılmaz, eski refresh token sunucuda geçersizdir', async () => {
    const refresh = await page.evaluate(() => window.sessionStorage.getItem('testkalkan.refresh'));
    expect(refresh, 'refresh token yok');
    // Arayüz yerel oturumu hemen kapatır, sunucudaki kara listeye alma isteği arkadan gider. Eski token, sunucu
    // çıkışı işledikten SONRA denenir; aksi halde test kendi isteğiyle çıkışla yarışır (H8-06 temiz kurulum bulgusu).
    const serverLogout = page.waitForResponse((r) => new URL(r.url()).pathname === '/api/auth/logout/', { timeout: 15000 });
    await logout(page);
    const logoutStatus = (await serverLogout).status();
    expect(logoutStatus === 205, `sunucu çıkışı ${logoutStatus}`);
    await page.goto(`${FRONT}/analyses/${state.run2}/tests`);
    await page.waitForURL(/\/login$/, { timeout: 15000 });
    const reuse = await api(null, 'POST', '/api/auth/refresh/', { refresh });
    expect(reuse.status === 401, `çıkıştan sonra refresh ${reuse.status}`);
    return { server_logout: logoutStatus, refresh_after_logout: reuse.status };
  });

  activePage = page;
  await step('FE-16', 'Hesap kilitleme: 3 hatalı giriş sonrası arayüz kilidi bildirir; doğru parola da 15 dk reddedilir', async () => {
    const p = await newPage(browser);
    activePage = p;
    for (let i = 0; i < 3; i += 1) {
      await login(p, { username: L.username, password: `yanlis-${i}-parola` }, { expectDashboard: false });
      await p.waitForTimeout(800);
    }
    await p.getByText('Hesap kilitlendi').first().waitFor({ timeout: 10000 });
    await shot(p, '12-hesap-kilitlendi');
    await login(p, L, { expectDashboard: false });
    await p.waitForTimeout(1500);
    expect(!/\/dashboard$/.test(p.url()), 'kilitliyken doğru parola ile giriş yapıldı');
    await p.getByText('Hesap kilitlendi').first().waitFor({ timeout: 10000 });
    const text = await p.locator('main, body').first().innerText();
    await p.context().close();
    return { locked_message: (text.match(/Hesap kilitlendi[^\n]*/) || [''])[0], minutes_hint: /15 d/.test(text) };
  });

  await step('FE-17', 'Şifre sıfırlama: arayüzden istek → SMTP (mailpit) e-postası → bağlantı frontend\'e açılır → yeni parola ile giriş', async () => {
    expect(MAILPIT, 'mailpit adresi yok');
    const p = await newPage(browser);
    activePage = p;
    await p.goto(`${FRONT}/forgot-password`);
    await p.getByLabel('E-posta').fill(R.email);
    await p.getByRole('button', { name: /Bağlantı gönder/ }).click();
    let link = null;
    for (let i = 0; i < 40 && !link; i += 1) {
      await sleep(1000);
      const list = await (await fetch(`${MAILPIT}/api/v1/search?query=${encodeURIComponent(`to:${R.email}`)}`)).json();
      const msg = (list.messages || [])[0];
      if (!msg) continue;
      const full = await (await fetch(`${MAILPIT}/api/v1/message/${msg.ID}`)).json();
      const m = String(full.Text || '').match(/https?:\/\/\S+reset-password\?\S+/);
      if (m) link = m[0];
    }
    expect(link, 'sıfırlama e-postası gelmedi');
    // Bağlantı FRONTEND_PASSWORD_RESET_URL'den gelir (localhost); doğrulayıcı 127.0.0.1 ile açabilir: port ve yol aynı olmalı.
    const lu = new URL(link);
    expect(lu.port === new URL(FRONT).port && lu.pathname === '/reset-password' && ['localhost', '127.0.0.1'].includes(lu.hostname),
      `bağlantı ${lu.origin}${lu.pathname} frontend'e işaret etmiyor`);
    // Bağlantı aynı frontend'in (FRONT) kökeninde açılır: başka kökene istek sayılmaz, oturum deposu aynı kalır.
    await p.goto(`${FRONT}${lu.pathname}${lu.search}`);
    const pw = `Yeni-${Date.now().toString(36)}-Parola!9`;
    await p.getByLabel('Yeni parola').fill(pw);
    await p.getByLabel('Parola (tekrar)').fill(pw);
    // Onay yanıtı ve uygulamanın /login'e yönlendirmesi beklenir; yoksa sonraki gezinme isteği iptal eder.
    const [confirmRes] = await Promise.all([
      p.waitForResponse((r) => r.url().includes('/api/auth/password-reset/confirm') && r.request().method() === 'POST',
        { timeout: 15000 }),
      p.getByRole('button', { name: /Parolayı güncelle/ }).click(),
    ]);
    expect(confirmRes.ok(), `sıfırlama onayı HTTP ${confirmRes.status()}`);
    await p.waitForURL(/\/login$/, { timeout: 15000 });
    await login(p, { username: R.username, password: pw });
    await shot(p, '13-sifre-sifirlama-sonrasi-giris');
    await p.context().close();
    return { link_origin: lu.origin, link_path: lu.pathname, confirm_status: confirmRes.status() };
  });

  activePage = page;
  await step('FE-18', 'Arayüzden proje silme: onay sonrası liste güncellenir, API 404 döner', async () => {
    await login(page, A);
    // Silmeden önce projenin aktif analizi olmamalı (FE-07 bitti).
    await page.goto(`${FRONT}/projects/${state.p1}`);
    await page.getByRole('button', { name: 'Projeyi sil' }).click();
    await page.getByRole('dialog', { name: 'Projeyi sil' }).getByRole('button', { name: 'Sil', exact: true }).click();
    await page.waitForURL(/\/projects$/, { timeout: 15000 });
    await page.waitForLoadState('networkidle');
    expect(!(await page.getByText(state.p1name).count()), 'silinen proje listede');
    tokens[A.username] = null;
    const st = (await api(await apiToken(A), 'GET', `/api/projects/${state.p1}/`)).status;
    expect(st === 404, `silinen proje API ${st}`);
    return { api_status: st };
  });

  if (OLLAMA) {
    activePage = page;
    await step('FE-19', 'LLM tabanlı (DIRECT_LLM) + gerçek Ollama: istenen ve kullanılan yöntem/model gerçek kayıttan gösterilir', async () => {
      const token = await apiToken(A);  // sayfa FE-18'den beri A ile oturum açık
      const opts = (await api(token, 'GET', '/api/analysis-runs/generation-options/')).body;
      const model = opts.providers.find((p) => p.provider === 'OLLAMA').default_model;
      const id = await startAnalysis(page, PROJECT2, { method: 'DIRECT_LLM', provider: 'OLLAMA', model, fallback: true });
      const run = await waitRun(token, id, 1500000);
      const g = run.generation || {};
      expect(['COMPLETED', 'GENERATED'].includes(run.status), `durum ${run.status} ${run.error_code}`);
      expect(run.method === 'DIRECT_LLM' && g.method_requested !== 'RULE_BASED', `istenen yöntem ${run.method}`);
      await page.goto(`${FRONT}/analyses/${id}/summary`);
      const panel = page.getByLabel('Üretim yöntemi ve model');
      await panel.waitFor({ timeout: 15000 });
      const text = await panel.innerText();
      const used = { RULE_BASED: 'Kural tabanlı', DIRECT_LLM: 'LLM tabanlı', HYBRID: 'Hibrit' }[g.method_used];
      expect(text.includes('LLM tabanlı') && used && text.includes(used), `panel: ${text.slice(0, 300)}`);
      if (g.fallback_applied) expect(/Uygulandı/.test(text) && /kural tabanlı yöntemle tamamlandı/.test(text), 'fallback panelde yok');
      else expect(g.provider_used === 'OLLAMA' && text.includes(model), `kullanılan model panelde yok: ${text.slice(0, 300)}`);
      await shot(page, '14-llm-tabanli-ollama');
      return { run: id, status: run.status, generation: { method_requested: g.method_requested, method_used: g.method_used,
        provider_used: g.provider_used, model_used: g.model_used, fallback_applied: g.fallback_applied,
        llm_error_code: g.llm_error_code, generated_count: g.generated_count, llm_calls: g.llm_calls } };
    });
  }

  activePage = page;
  await step('FE-20', 'Fallback: yapılandırılmamış Groq + fallback açık → kural tabanlı üretim; arayüz fallback\'i ve nedenini gösterir', async () => {
    const token = await apiToken(A);  // sayfa FE-18'den beri A ile oturum açık
    const opts = (await api(token, 'GET', '/api/analysis-runs/generation-options/')).body;
    const groq = opts.providers.find((p) => p.provider === 'GROQ');
    expect(groq && !groq.configured, 'bu senaryo Groq anahtarı olmayan ortam içindir');
    await page.goto(`${FRONT}/projects/${PROJECT2}`);
    const form = startForm(page);
    await form.getByLabel('Yöntem').selectOption('DIRECT_LLM');
    await form.getByLabel('LLM sağlayıcı').selectOption('GROQ');
    await form.getByText(/yapılandırılmamış; analiz başlarsa testler kural tabanlı yöntemle üretilir/).waitFor({ timeout: 5000 });
    const id = await startAnalysis(page, PROJECT2, { method: 'DIRECT_LLM', provider: 'GROQ', fallback: true });
    const run = await waitRun(token, id, 600000);
    const g = run.generation || {};
    expect(g.fallback_applied === true && g.method_used === 'RULE_BASED', `fallback ${g.fallback_applied} ${g.method_used}`);
    await page.goto(`${FRONT}/analyses/${id}/summary`);
    const panel = page.getByLabel('Üretim yöntemi ve model');
    await panel.waitFor({ timeout: 15000 });
    const text = await panel.innerText();
    expect(/Uygulandı/.test(text) && /bu testler LLM çıktısı değildir/.test(text), `panel: ${text.slice(0, 400)}`);
    await shot(page, '15-fallback-gosterimi');
    return { run: id, status: run.status, fallback_applied: g.fallback_applied, method_used: g.method_used,
      llm_error_code: g.llm_error_code, panel_note: (text.match(/[^\n]*LLM çıktısı değildir[^\n]*/) || [''])[0] };
  });

  await step('FE-21', 'API hatası: yapılandırılmamış Groq + fallback kapalı → sunucu 503 llm_provider_unavailable ile reddeder; arayüz anlaşılır hata gösterir, run oluşmaz', async () => {
    const token = await apiToken(A);
    const before = (await api(token, 'GET', `/api/analysis-runs/?project=${PROJECT2}`)).body;
    const countBefore = Array.isArray(before) ? before.length : before.count;
    await page.goto(`${FRONT}/projects/${PROJECT2}`);
    const form = startForm(page);
    await form.getByLabel('Yöntem').selectOption('DIRECT_LLM');
    await form.getByLabel('LLM sağlayıcı').selectOption('GROQ');
    await form.getByLabel('Birincil model erişilemezse yedeğe (fallback) geçilsin').uncheck();
    const [res] = await Promise.all([
      page.waitForResponse((r) => /\/api\/analysis-runs\/$/.test(new URL(r.url()).pathname) && r.request().method() === 'POST'),
      form.getByRole('button', { name: 'Analiz başlat' }).click(),
    ]);
    const alert = form.getByRole('alert').first();
    await alert.waitFor({ timeout: 10000 });
    const msg = (await alert.innerText()).trim();
    // Sözleşme (backend/core/api/views.py): kayıt/görev oluşturulmadan 503 `llm_provider_unavailable`. Yanıtın
    // nginx'in genel 503'ü değil backend'in kendi hatası olduğu `code` alanından doğrulanır.
    const body = await res.json().catch(() => ({}));
    expect(res.status() === 503 && body.code === 'llm_provider_unavailable', `yanıt ${res.status()} ${JSON.stringify(body)}`);
    // Arayüz nedeni ve çözümü söylemeli (genel "beklenmeyen hata" değil); sunucu metni değil istemci metni gösterilir.
    expect(/LLM sağlayıcısı sunucuda yapılandırılmamış/.test(msg) && !/beklenmeyen bir hata|<html|Traceback/i.test(msg),
      `hata metni: ${msg}`);
    expect(/\/projects\/\d+$/.test(new URL(page.url()).pathname), `sayfadan ayrıldı: ${page.url()}`);
    const after = (await api(token, 'GET', `/api/analysis-runs/?project=${PROJECT2}`)).body;
    const countAfter = Array.isArray(after) ? after.length : after.count;
    expect(countAfter === countBefore, `run oluştu: ${countBefore} -> ${countAfter}`);
    await shot(page, '16-api-hatasi');
    return { http_status: res.status(), code: body.code, message: msg.slice(0, 200), runs_before: countBefore, runs_after: countAfter };
  });

  await step('FE-22', 'Başarısız analiz: endpoint\'siz Django projesi → FAILED; arayüz hatayı açıklar, yürütme "tamamlandı" gösterilmez', async () => {
    const token = await apiToken(A);
    const id = await startAnalysis(page, PROJECT_EMPTY, { method: 'RULE_BASED' });
    const run = await waitRun(token, id, 300000);
    expect(run.status === 'FAILED' && run.error_code, `durum ${run.status} ${run.error_code}`);
    await page.goto(`${FRONT}/analyses/${id}/summary`);
    await page.getByText('Başarısız').first().waitFor({ timeout: 15000 });
    const main = await page.locator('main').innerText();
    expect(run.error_message && main.includes(run.error_message), `hata mesajı gösterilmedi: ${run.error_message}`);
    expect(!/test yürütüldü/.test(main) || /Yürütme tamamlanamadı|çalıştırılmadı/.test(main), 'başarısız run yürütülmüş gibi gösterildi');
    expect(!/Traceback|<html/i.test(main), 'ham hata metni gösterildi');
    // Yürütme kartı nedeni doğru söylemeli; "motor bağlandığında" gibi dağıtımda geçersiz ifade olmamalı.
    expect(/yürütme aşamasına gelmeden sonlandı/.test(main) && !/bağlandığında/.test(main), 'yürütme kartı metni yanlış');
    await shot(page, '17-basarisiz-analiz');
    return { run: id, status: run.status, error_code: run.error_code, error_message: run.error_message };
  });

  await step('FE-23', 'Tüm API istekleri aynı kökenden (/api/ nginx vekili); başka kökene istek yok; CSP ihlali yok', async () => {
    const csp = consoleIssues.filter((m) => /Content Security Policy|Refused to (load|execute|apply|connect)/i.test(m));
    expect(foreignRequests.size === 0, `başka kökenler: ${[...foreignRequests]}`);
    expect(apiCalls.total > 0 && apiCalls.total === apiCalls.sameOrigin, JSON.stringify(apiCalls));
    expect(csp.length === 0, csp.join(' | '));
    return { api_requests: apiCalls.total, foreign_origins: [...foreignRequests], csp_violations: csp.length };
  });

  await browser.close();
  const result = { front: FRONT, steps, passed: steps.filter((s) => s.ok).length, total: steps.length,
    console_issues: consoleIssues.slice(0, 50) };
  fs.writeFileSync(OUT, `${JSON.stringify(result, null, 2)}\n`);
  console.log(`${result.passed}/${result.total} PASS`);
  process.exit(result.passed === result.total ? 0 : 1);
})().catch((e) => { console.error(e); process.exit(2); });
