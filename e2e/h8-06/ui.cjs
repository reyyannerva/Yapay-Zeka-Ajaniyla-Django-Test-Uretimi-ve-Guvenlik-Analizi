// H8-06 / #63 — Docker dağıtımındaki arayüzün (nginx + production build) gerçek verilerle gösterimi.
// run.py tarafından çağrılır; API taklidi yoktur. Kontrollü sonuç modülünün yürütmesi sürerken açılır:
//   LIVE  — yürütme sürerken "Sonuçlanan test x / y" sayacı ve "Tahmini kalan süre" (ETA) arayüzde değişir.
//   OUT   — yürütme bitince Geçti / Kaldı / Hata / Zaman aşımı / Atlandı sayaçları gerçek sonuçlarla gösterilir.
//   FLOW  — destek_api analizinin endpoint (5 metot), üretilen test, sonuç ve güvenlik bulgusu ekranları.
// Ortam: H806_FRONT, H806_CRED (0600 kimlik dosyası), H806_OUT, H806_FLOW_RUN, H806_OUTCOME_FILE, H806_SEC_RUN.
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');

const FRONT = process.env.H806_FRONT;
const OUT = process.env.H806_OUT;
const SHOTS = path.join(OUT, 'ekran-goruntuleri');
const FLOW = process.env.H806_FLOW_RUN;
// Kontrollü analiz kimliği, tarayıcı oturumu açıldıktan sonra run.py tarafından bu dosyaya yazılır; böylece
// arayüz yürütmeyi ilk testten itibaren izler.
const OUTCOME_FILE = process.env.H806_OUTCOME_FILE;
let OUTCOME = null;
const SEC = process.env.H806_SEC_RUN;
const cred = JSON.parse(fs.readFileSync(process.env.H806_CRED, 'utf8'));
fs.mkdirSync(SHOTS, { recursive: true });

const checks = {};
const shots = [];
const consoleErrors = [];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function check(name, fn) {
  try {
    const observed = await fn();
    checks[name] = { ok: observed.ok !== false, ...observed };
  } catch (e) {
    checks[name] = { ok: false, error: String(e && e.message || e).slice(0, 500) };
  }
}
async function shot(page, name) {
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(SHOTS, `${name}.png`), fullPage: true });
  shots.push(`${name}.png`);
}
async function api(token, p) {
  const r = await fetch(`${FRONT}${p}`, { headers: { Authorization: `Bearer ${token}`, Accept: 'application/json' } });
  return { status: r.status, body: await r.json().catch(() => null) };
}
const mainText = (page) => page.locator('main').innerText().catch(() => '');

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: 'tr-TR' });
  const page = await ctx.newPage();
  page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text().slice(0, 200)); });
  let token = null;
  try {
    const r = await fetch(`${FRONT}/api/auth/login/`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(cred) });
    token = (await r.json()).access;

    await page.goto(`${FRONT}/login`);
    await page.getByLabel('Kullanıcı adı').fill(cred.username);
    await page.getByLabel('Parola', { exact: true }).fill(cred.password);
    await page.getByRole('button', { name: 'Giriş yap' }).click();
    await page.waitForURL((u) => !/^\/login/.test(u.pathname), { timeout: 20000 });
    fs.writeFileSync(`${OUTCOME_FILE}.ready`, '1');
    const waitUntil = Date.now() + 180000;
    while (!fs.existsSync(OUTCOME_FILE)) {
      if (Date.now() > waitUntil) throw new Error('kontrollü analiz kimliği gelmedi');
      await sleep(100);
    }
    OUTCOME = fs.readFileSync(OUTCOME_FILE, 'utf8').trim();
    if (!/^\d+$/.test(OUTCOME)) throw new Error('kontrollü analiz oluşturulamadı');

    // ---------------------------------------------------------------- LIVE: yürütme sürerken
    await check('live_progress_and_eta', async () => {
      await page.goto(`${FRONT}/analyses/${OUTCOME}/results`);
      const counters = new Set();
      const etas = new Set();
      let shotTaken = false;
      let fallbackShot = false;
      let run;
      const until = Date.now() + 300000;
      for (;;) {
        const text = await mainText(page);
        const counter = text.match(/Sonuçlanan test\s*\n?\s*(\d+ \/ \d+)/);
        if (counter) counters.add(counter[1]);
        const eta = text.match(/Tahmini kalan süre\s*\n?\s*([^\n]+)/);
        if (eta) {
          etas.add(eta[1].trim());
          // Tercihen sayısal ETA ve kısmi ilerleme anı; hiç gelmezse ilk canlı an yedek görüntü olarak kalır.
          const numeric = /\d/.test(eta[1]) && counter && !counter[1].startsWith('0 ');
          if (counter && (numeric || !fallbackShot)) {
            if (numeric && !shotTaken) { await shot(page, '01-canli-ilerleme-eta'); shotTaken = true; }
            else if (!fallbackShot) { await page.screenshot({ path: path.join(SHOTS, '01-canli-ilerleme-eta.png'), fullPage: true }); fallbackShot = true; }
          }
        }
        run = (await api(token, `/api/analysis-runs/${OUTCOME}/`)).body || {};
        if (['COMPLETED', 'FAILED', 'CANCELLED'].includes(run.status)) break;
        if (Date.now() > until) throw new Error('yürütme 300 sn içinde bitmedi');
        await sleep(400);
      }
      if (!shotTaken && fallbackShot) shots.push('01-canli-ilerleme-eta.png');
      return { ok: etas.size > 0 && counters.size > 1 && (shotTaken || fallbackShot), numeric_eta_screenshot: shotTaken,
               counters: [...counters], eta_texts: [...etas],
               final_status: run.status };
    });

    // ---------------------------------------------------------------- OUT: sonuç kategorileri
    await check('outcome_categories', async () => {
      await page.goto(`${FRONT}/analyses/${OUTCOME}/results`);
      await page.getByText('Sonuçlanan test').first().waitFor({ timeout: 20000 });
      await page.waitForTimeout(1000);
      const text = await mainText(page);
      const labels = { PASS: 'Geçti', FAIL: 'Kaldı', ERROR: 'Hata', TIMEOUT: 'Zaman aşımı', SKIPPED: 'Atlandı' };
      const seen = Object.fromEntries(Object.entries(labels).map(([k, l]) => [k, text.includes(l)]));
      const run = (await api(token, `/api/analysis-runs/${OUTCOME}/`)).body || {};
      const counts = (run.execution || {}).counts || {};
      const done = Object.values(counts).reduce((a, b) => a + b, 0);
      await shot(page, '02-sonuc-kategorileri');
      return { ok: Object.values(seen).every(Boolean) && text.includes(`${done} / ${done}`), labels_seen: seen,
               api_counts: counts };
    });

    // ---------------------------------------------------------------- FLOW: destek_api ekranları
    await check('flow_summary', async () => {
      await page.goto(`${FRONT}/analyses/${FLOW}/summary`);
      await page.getByText('Tamamlandı').first().waitFor({ timeout: 20000 });
      await shot(page, '03-analiz-ozeti');
      return { ok: true };
    });
    await check('flow_endpoints_five_methods', async () => {
      await page.goto(`${FRONT}/analyses/${FLOW}/endpoints`);
      await page.getByRole('table').first().waitFor({ timeout: 20000 });
      const text = await mainText(page);
      const methods = ['GET', 'POST', 'PUT', 'PATCH', 'DELETE'].filter((m) => new RegExp(`\\b${m}\\b`).test(text));
      await shot(page, '04-endpointler-ast');
      return { ok: methods.length === 5, methods };
    });
    await check('flow_generated_tests', async () => {
      await page.goto(`${FRONT}/analyses/${FLOW}/tests`);
      const list = page.getByRole('list', { name: 'Üretilen testler' });
      await list.waitFor({ timeout: 20000 });
      const items = await list.getByRole('button').count();
      await list.getByRole('button').first().click();
      await page.getByRole('region', { name: 'Test ayrıntısı' }).getByText(/def test_/).first().waitFor({ timeout: 10000 });
      await shot(page, '05-uretilen-testler');
      return { ok: items > 0, listed_tests: items };
    });
    await check('flow_results', async () => {
      await page.goto(`${FRONT}/analyses/${FLOW}/results`);
      await page.getByText('Sonuçlanan test').first().waitFor({ timeout: 20000 });
      await shot(page, '06-yurutme-sonuclari');
      return { ok: true };
    });
    // Bulgular: destek_api (davranışsal + deploy denetimi) ve randevu_api (Bandit, sabit ayarlar → POSSIBLE).
    await check('findings_classes_owasp_recommendation', async () => {
      const classes = { VERIFIED: 'Doğrulanmış', POSSIBLE: 'Olası', UNCERTAIN: 'Belirsiz' };
      const perRun = {};
      const shownUnion = new Set();
      let ok = true;
      for (const [label, id, name] of [['destek_api', FLOW, '07-guvenlik-bulgulari-destek'],
                                       ['randevu_api', SEC, '08-guvenlik-bulgulari-randevu']]) {
        if (!id) continue;
        const f = await api(token, `/api/analysis-runs/${id}/findings/`);
        const findings = Array.isArray(f.body) ? f.body : ((f.body || {}).results || []);
        await page.goto(`${FRONT}/analyses/${id}/findings`);
        await page.getByText(findings[0].title).first().waitFor({ timeout: 20000 });
        const text = await mainText(page);
        const present = [...new Set(findings.map((x) => x.classification))];
        const shown = Object.fromEntries(present.map((c) => [c, text.includes(classes[c])]));
        Object.entries(shown).forEach(([c, v]) => { if (v) shownUnion.add(c); });
        const owasp = [...new Set(findings.filter((x) => x.owasp_category).map((x) => x.owasp_category))];
        const owaspShown = owasp.every((o) => text.includes(o));
        // Gerçek analizde her bulgu kartı önerisini "Öneri:" satırıyla gösterir.
        const recoShown = (text.match(/Öneri:/g) || []).length;
        const recoExpected = findings.filter((x) => x.recommendation).length;
        await shot(page, name);
        perRun[label] = { findings: findings.length, classifications_shown: shown, owasp_categories: owasp,
                          owasp_shown: owaspShown, recommendations_shown: recoShown,
                          recommendations_in_api: recoExpected };
        ok = ok && Object.values(shown).every(Boolean) && owaspShown && recoShown === recoExpected;
      }
      return { ok: ok && ['VERIFIED', 'POSSIBLE', 'UNCERTAIN'].every((c) => shownUnion.has(c)), per_run: perRun };
    });
  } finally {
    fs.writeFileSync(path.join(OUT, 'ui.json'), JSON.stringify({ checks, screenshots: shots,
      console_errors: consoleErrors.slice(0, 20) }, null, 2) + '\n');
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
