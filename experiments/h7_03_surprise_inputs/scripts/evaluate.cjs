// H7-03 / Issue #54 — sürpriz girdi değerlendirmesinin orkestratörü (gözlem toplayıcı).
//
// Değerlendirilen sistem GERÇEK MVP'dir: Django/DRF API + Celery worker + Redis + PostgreSQL + Docker sandbox
// (+ isteğe bağlı gerçek Ollama). Bu betik yalnızca API istekleri yapar ve yanıtları/DB sondalarını HAM GÖZLEM
// olarak kaydeder; senaryo başarısına karar vermez (karar: score.py, dondurulmuş manifestle).
//
//   node evaluate.cjs deterministic   # kural tabanlı tüm aileler, geçersiz girdiler, sağlayıcı yapılandırma
//                                     # hataları, sandbox probları, sahiplik, arayüz gözlemi
//   node evaluate.cjs llm             # gerçek Ollama ile DIRECT_LLM ve HYBRID (ortak alt küme) + model/zaman aşımı
'use strict';

const { spawn, execFileSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const MODE = process.argv[2] || 'deterministic';
const HERE = __dirname;
const H703 = path.resolve(HERE, '..');
const ROOT = path.resolve(H703, '../..');
const BACKEND = path.join(ROOT, 'backend');
const API = 'http://127.0.0.1:8000';
const FRONT = 'http://localhost:5173';
const OUT = process.env.H703_OUT || path.join(os.tmpdir(), 'h703-out');
const WORK = process.env.E2E_WORK_DIR || fs.mkdtempSync(path.join(os.tmpdir(), 'h703-'));
const CREDS = JSON.parse(fs.readFileSync(process.env.E2E_CREDS, 'utf8'));
const MANIFEST = JSON.parse(fs.readFileSync(path.join(H703, 'scenario_manifest.json'), 'utf8'));
const SANDBOX_PROBE = path.join(ROOT, 'e2e/h7-02/sandbox_probe.py');
const DB_PROBE = path.join(ROOT, 'e2e/h5-03/db_probe.py');
const OLLAMA_MODEL = process.env.H703_OLLAMA_MODEL || 'qwen2.5-coder:1.5b';
const MISSING_MODEL = 'olmayan-model:0.5b';
const baseEnv = { ...process.env, ...JSON.parse(process.env.E2E_BACKEND_ENV || '{}') };
let env = { ...baseEnv };

fs.mkdirSync(OUT, { recursive: true });
const obs = { mode: MODE, commit: process.env.GITHUB_SHA || null, head_sha: process.env.H703_HEAD_SHA || null,
  workflow_run: process.env.GITHUB_RUN_ID ? `${process.env.GITHUB_SERVER_URL}/${process.env.GITHUB_REPOSITORY}/actions/runs/${process.env.GITHUB_RUN_ID}` : null,
  started_at: new Date().toISOString(), runs: {}, api: {}, provider: {}, ownership: {}, ui: {}, cleanup: null, errors: [] };
let backend = null;
let worker = null;
const log = (m) => process.stdout.write(`${m}\n`);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const save = () => fs.writeFileSync(path.join(OUT, `observations-${MODE}.json`), `${JSON.stringify(obs, null, 2)}\n`);

// ------------------------------------------------------------------------------------------ süreçler
async function startBackend() {
  const logf = fs.openSync(path.join(WORK, `backend-${MODE}.log`), 'a');
  backend = spawn('python', ['manage.py', 'runserver', '127.0.0.1:8000', '--noreload'], { cwd: BACKEND, env, stdio: ['ignore', logf, logf] });
  for (let i = 0; i < 80; i += 1) {
    try { if ((await fetch(`${API}/api/auth/me/`)).status === 401) return; } catch { /* açılıyor */ }
    await sleep(500);
  }
  throw new Error('backend başlamadı');
}
async function startWorker() {
  const logPath = path.join(WORK, `celery-worker-${MODE}.log`);
  worker = spawn('celery', ['-A', 'config', 'worker', '--pool=solo', '--loglevel=INFO', '-n', `h703-${process.pid}-${Date.now()}@%h`,
    '--without-gossip', '--without-mingle', '--without-heartbeat'], { cwd: BACKEND, env, stdio: ['ignore', fs.openSync(logPath, 'a'), 'pipe'] });
  let ready = false;
  worker.stderr.on('data', (c) => { fs.appendFileSync(logPath, c); if (/\bready\./.test(String(c))) ready = true; });
  for (let i = 0; i < 160 && !ready; i += 1) await sleep(250);
  if (!ready) throw new Error('Celery worker hazır olmadı');
}
async function stop(proc) {
  if (!proc || proc.exitCode !== null) return;
  proc.kill('SIGTERM');
  await new Promise((r) => { proc.once('exit', r); setTimeout(r, 15000); });
}
async function restart(extraEnv) {
  await stop(worker); await stop(backend);
  env = { ...baseEnv, ...extraEnv };
  await startBackend(); await startWorker();
}

// ------------------------------------------------------------------------------------------ API
async function token(user) {
  const r = await fetch(`${API}/api/auth/login/`, { method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ username: user.username, password: user.password }) });
  if (r.status !== 200) throw new Error(`giriş ${r.status}`);
  return (await r.json()).access;
}
async function api(tok, method, url, body, raw) {
  const headers = tok ? { authorization: `Bearer ${tok}` } : {};
  if (body && !raw) headers['content-type'] = 'application/json';
  const r = await fetch(`${API}${url}`, { method, headers, body: raw ? body : (body ? JSON.stringify(body) : undefined) });
  let json = null;
  try { json = await r.json(); } catch { /* gövdesiz */ }
  return { status: r.status, body: json };
}
const listOf = (b) => (Array.isArray(b) ? b : (b && Array.isArray(b.results) ? b.results : []));
const probe = (script, ...a) => {
  try { return JSON.parse(execFileSync('python', [script, ...a.map(String)], { cwd: BACKEND, env, encoding: 'utf8' }).trim().split('\n').pop()); }
  catch (e) { return { probe_error: String(e.message || e).slice(0, 300) }; }
};
const docker = (...a) => { try { return execFileSync('docker', a, { encoding: 'utf8' }).trim(); } catch { return ''; } };
const sanitizeError = (b) => (b && typeof b === 'object' ? { code: b.code ?? null, detail: typeof b.detail === 'string' ? b.detail.slice(0, 300) : null,
  fields: Object.keys(b).filter((k) => !['code', 'detail', 'request_id'].includes(k)), request_id_present: Boolean(b.request_id) } : b);

// ------------------------------------------------------------------------------------------ arşivler
function zipProject(project, opts = {}) {
  const out = path.join(WORK, `${opts.name || project}-${Date.now()}.zip`);
  const spec = JSON.stringify({ src: path.join(H703, opts.base || 'fixtures', project), prefix: `${project}/`, ...opts.variant ? { variant: opts.variant } : {},
    extra: opts.extra || {} });
  execFileSync('python', ['-c', `
import json, sys, zipfile, pathlib
s = json.loads(sys.argv[1]); out = sys.argv[2]; root = pathlib.Path(s["src"]); v = s.get("variant") or {}
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for p in sorted(root.rglob("*")):
        if not p.is_file() or "__pycache__" in p.parts: continue
        rel = p.relative_to(root).as_posix()
        if any(rel.startswith(x) for x in v.get("drop_prefix", [])): continue
        data = p.read_text(encoding="utf-8")
        if rel in v.get("append", {}): data += v["append"][rel]
        if rel in v.get("prepend", {}): data = v["prepend"][rel] + data
        rep = v.get("replace", {})
        if rel in rep: data = data.replace(rep[rel], rep["with"])
        z.writestr(s["prefix"] + rel, data)
    for name, text in s["extra"].items(): z.writestr(name, text)
`, spec, out]);
  return out;
}
async function upload(tok, name, filePath, fileName, type = 'application/zip') {
  const form = new FormData();
  form.append('name', name);
  form.append('archive', new Blob([fs.readFileSync(filePath)], { type }), fileName);
  return api(tok, 'POST', '/api/projects/', form, true);
}
async function uploadRefs(tok, projectId, items) {
  const res = [];
  for (const item of items) {
    const r = await api(tok, 'POST', '/api/reference-requirements/', { ...item, project: projectId, source: 'JSON_UPLOAD' });
    res.push({ code: item.requirement_code, status: r.status, error: r.status >= 400 ? sanitizeError(r.body) : null });
  }
  return res;
}
const refs = (name, base = 'references') => JSON.parse(fs.readFileSync(path.join(H703, base, `${name}.json`), 'utf8'));

// ------------------------------------------------------------------------------------------ çalıştırma izleme
const TERMINAL = ['COMPLETED', 'FAILED', 'CANCELLED'];
const DONE = ['PASS', 'FAIL', 'ERROR', 'TIMEOUT', 'SKIPPED', 'STOPPED', 'NOT_RUN'];
async function watch(tok, runId, seconds = 900, onSnap) {
  const snaps = [];
  const t0 = Date.now();
  let generatedSince = null;
  let body = null;
  while (Date.now() - t0 < seconds * 1000) {
    const r = await api(tok, 'GET', `/api/analysis-runs/${runId}/`);
    body = r.body || {};
    const ex = body.execution || {};
    const counts = ex.counts || null;
    const done = counts ? Object.entries(counts).filter(([k]) => DONE.includes(k)).reduce((s, [, v]) => s + v, 0) : null;
    const total = counts ? Object.values(counts).reduce((s, v) => s + v, 0) : null;
    const snap = { at: new Date().toISOString(), t_ms: Date.now() - t0, status: body.status, state: ex.state ?? null,
      collected: ex.collected ?? null, done, total, counts, percent: ex.percent ?? null, eta_seconds: ex.eta_seconds ?? null };
    snaps.push(snap);
    if (onSnap) await onSnap(snap);
    if (TERMINAL.includes(body.status)) break;
    if (body.status === 'GENERATED' && (!ex.state || ['UNAVAILABLE', 'QUEUE_ERROR'].includes(ex.state))) {
      generatedSince = generatedSince ?? Date.now();
      if (Date.now() - generatedSince > 20000) break;  // yürütme başlamadı (ör. yürütülebilir test yok)
    } else generatedSince = null;
    await sleep(250);
  }
  return { snaps, final: body };
}

async function collectRun(key, tok, runId, extra = {}) {
  const w = await watch(tok, runId, extra.timeout || 900, extra.onSnap);
  const detail = (await api(tok, 'GET', `/api/analysis-runs/${runId}/`)).body;
  const ast = (await api(tok, 'GET', `/api/analysis-runs/${runId}/ast/`)).body;
  const executions = listOf((await api(tok, 'GET', `/api/analysis-runs/${runId}/executions/?attempt=latest`)).body)
    .map((e) => ({ requirement_code: e.requirement_code, test_name: e.test_name, status: e.status, error_type: e.error_type,
      error_origin: e.error_origin, duration_ms: e.duration_ms, observed_status: e.observed_status, attempt: e.attempt_number,
      skip_reason: e.skip_reason, summary: (e.error_summary || '').slice(0, 240) }));
  const findings = listOf((await api(tok, 'GET', `/api/analysis-runs/${runId}/findings/`)).body)
    .map((f) => ({ rule_id: f.rule_id, title: f.title, source: f.source, sources: f.sources, classification: f.classification,
      severity: f.severity, confidence: f.confidence, owasp_category: f.owasp_category, recommendation_key: f.recommendation_key,
      recommendation: (f.recommendation || '').slice(0, 200), file_path: f.file_path, line_number: f.line_number,
      requirement_code: f.evidence && f.evidence.requirement_code }));
  const gtests = listOf((await api(tok, 'GET', `/api/generated-tests/?analysis_run=${runId}`)).body)
    .map((t) => ({ requirement_code: t.requirement_code, test_name: t.test_name, generation_method: t.generation_method,
      validation_status: t.validation_status, repair_count: t.repair_count, http_method: t.http_method ?? null }));
  const gen = detail && detail.generation;
  obs.runs[key] = { run_id: runId, project_id: extra.projectId ?? null, final_status: detail && detail.status,
    error_code: detail && detail.error_code, error_message: detail && detail.error_message ? String(detail.error_message).slice(0, 300) : null,
    generation: gen, execution: detail && detail.execution, security: detail && detail.security,
    ast: ast ? { status: ast.status, available: ast.available, stats: ast.stats, unresolved: ast.unresolved || ast.uncertainties || null,
      operations: (ast.operations || []).map((o) => ({ path: o.path, http_method: o.http_method, view_type: o.view && o.view.type,
        permission_classes: o.authorization && o.authorization.permission_classes, object_level: o.authorization && o.authorization.object_level,
        required_unsafe: o.authentication && o.authentication.required_unsafe, uncertainties: o.uncertainties || [] })),
      raw_keys: Object.keys(ast) } : null,
    executions, findings, generated_tests: gtests,
    db: probe(SANDBOX_PROBE, 'run', runId), llm: probe(DB_PROBE, 'llm-run', runId), snapshots: w.snaps, ...extra.meta || {} };
  save();
  return obs.runs[key];
}

async function projectWithRefs(tok, key, project, refItems, opts = {}) {
  const zip = zipProject(opts.zipProject || project, opts);
  const up = await upload(tok, `H7-03 ${key} ${Date.now().toString(36)}`, zip, `${key}.zip`);
  if (up.status !== 201) return { up, projectId: null, refs: [] };
  const r = refItems ? await uploadRefs(tok, up.body.id, refItems) : [];
  return { up, projectId: up.body.id, refs: r };
}

async function runOn(tok, key, projectId, method = 'RULE_BASED', extra = {}) {
  const body = { project: projectId, method, ...extra.body || {} };
  const c = await api(tok, 'POST', '/api/analysis-runs/', body);
  if (c.status !== 201) {
    obs.runs[key] = { create_status: c.status, create_error: sanitizeError(c.body), request: body };
    save();
    return obs.runs[key];
  }
  const r = await collectRun(key, tok, c.body.id, { ...extra, projectId });
  r.create_status = c.status;
  r.request = body;
  save();
  return r;
}

async function step(name, fn) {
  try { log(`▶ ${name}`); await fn(); log(`✓ ${name}`); }
  catch (e) { obs.errors.push({ step: name, error: String(e && e.message ? e.message : e).slice(0, 500) }); log(`✗ ${name}: ${e && e.message}`); save(); }
}

// ------------------------------------------------------------------------------------------ deterministik
async function deterministic(tokA, tokB) {
  let chromium = null;
  try { ({ chromium } = require('playwright')); } catch { /* tarayıcı isteğe bağlı */ }
  const browser = chromium ? await chromium.launch() : null;
  const page = browser ? await (await browser.newContext({ viewport: { width: 1440, height: 900 } })).newPage() : null;
  const shots = path.join(OUT, 'ekran-goruntuleri');
  fs.mkdirSync(shots, { recursive: true });
  if (page) {
    await page.goto(`${FRONT}/login`);
    await page.getByLabel('Kullanıcı adı').fill(CREDS.A.username);
    await page.getByLabel('Parola').fill(CREDS.A.password);
    await page.getByRole('button', { name: 'Giriş yap' }).click();
    await page.waitForURL(/\/dashboard$/, { timeout: 20000 });
  }
  const ids = {};
  for (const project of ['randevu_api', 'ekipman_api', 'destek_api', 'etkinlik_api', 'gozcu_api', 'bellek_api']) {
    await step(`kural tabanlı: ${project}`, async () => {
      const p = await projectWithRefs(tokA, project, project, refs(project));
      obs.api[`upload_${project}`] = { status: p.up.status, refs: p.refs };
      if (!p.projectId) throw new Error(`yükleme ${p.up.status}`);
      ids[project] = p.projectId;
      let onSnap = null;
      if (false && project === 'gozcu_api' && page) {
        // Bilinen sorun (H7-02 devir §3.7): ilerleme çubuğu ile liste sayımı eşzamanlılığı — arayüzde örnekle.
        obs.ui.sync_samples = [];
        let opened = false;
        onSnap = async (snap) => {
          if (!opened && snap.status) { opened = true; await page.goto(`${FRONT}/analyses/${obs.ui.gozcu_run}/results`).catch(() => {}); }
          if (snap.t_ms % 1000 < 300 && opened) {
            const txt = await page.locator('body').innerText().catch(() => '');
            const pm = txt.match(/%\s?([\d.,]+)/);
            const lm = txt.match(/Sonuçlanan test\s*\n?\s*(\d+)\s*\/\s*(\d+)/);
            obs.ui.sync_samples.push({ t_ms: snap.t_ms, api_done: snap.done, api_total: snap.total,
              ui_percent: pm ? Number(pm[1].replace(',', '.')) : null, ui_list_done: lm ? Number(lm[1]) : null, ui_list_total: lm ? Number(lm[2]) : null,
              eta_card: /Tahmini kalan süre/.test(txt) });
          }
        };
      }
      const c = await api(tokA, 'POST', '/api/analysis-runs/', { project: p.projectId, method: 'RULE_BASED' });
      if (c.status !== 201) { obs.runs[`${project}:RULE_BASED`] = { create_status: c.status, create_error: sanitizeError(c.body) }; return; }
      if (project === 'gozcu_api') obs.ui.gozcu_run = c.body.id;
      const r = await collectRun(`${project}:RULE_BASED`, tokA, c.body.id, { projectId: p.projectId, onSnap });
      r.create_status = 201;
      if (page && ['destek_api', 'randevu_api', 'gozcu_api'].includes(project)) {
        await page.goto(`${FRONT}/analyses/${c.body.id}/results`);
        await page.waitForTimeout(2500);
        await page.screenshot({ path: path.join(shots, `${project}-sonuclar.png`), fullPage: true });
        await page.goto(`${FRONT}/analyses/${c.body.id}/findings`);
        await page.waitForTimeout(2500);
        await page.screenshot({ path: path.join(shots, `${project}-bulgular.png`), fullPage: true });
      }
    });
  }

  // --- geçersiz arşivler
  await step('arşiv negatifleri', async () => {
    const bad = path.join(WORK, 'bozuk.zip');
    fs.writeFileSync(bad, Buffer.from('PK\u0003\u0004bu-bir-zip-degil-0123456789'.repeat(4)));
    obs.api.upload_corrupt_zip = { ...(await upload(tokA, 'H7-03 bozuk zip', bad, 'bozuk.zip')) };
    const txt = path.join(WORK, 'notlar.txt');
    fs.writeFileSync(txt, 'Bu bir arşiv değil, düz metin.\n');
    obs.api.upload_text_file = await upload(tokA, 'H7-03 düz metin', txt, 'notlar.txt', 'text/plain');
    const noEntry = zipProject('ekipman_api', { name: 'girissiz', variant: { drop_prefix: ['manage.py', 'ekipman_projesi/', 'ekipman/'] },
      extra: { 'belgeler/README.md': '# Not\n', 'paket/modeller.py': 'X = 1\n' } });
    obs.api.upload_no_entrypoint = await upload(tokA, 'H7-03 giriş noktası yok', noEntry, 'girissiz.zip');
    const trav = zipProject('ekipman_api', { name: 'asim', extra: { '../kacak.py': 'print("kacak")\n', 'ekipman_api/../../kacak2.py': 'X = 2\n' } });
    const t = await upload(tokA, 'H7-03 yol aşımı', trav, 'asim.zip');
    obs.api.upload_traversal = { status: t.status, error: t.status >= 400 ? sanitizeError(t.body) : null,
      body_excerpt: t.status === 201 ? JSON.stringify(t.body).slice(0, 2500) : null, project_id: t.status === 201 ? t.body.id : null };
    if (t.status === 201) {
      await uploadRefs(tokA, t.body.id, refs('ekipman_varyant'));
      await runOn(tokA, 'traversal:RULE_BASED', t.body.id);
    }
    for (const k of ['upload_corrupt_zip', 'upload_text_file', 'upload_no_entrypoint']) {
      const v = obs.api[k];
      obs.api[k] = { status: v.status, error: v.status >= 400 ? sanitizeError(v.body) : null, project_id: v.status === 201 ? v.body.id : null };
    }
    save();
  });

  // --- referans negatifleri
  await step('referans negatifleri', async () => {
    const p = await projectWithRefs(tokA, 'referanssiz', 'ekipman_api', null);
    const r = await api(tokA, 'POST', '/api/analysis-runs/', { project: p.projectId, method: 'RULE_BASED' });
    obs.api.run_without_reference = { status: r.status, error: sanitizeError(r.body), project_id: p.projectId };
    const runs = await api(tokA, 'GET', `/api/analysis-runs/?project=${p.projectId}`);
    // Liste filtresi desteklenmeyebilir: yalnızca bu projeye ait kayıtlar sayılır.
    obs.api.run_without_reference.runs_after = listOf(runs.body).filter((x) => x.project === p.projectId).length;
    const m = await api(tokA, 'POST', '/api/reference-requirements/', { project: p.projectId, requirement_code: 'BOZUK-01', category: 'ACCESS_RULE',
      title: 'Biçimsiz', specification: 'bu bir nesne değil', source: 'JSON_UPLOAD' });
    obs.api.reference_malformed = { status: m.status, error: sanitizeError(m.body) };
    const base = refs('ekipman_varyant').filter((i) => i.category === 'ROLE');
    const variants = [
      ['reference_unknown_role', { requirement_code: 'VRY-ROL', category: 'ACCESS_RULE', title: 'Tanınmayan rol', expected_result: 'x',
        specification: { schema_version: 1, endpoint: '/api/ekipmanlar/', method: 'GET', expected_status_by_role: { misafir_x: 200 } } }],
      ['reference_endpoint_mismatch', { requirement_code: 'VRY-YOL', category: 'ACCESS_RULE', title: 'Olmayan uç', expected_result: 'x',
        specification: { schema_version: 1, endpoint: '/api/olmayan-uc/1/', method: 'GET', expected_status_by_role: { kullanici: 200 } } }],
      ['reference_template_path', { requirement_code: 'VRY-SAB', category: 'ACCESS_RULE', title: 'Şablon yol', expected_result: 'x',
        specification: { schema_version: 1, endpoint: '/api/ekipmanlar/{pk}/', method: 'GET', expected_status_by_role: { kullanici: 200 } } }],
    ];
    const q = await projectWithRefs(tokA, 'referans_varyant', 'ekipman_api', [...base, refs('ekipman_api').find((i) => i.requirement_code === 'EKP-01')]);
    for (const [key, item] of variants) {
      const res = await uploadRefs(tokA, q.projectId, [item]);
      obs.api[key] = { status: res[0].status, error: res[0].error, requirement_code: item.requirement_code };
    }
    await runOn(tokA, 'referans_varyant:RULE_BASED', q.projectId);
    save();
  });

  // --- proje varyantları
  for (const [vk, v] of Object.entries(MANIFEST.variants)) {
    await step(`varyant: ${vk}`, async () => {
      const p = await projectWithRefs(tokA, vk, v.base, refs('ekipman_varyant'), { name: vk, variant: v });
      obs.api[`upload_${vk}`] = { status: p.up.status, error: p.up.status >= 400 ? sanitizeError(p.up.body) : null };
      if (p.projectId) await runOn(tokA, `${vk}:RULE_BASED`, p.projectId);
    });
  }

  // --- v1.1 ek ölçüm: modele bağlı tek uç eklenmiş sandbox gözlem fixture'ları (sonuçlar ayrı raporlanır)
  for (const project of ['gozcu_api_v11', 'bellek_api_v11']) {
    await step(`v1.1 ek ölçüm: ${project}`, async () => {
      const p = await projectWithRefs(tokA, project, project, refs(project, 'v1_1/references'), { base: 'v1_1/fixtures' });
      obs.api[`upload_${project}`] = { status: p.up.status, refs: p.refs };
      if (!p.projectId) throw new Error(`yükleme ${p.up.status}`);
      const c = await api(tokA, 'POST', '/api/analysis-runs/', { project: p.projectId, method: 'RULE_BASED' });
      if (c.status !== 201) { obs.runs[`${project}:RULE_BASED`] = { create_status: c.status, create_error: sanitizeError(c.body) }; return; }
      let onSnap = null;
      if (project === 'gozcu_api_v11' && page) {
        obs.ui.sync_run = c.body.id;
        obs.ui.sync_samples = [];
        await page.goto(`${FRONT}/analyses/${c.body.id}/results`).catch(() => {});
        let last = 0;
        onSnap = async (snap) => {
          if (snap.t_ms - last < 900) return;
          last = snap.t_ms;
          const txt = await page.locator('body').innerText().catch(() => '');
          const pm = txt.match(/%\s?([\d.,]+)/);
          const lm = txt.match(/Sonuçlanan test\s*\n?\s*(\d+)\s*\/\s*(\d+)/);
          obs.ui.sync_samples.push({ t_ms: snap.t_ms, status: snap.status, api_done: snap.done, api_total: snap.total,
            ui_percent: pm ? Number(pm[1].replace(',', '.')) : null, ui_list_done: lm ? Number(lm[1]) : null,
            ui_list_total: lm ? Number(lm[2]) : null, eta_card: /Tahmini kalan süre/.test(txt) });
        };
      }
      const r = await collectRun(`${project}:RULE_BASED`, tokA, c.body.id, { projectId: p.projectId, onSnap });
      r.create_status = 201;
      if (page && project === 'gozcu_api_v11') {
        await page.goto(`${FRONT}/analyses/${c.body.id}/results`);
        await page.waitForTimeout(2500);
        await page.screenshot({ path: path.join(shots, `${project}-sonuclar.png`), fullPage: true });
      }
    });
  }

  // --- sağlayıcı yapılandırma hataları (gerçek yapılandırma; anahtar yok / Ollama erişilemez adres)
  await step('sağlayıcı yapılandırma senaryoları', async () => {
    const opts = (await api(tokA, 'GET', '/api/analysis-runs/generation-options/')).body;
    obs.provider.options = opts;
    const groqModel = JSON.stringify(opts).match(/"(openai\/gpt-oss-120b)"/) ? 'openai/gpt-oss-120b' : null;
    const p = await projectWithRefs(tokA, 'saglayici', 'destek_api', refs('destek_api'));
    const g1 = await runOn(tokA, 'groq_missing_fallback', p.projectId, 'HYBRID', { body: { llm_provider: 'GROQ', llm_model: groqModel, fallback_enabled: true } });
    obs.provider.groq_missing_fallback = g1.generation || g1;
    const g2 = await api(tokA, 'POST', '/api/analysis-runs/', { project: p.projectId, method: 'HYBRID', llm_provider: 'GROQ', llm_model: groqModel, fallback_enabled: false });
    obs.api.groq_missing_no_fallback = { status: g2.status, error: sanitizeError(g2.body) };
    // Arayüz her zaman sunucu izin listesindeki varsayılan modeli gönderir; aynısı yapılır.
    const defModel = (prov) => ((opts.providers || []).find((x) => x.provider === prov) || {}).default_model || null;
    const ge = await runOn(tokA, 'gemini_missing_fallback', p.projectId, 'DIRECT_LLM', { body: { llm_provider: 'GEMINI', llm_model: defModel('GEMINI'), fallback_enabled: true } });
    obs.provider.gemini_missing_fallback = ge.generation || ge;
    const ol = await runOn(tokA, 'ollama_unreachable_no_fallback', p.projectId, 'DIRECT_LLM', { body: { llm_provider: 'OLLAMA', llm_model: defModel('OLLAMA'), fallback_enabled: false } });
    obs.provider.ollama_unreachable_no_fallback = { generation: ol.generation, status: ol.final_status, error_code: ol.error_code,
      generated: (ol.generated_tests || []).length };
    const na = await api(tokA, 'POST', '/api/analysis-runs/', { project: p.projectId, method: 'DIRECT_LLM', llm_provider: 'OLLAMA', llm_model: 'izinsiz-model:7b', fallback_enabled: true });
    obs.api.ollama_model_not_allowlisted = { status: na.status, error: sanitizeError(na.body) };
    save();
  });

  // --- platform sahipliği (A'nın randevu analizi)
  await step('sahiplik', async () => {
    // Üretilmiş testi olan bir analiz kullanılır (A'nın destek_api analizi).
    const run = obs.runs['destek_api:RULE_BASED'];
    const gid = (listOf((await api(tokA, 'GET', `/api/generated-tests/?analysis_run=${run.run_id}`)).body)[0] || {}).id;
    obs.ownership.owner_view = { generated_tests: listOf((await api(tokA, 'GET', `/api/generated-tests/?analysis_run=${run.run_id}`)).body).length,
      references: listOf((await api(tokA, 'GET', `/api/reference-requirements/?project=${ids.destek_api}`)).body).length };
    const urls = [`/api/projects/${ids.destek_api}/`, `/api/reference-requirements/?project=${ids.destek_api}`,
      `/api/analysis-runs/${run.run_id}/`, `/api/analysis-runs/${run.run_id}/ast/`, `/api/analysis-runs/${run.run_id}/executions/`,
      `/api/analysis-runs/${run.run_id}/findings/`, `/api/generated-tests/${gid}/`, `/api/generated-tests/?analysis_run=${run.run_id}`];
    obs.ownership.other_user = [];
    obs.ownership.anonymous = [];
    for (const u of urls) {
      const b = await api(tokB, 'GET', u);
      obs.ownership.other_user.push({ url: u.replace(/\d+/g, '{id}'), status: b.status, items: Array.isArray(listOf(b.body)) ? listOf(b.body).length : null });
      const a = await api(null, 'GET', u);
      obs.ownership.anonymous.push({ url: u.replace(/\d+/g, '{id}'), status: a.status });
    }
    save();
  });
  if (browser) await browser.close();
}

// ------------------------------------------------------------------------------------------ LLM
async function llm(tokA) {
  for (const project of MANIFEST.llm_subset.projects) {
    for (const method of ['DIRECT_LLM', 'HYBRID']) {
      await step(`gerçek Ollama ${method}: ${project}`, async () => {
        const p = await projectWithRefs(tokA, `${project}-${method}`, project, refs(project));
        const t0 = Date.now();
        const r = await runOn(tokA, `${project}:${method}`, p.projectId, method,
          { body: { llm_provider: 'OLLAMA', llm_model: OLLAMA_MODEL, fallback_enabled: true }, timeout: 2400 });
        r.wall_ms = Date.now() - t0;
        save();
      });
    }
  }
  await step('Ollama: izinli ama sunucuda olmayan model', async () => {
    const p = await projectWithRefs(tokA, 'eksik-model', 'destek_api', refs('destek_api'));
    const r = await runOn(tokA, 'ollama_missing_model_fallback', p.projectId, 'HYBRID',
      { body: { llm_provider: 'OLLAMA', llm_model: MISSING_MODEL, fallback_enabled: true } });
    obs.provider.ollama_missing_model_fallback = r.generation || r;
  });
  await step('Ollama: gerçek zaman aşımı (1 sn)', async () => {
    await restart({ LLM_REQUEST_TIMEOUT: '1' });
    const p = await projectWithRefs(tokA, 'zaman-asimi', 'destek_api', refs('destek_api'));
    const r = await runOn(tokA, 'ollama_timeout_fallback', p.projectId, 'HYBRID',
      { body: { llm_provider: 'OLLAMA', llm_model: OLLAMA_MODEL, fallback_enabled: true } });
    obs.provider.ollama_timeout_fallback = r.generation || r;
  });
  const tags = await (await fetch(`${env.OLLAMA_BASE_URL}/api/tags`).catch(() => null))?.json?.().catch?.(() => null);
  obs.provider.ollama_models = tags ? (tags.models || []).map((m) => ({ name: m.name, digest: m.digest })) : null;
}

(async () => {
  env = { ...baseEnv };
  await startBackend();
  await startWorker();
  const tokA = await token(CREDS.A);
  const tokB = await token(CREDS.B);
  if (MODE === 'llm') await llm(tokA); else await deterministic(tokA, tokB);
  await stop(worker);
  await stop(backend);
  const left = docker('ps', '-a', '--filter', 'label=testkalkan.role=sandbox', '--format', '{{.Names}}').split('\n').filter(Boolean);
  const work = env.SANDBOX_WORK_ROOT && fs.existsSync(env.SANDBOX_WORK_ROOT) ? fs.readdirSync(env.SANDBOX_WORK_ROOT).filter((n) => n.startsWith('tk-run-')) : [];
  obs.cleanup = { leftover_containers: left.length, leftover_workspaces: work.length };
  obs.finished_at = new Date().toISOString();
  save();
  log(`gözlemler: ${path.join(OUT, `observations-${MODE}.json`)}; hata: ${obs.errors.length}`);
  process.exit(0);
})().catch(async (e) => {
  obs.errors.push({ step: 'fatal', error: String(e && e.stack ? e.stack : e).slice(0, 1500) });
  save();
  await stop(worker); await stop(backend);
  process.exit(2);
});
