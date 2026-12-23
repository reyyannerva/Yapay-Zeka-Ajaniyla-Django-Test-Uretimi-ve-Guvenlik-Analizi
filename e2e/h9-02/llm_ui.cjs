// H9-02 / #65 — LLM yöntemlerinin arayüzden seçilip başlatılması ve gerçek Ollama sonucunun gösterimi.
// run.py tarafından çağrılır; API taklidi yoktur. Her proje için:
//   START   — proje sayfasındaki "Analiz başlat" formunda yöntem, sağlayıcı (Ollama), izinli model seçilir,
//             fallback kapatılır; istek arayüzden gönderilir ve analiz sayfasına geçilir.
//   SUMMARY — analiz bitince "Üretim yöntemi ve model" kartı: seçilen = kullanılan yöntem, fallback uygulanmadı,
//             kullanılan sağlayıcı/model ve istem sürümü API kaydıyla aynı.
//   TEST    — LLM etiketli bir testin ayrıntısı: kaynak kod ve "Sağlayıcı / model" satırı; hibritte kural tabanlı
//             bir test varsa dil modeli kullanılmadığı belirtilir.
// Ortam: H902_FRONT, H902_CRED (0600 kimlik dosyası), H902_OUT, H902_MODEL, H902_PROJECTS, H902_TIMEOUT_MS.
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');

const FRONT = process.env.H902_FRONT;
const OUT = process.env.H902_OUT;
const MODEL = process.env.H902_MODEL;
const PROJECTS = JSON.parse(process.env.H902_PROJECTS);
const TIMEOUT_MS = Number(process.env.H902_TIMEOUT_MS || 900000);
const SHOTS = path.join(OUT, 'ekran-goruntuleri');
const cred = JSON.parse(fs.readFileSync(process.env.H902_CRED, 'utf8'));
fs.mkdirSync(SHOTS, { recursive: true });

const METHOD_LABEL = { DIRECT_LLM: 'LLM tabanlı', HYBRID: 'Hibrit' };
const runs = [];
const consoleErrors = [];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function api(token, p) {
  const r = await fetch(`${FRONT}${p}`, { headers: { Authorization: `Bearer ${token}`, Accept: 'application/json' } });
  return { status: r.status, body: await r.json().catch(() => null) };
}
async function check(checks, name, fn) {
  try {
    const observed = await fn();
    checks[name] = { ok: observed.ok !== false, ...observed };
  } catch (e) {
    checks[name] = { ok: false, error: String((e && e.message) || e).slice(0, 500) };
  }
}
const row = (card, label) => card.locator(`dt:text-is("${label}") + dd`).innerText();

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: 'tr-TR' });
  const page = await ctx.newPage();
  page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text().slice(0, 200)); });
  try {
    const login = await fetch(`${FRONT}/api/auth/login/`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(cred) });
    const token = (await login.json()).access;
    await page.goto(`${FRONT}/login`);
    await page.getByLabel('Kullanıcı adı').fill(cred.username);
    await page.getByLabel('Parola', { exact: true }).fill(cred.password);
    await page.getByRole('button', { name: 'Giriş yap' }).click();
    await page.waitForURL((u) => !/^\/login/.test(u.pathname), { timeout: 20000 });

    for (const { method, project } of PROJECTS) {
      const checks = {};
      const entry = { method, project, run_id: null, checks };
      runs.push(entry);
      const tag = method.toLowerCase().replace('_', '-');

      await check(checks, 'start_from_ui', async () => {
        await page.goto(`${FRONT}/projects/${project}`);
        const form = page.getByRole('form', { name: 'Analiz başlat' });
        await form.waitFor({ timeout: 20000 });
        await form.getByLabel('Yöntem').selectOption(method);
        await form.getByLabel('LLM sağlayıcı').selectOption('OLLAMA');
        await form.getByLabel('Model', { exact: true }).selectOption(MODEL);
        await form.getByLabel('Birincil model erişilemezse yedeğe (fallback) geçilsin').uncheck();
        const request = page.waitForRequest((r) => r.method() === 'POST' && new URL(r.url()).pathname === '/api/analysis-runs/');
        await form.getByRole('button', { name: 'Analiz başlat' }).click();
        const sent = (await request).postDataJSON();
        await page.waitForURL(/\/analyses\/\d+/, { timeout: 20000 });
        entry.run_id = Number(page.url().match(/\/analyses\/(\d+)/)[1]);
        return { ok: sent.method === method && sent.llm_provider === 'OLLAMA' && sent.llm_model === MODEL
                 && sent.fallback_enabled === false, request_body: sent };
      });
      if (!entry.run_id) continue;

      let run = {};
      const until = Date.now() + TIMEOUT_MS;
      for (;;) {
        run = (await api(token, `/api/analysis-runs/${entry.run_id}/`)).body || {};
        if (['COMPLETED', 'FAILED', 'CANCELLED'].includes(run.status)) break;
        if (Date.now() > until) break;
        await sleep(3000);
      }
      entry.final_status = run.status;
      const g = run.generation || {};
      const prompt = (g.protocol || {}).prompt_version;

      await check(checks, 'summary_generation_panel', async () => {
        await page.goto(`${FRONT}/analyses/${entry.run_id}/summary`);
        const card = page.getByLabel('Üretim yöntemi ve model');
        await card.waitFor({ timeout: 20000 });
        const shown = {
          selected: await row(card, 'Seçilen yöntem'),
          used: await row(card, 'Kullanılan yöntem'),
          fallback: await row(card, 'Fallback'),
          requested: await row(card, 'İstenen sağlayıcı / model'),
          used_model: await row(card, 'Kullanılan sağlayıcı / model'),
          prompt: await row(card, 'İstem sürümü / güvenlik politikası'),
        };
        await page.screenshot({ path: path.join(SHOTS, `${tag}-01-ozet-model.png`), fullPage: true });
        return { ok: run.status === 'COMPLETED' && shown.selected === METHOD_LABEL[method]
                 && shown.used === METHOD_LABEL[method] && shown.fallback === 'Uygulanmadı'
                 && shown.requested.includes(`Ollama · ${MODEL}`) && shown.used_model.includes(`Ollama · ${MODEL}`)
                 && Boolean(prompt) && shown.prompt.startsWith(prompt), shown, api_prompt_version: prompt };
      });

      await check(checks, 'test_detail_model', async () => {
        await page.goto(`${FRONT}/analyses/${entry.run_id}/tests`);
        const list = page.getByRole('list', { name: 'Üretilen testler' });
        await list.waitFor({ timeout: 20000 });
        const buttons = list.getByRole('button');
        const listed = await buttons.count();
        const llmButtons = list.getByRole('button').filter({ hasText: '· LLM' });
        const ruleButtons = list.getByRole('button').filter({ hasText: '· Kural tabanlı' });
        const llmCount = await llmButtons.count();
        const ruleCount = await ruleButtons.count();
        const panel = page.getByRole('region', { name: 'Test ayrıntısı' });
        await llmButtons.first().click();
        await panel.getByText(/def test_/).first().waitFor({ timeout: 10000 });
        const llmModel = await panel.locator('dt:text-is("Sağlayıcı / model") + dd').innerText();
        // Yürütülmüş testin ayrıntısı "henüz çalıştırılmadı" demez ve deneme sonucunu gösterir (H9-02 regresyonu).
        await panel.getByText('Yürütme denemeleri').waitFor({ timeout: 10000 }).catch(() => {});
        const readyText = await panel.locator('dt:text-is("Yürütmeye hazır") + dd').innerText();
        await page.screenshot({ path: path.join(SHOTS, `${tag}-02-llm-test-ayrintisi.png`), fullPage: true });
        let ruleModel = null;
        if (ruleCount > 0) {
          await ruleButtons.first().click();
          await panel.getByText(/def test_/).first().waitFor({ timeout: 10000 });
          ruleModel = await panel.locator('dt:text-is("Sağlayıcı / model") + dd').innerText();
        }
        const tests = (await api(token, `/api/generated-tests/?analysis_run=${entry.run_id}`)).body;
        const apiTests = Array.isArray(tests) ? tests : ((tests || {}).results || []);
        const apiLlm = apiTests.filter((t) => t.generation_method === 'LLM').length;
        return { ok: llmCount > 0 && llmModel.includes(`Ollama · ${MODEL}`) && listed === apiTests.length
                 // Tamamlanmış analizde yürütmeye hazır her test yürütülmüştür (core/test_execution.eligible_tests).
                 && (run.status !== 'COMPLETED' || !readyText.includes('henüz çalıştırılmadı'))
                 && llmCount === apiLlm && (method !== 'DIRECT_LLM' || ruleCount === 0)
                 && (ruleModel === null || ruleModel.includes('dil modeli kullanılmadı')),
                 listed, llm_listed: llmCount, rule_listed: ruleCount, api_tests: apiTests.length, api_llm: apiLlm,
                 llm_test_model: llmModel, rule_test_model: ruleModel, execution_ready_text: readyText };
      });
    }
  } finally {
    fs.writeFileSync(path.join(OUT, 'llm-ui.json'), JSON.stringify({ runs, console_errors: consoleErrors.slice(0, 20) }, null, 2) + '\n');
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
