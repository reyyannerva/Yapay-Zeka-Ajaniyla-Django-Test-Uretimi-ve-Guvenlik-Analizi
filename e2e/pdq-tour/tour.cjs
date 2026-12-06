// PDQ-TOUR — gerçek tarayıcı turu: erişilebilirlik (axe-core), konsol/ağ hataları, yükleme, polling, mobil taşma,
// klavye odağı, boş ve hata durumları. run.py tarafından çağrılır; API taklidi yalnızca "simüle" etiketli
// hata-durumu adımında kullanılır. Kimlik bilgileri yalnızca ortam değişkeninden okunur ve hiçbir yere yazılmaz.
// Çıktı: son satırda JSON (ham gözlemler; yargı run.py/insan incelemesinde).
'use strict';

const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');

const FRONT = process.env.TOUR_FRONT;
const API = process.env.TOUR_API;
const OUT = process.env.TOUR_OUT;
const RUN = Number(process.env.TOUR_RUN);
const PROJECT = Number(process.env.TOUR_PROJECT);
const AXE = require.resolve('axe-core/axe.min.js');
const SHOTS = path.join(OUT, 'ekran-goruntuleri');
fs.mkdirSync(SHOTS, { recursive: true });

const result = { pages: [], keyboard: [], states: [], polling: null, errors: [] };

const AUTH_PAGES = [
  ['dashboard', '/dashboard'],
  ['projeler', '/projects'],
  ['proje-yeni', '/projects/new'],
  ['proje-detay', `/projects/${PROJECT}`],
  ['proje-duzenle', `/projects/${PROJECT}/edit`],
  ['analizler', '/analyses'],
  ['analiz-ozet', `/analyses/${RUN}/summary`],
  ['analiz-endpointler', `/analyses/${RUN}/endpoints`],
  ['analiz-testler', `/analyses/${RUN}/tests`],
  ['analiz-sonuclar', `/analyses/${RUN}/results`],
  ['analiz-bulgular', `/analyses/${RUN}/findings`],
  ['analiz-rapor', `/analyses/${RUN}/report`],
  ['raporlar', '/reports'],
  ['profil', '/profile'],
  ['bilinmeyen-rota', '/olmayan-sayfa'],
];
const PUBLIC_PAGES = [['giris', '/login'], ['parola-unuttum', '/forgot-password']];

function track(page) {
  const log = { console: [], pageErrors: [], failed: [], api: [] };
  page.on('console', (m) => { if (m.type() === 'error') log.console.push(m.text().slice(0, 240)); });
  page.on('pageerror', (e) => log.pageErrors.push(String(e).slice(0, 240)));
  page.on('response', (r) => {
    const u = r.url();
    if (u.startsWith(API)) log.api.push({ t: Date.now(), method: r.request().method(), path: u.slice(API.length), status: r.status() });
    if (r.status() >= 400) log.failed.push({ status: r.status(), url: u.replace(API, '').replace(FRONT, '').slice(0, 160) });
  });
  page.on('requestfailed', (r) => log.failed.push({ status: 'NETWORK', url: r.url().replace(API, '').replace(FRONT, '').slice(0, 160), error: r.failure()?.errorText }));
  return log;
}

function reset(log) { log.console.length = 0; log.pageErrors.length = 0; log.failed.length = 0; log.api.length = 0; }

async function axe(page) {
  await page.addScriptTag({ path: AXE });
  return page.evaluate(async () => {
    // eslint-disable-next-line no-undef
    const r = await axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'best-practice'] } });
    return r.violations.map((v) => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.length,
      targets: v.nodes.slice(0, 3).map((n) => n.target.join(' ')), summary: (v.nodes[0]?.failureSummary || '').slice(0, 200) }));
  });
}

async function structure(page) {
  return page.evaluate(() => ({
    title: document.title,
    lang: document.documentElement.lang,
    h1: [...document.querySelectorAll('h1')].map((h) => h.innerText.trim()).slice(0, 3),
    overflowX: document.documentElement.scrollWidth - window.innerWidth,
    textSample: document.body.innerText.replace(/\s+/g, ' ').trim().slice(0, 300),
  }));
}

async function visit(page, log, name, url, viewport) {
  reset(log);
  const t0 = Date.now();
  await page.goto(FRONT + url);
  await page.waitForLoadState('networkidle', { timeout: 30_000 }).catch(() => {});
  const loadMs = Date.now() - t0;
  const loadApi = log.api.length;
  await page.waitForTimeout(8_000); // boşta: tamamlanmış analizde yoklama olmamalı
  const idleApi = log.api.slice(loadApi).map((a) => `${a.method} ${a.path}`);
  const info = await structure(page);
  const violations = await axe(page);
  await page.screenshot({ path: path.join(SHOTS, `${viewport}-${name}.png`), fullPage: true });
  result.pages.push({ name, url, viewport, loadMs, apiRequestsOnLoad: loadApi,
    apiOnLoad: log.api.slice(0, loadApi).map((a) => `${a.method} ${a.path} ${a.status}`),
    apiRequestsIdle8s: idleApi.length, idleApi: [...new Set(idleApi)], ...info, axe: violations,
    console: [...log.console], pageErrors: [...log.pageErrors], failed: [...log.failed] });
}

async function login(page, user, pass) {
  await page.goto(`${FRONT}/login`);
  await page.getByLabel('Kullanıcı adı', { exact: true }).fill(user);
  await page.getByLabel('Parola', { exact: true }).fill(pass);
  await page.getByRole('button', { name: /Giriş yap/ }).click();
  await page.waitForURL(/\/dashboard/);
}

async function keyboard(page, name, url, presses = 20) {
  await page.goto(FRONT + url);
  await page.waitForLoadState('networkidle').catch(() => {});
  const seq = [];
  for (let i = 0; i < presses; i += 1) {
    await page.keyboard.press('Tab');
    seq.push(await page.evaluate(() => {
      const el = document.activeElement;
      if (!el || el === document.body) return { tag: 'BODY' };
      const cs = getComputedStyle(el);
      const name = (el.getAttribute('aria-label') || el.innerText || el.getAttribute('title') || el.getAttribute('name') || '').trim().slice(0, 40);
      const visible = (cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) > 0) || cs.boxShadow !== 'none';
      return { tag: el.tagName, role: el.getAttribute('role'), name, focusIndicator: visible };
    }));
  }
  result.keyboard.push({ name, url, sequence: seq,
    withoutIndicator: seq.filter((s) => s.tag !== 'BODY' && !s.focusIndicator).length });
}

async function state(page, log, id, title, fn) {
  reset(log);
  try {
    const observed = await fn();
    await page.screenshot({ path: path.join(SHOTS, `durum-${id}.png`), fullPage: true });
    result.states.push({ id, title, observed, console: [...log.console], pageErrors: [...log.pageErrors],
      failed: [...log.failed] });
  } catch (e) {
    await page.screenshot({ path: path.join(SHOTS, `durum-${id}-hata.png`), fullPage: true }).catch(() => {});
    result.states.push({ id, title, error: String(e && e.message ? e.message : e).split('\n')[0] });
  }
}

const text = (page) => page.evaluate(() => document.querySelector('main')?.innerText.replace(/\s+/g, ' ').trim().slice(0, 400)
  ?? document.body.innerText.replace(/\s+/g, ' ').trim().slice(0, 400));

(async () => {
  const browser = await chromium.launch();
  try {
    // ---------------------------------------------------------------- 1. herkese açık sayfalar + klavye
    for (const [vpName, vp] of [['masaustu', { width: 1366, height: 900 }], ['mobil', { width: 390, height: 844 }]]) {
      const ctx = await browser.newContext({ locale: 'tr-TR', viewport: vp });
      const page = await ctx.newPage();
      const log = track(page);
      for (const [n, u] of PUBLIC_PAGES) await visit(page, log, n, u, vpName);
      if (vpName === 'masaustu') await keyboard(page, 'giris', '/login', 8);
      // ------------------------------------------------------------ 2. verili kullanıcı
      await login(page, process.env.TOUR_USER_A, process.env.TOUR_PASS_A);
      for (const [n, u] of AUTH_PAGES) await visit(page, log, n, u, vpName);
      if (vpName === 'masaustu') {
        await keyboard(page, 'dashboard', '/dashboard');
        await keyboard(page, 'analiz-rapor', `/analyses/${RUN}/report`);
        // ---------------------------------------------------------- 3. hata durumları
        await state(page, log, 'olmayan-analiz', 'Var olmayan analiz kimliği', async () => {
          await page.goto(`${FRONT}/analyses/999999/summary`);
          await page.waitForLoadState('networkidle').catch(() => {});
          await page.waitForTimeout(1500);
          return { text: await text(page), url: page.url() };
        });
        await state(page, log, 'olmayan-proje', 'Var olmayan proje kimliği', async () => {
          await page.goto(`${FRONT}/projects/999999`);
          await page.waitForLoadState('networkidle').catch(() => {});
          await page.waitForTimeout(1500);
          return { text: await text(page), url: page.url() };
        });
        await state(page, log, 'sunucu-500-simule', 'Proje listesi 500 döndürürse (simüle; page.route)', async () => {
          await page.route('**/api/projects/**', (r) => r.fulfill({ status: 500, contentType: 'application/json', body: '{"detail":"boom"}' }));
          await page.goto(`${FRONT}/projects`);
          await page.waitForTimeout(6000);
          const t = await text(page);
          await page.unroute('**/api/projects/**');
          return { text: t, retryButton: await page.getByRole('button', { name: /tekrar|yeniden/i }).count() };
        });
        await state(page, log, 'cevrimdisi', 'Ağ kesikken analiz listesine geçiş', async () => {
          await page.goto(`${FRONT}/dashboard`);
          await page.waitForLoadState('networkidle').catch(() => {});
          await ctx.setOffline(true);
          await page.getByRole('link', { name: /^Analizler$/ }).first().click();
          await page.waitForTimeout(8000);
          const t = await text(page);
          await ctx.setOffline(false);
          return { text: t };
        });
        // ---------------------------------------------------------- 4. canlı analiz yoklaması
        {
          // Yoklamayı ölçmek için analiz tam bu adımda başlatılır (gerçek API, gerçek Celery + sandbox).
          const post = async (p, body, token) => {
            const r = await fetch(API + p, { method: 'POST', headers: { 'Content-Type': 'application/json',
              ...(token ? { Authorization: `Bearer ${token}` } : {}) }, body: JSON.stringify(body) });
            return r.json();
          };
          const { access } = await post('/api/auth/login/', { username: process.env.TOUR_USER_A, password: process.env.TOUR_PASS_A });
          const live = (await post('/api/analysis-runs/', { project: PROJECT, method: 'RULE_BASED', fallback_enabled: true }, access)).id;
          reset(log);
          const t0 = Date.now();
          let terminalAt = null;
          const statuses = [];
          const onRun = async (r) => {
            if (r.request().method() !== 'GET' || r.url().split('?')[0] !== `${API}/api/analysis-runs/${live}/`) return;
            try {
              const s = (await r.json()).status;
              statuses.push(s);
              if (!terminalAt && ['COMPLETED', 'FAILED', 'CANCELLED'].includes(s)) terminalAt = Date.now();
            } catch { /* gövdesiz yanıt */ }
          };
          page.on('response', onRun);
          await page.goto(`${FRONT}/analyses/${live}/summary`);
          const deadline = Date.now() + 300_000;
          while (Date.now() < deadline && !(terminalAt && Date.now() - terminalAt > 20_000)) await page.waitForTimeout(1000);
          page.off('response', onRun);
          const calls = log.api.map((a) => ({ dt: a.t - t0, req: `${a.method} ${a.path.split('?')[0]}`, status: a.status }));
          const runPath = `GET /api/analysis-runs/${live}/`;
          const runTimes = calls.filter((c) => c.req === runPath).map((c) => c.dt);
          const gaps = runTimes.slice(1).map((t, i) => t - runTimes[i]);
          const byReq = {};
          for (const c of calls) byReq[c.req] = (byReq[c.req] || 0) + 1;
          result.polling = { run: live, statusSequence: statuses.filter((s, i) => s !== statuses[i - 1]),
            terminalAtMs: terminalAt && terminalAt - t0, totalApiCalls: calls.length,
            byRequest: byReq, runDetailCalls: runTimes.length, gapMs: { min: Math.min(...gaps), max: Math.max(...gaps),
              median: gaps.sort((a, b) => a - b)[Math.floor(gaps.length / 2)] },
            callsAfterTerminalPlus5s: terminalAt ? calls.filter((c) => c.dt > terminalAt - t0 + 5000).map((c) => c.req) : null };
          await page.screenshot({ path: path.join(SHOTS, 'canli-analiz-bitti.png'), fullPage: true });
        }
      }
      await ctx.close();
    }
    // ---------------------------------------------------------------- 5. boş durumlar (verisiz kullanıcı)
    const ctx = await browser.newContext({ locale: 'tr-TR', viewport: { width: 1366, height: 900 } });
    const page = await ctx.newPage();
    const log = track(page);
    await login(page, process.env.TOUR_USER_C, process.env.TOUR_PASS_C);
    for (const [n, u] of [['dashboard', '/dashboard'], ['projeler', '/projects'], ['analizler', '/analyses'], ['raporlar', '/reports']]) {
      await state(page, log, `bos-${n}`, `Boş durum: ${n}`, async () => {
        await page.goto(FRONT + u);
        await page.waitForLoadState('networkidle').catch(() => {});
        await page.waitForTimeout(1500);
        return { text: await text(page) };
      });
    }
    await ctx.close();
  } catch (e) {
    result.errors.push(String(e && e.stack ? e.stack : e).slice(0, 600));
  } finally {
    await browser.close();
  }
  process.stdout.write(`${JSON.stringify(result)}\n`);
})();
