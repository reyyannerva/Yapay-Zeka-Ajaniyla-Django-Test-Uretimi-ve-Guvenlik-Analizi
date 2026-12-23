// PDQ-REPORT — gerçek tarayıcı adımları (Chromium + Vite + Compose yığını; API taklidi yok).
// run.py tarafından çağrılır; kimlik bilgileri yalnızca ortam değişkeninden okunur ve hiçbir yere yazılmaz.
// Çıktı: son satırda JSON (adım sonuçları, indirilen dosya yolları, tarayıcı konsol hataları).
'use strict';

const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');

const FRONT = process.env.E2E_FRONT;
const RUN = Number(process.env.E2E_RUN);
const OUT = process.env.E2E_OUT;
const SHOTS = path.join(OUT, 'ekran-goruntuleri');
fs.mkdirSync(SHOTS, { recursive: true });

const steps = [];
const downloads = {};
const consoleIssues = [];
function expect(cond, msg) { if (!cond) throw new Error(msg); }

async function step(id, title, page, fn) {
  try {
    const detail = await fn();
    steps.push({ id, title, result: 'PASS', detail: detail ?? null });
  } catch (e) {
    await page.screenshot({ path: path.join(OUT, `hata-${id}.png`), fullPage: true }).catch(() => {});
    steps.push({ id, title, result: 'FAIL', detail: String(e && e.message ? e.message : e).split('\n')[0] });
  }
}

// Tablodaki satır sayısı beklenen değere ulaşana kadar (en çok `timeout`) yoklanır; son sayı döner. Beklenen değer
// değişmez: sayı hiç tutmazsa adım yine FAIL olur. Liste sunucuyla eşitlenirken ilk sayımın erken alınmasını önler
// (main 51393634440 ve 51401863337, R-UI-04/05).
async function settledRowCount(page, expected, timeout = 30_000) {
  const rows = page.getByRole('table').locator('tbody tr');
  const end = Date.now() + timeout;
  let n = await rows.count();
  while (n !== expected && Date.now() < end) {
    await page.waitForTimeout(250);
    n = await rows.count();
  }
  return n;
}

async function createAndDownload(page, format, uncheck) {
  await page.goto(`${FRONT}/analyses/${RUN}/report`);
  await page.getByRole('heading', { name: 'Bu analizin raporları' }).waitFor();
  for (const label of uncheck) await page.getByLabel(label).uncheck();
  await page.getByLabel(format).check();
  await page.getByRole('button', { name: `${format} raporu oluştur` }).click();
  const ready = page.getByTestId('report-ready');
  await ready.waitFor({ timeout: 120_000 });
  const text = await ready.innerText();
  const [dl] = await Promise.all([
    page.waitForEvent('download'),
    ready.getByRole('button', { name: `${format} indir` }).click(),
  ]);
  const target = path.join(OUT, dl.suggestedFilename());
  await dl.saveAs(target);
  await page.getByRole('status').filter({ hasText: 'İndirme başlatıldı' }).waitFor();
  return { readyText: text, file: target, suggested: dl.suggestedFilename() };
}

(async () => {
  const browser = await chromium.launch();
  const context = await browser.newContext({ acceptDownloads: true, locale: 'tr-TR', viewport: { width: 1366, height: 900 } });
  const page = await context.newPage();
  page.on('console', (m) => { if (m.type() === 'error') consoleIssues.push(m.text().slice(0, 300)); });
  page.on('pageerror', (e) => consoleIssues.push(String(e).slice(0, 300)));

  await step('R-UI-01', 'Arayüzden giriş', page, async () => {
    await page.goto(`${FRONT}/login`);
    await page.getByLabel('Kullanıcı adı', { exact: true }).fill(process.env.E2E_USER);
    await page.getByLabel('Parola', { exact: true }).fill(process.env.E2E_PASS);
    await page.getByRole('button', { name: /Giriş yap/ }).click();
    await page.waitForURL(/\/dashboard/);
  });

  await step('R-UI-02', 'Rapor sekmesi: varsayılan dört bölüm, değerlendirme metrikleri seçilemez', page, async () => {
    await page.goto(`${FRONT}/analyses/${RUN}/report`);
    await page.getByText('Bu analiz için henüz rapor oluşturulmadı').waitFor();
    expect(await page.getByLabel(/Değerlendirme metrikleri/).isDisabled(), 'değerlendirme bölümü seçilebilir');
    const selected = await page.getByTestId('selected-sections').locator('li').allInnerTexts();
    await page.screenshot({ path: path.join(SHOTS, '01-rapor-sekmesi-bos.png'), fullPage: true });
    return { selected };
  });

  await step('R-UI-03', 'PDF raporu (4 bölüm) oluşturuldu ve tarayıcıdan indirildi', page, async () => {
    downloads.pdf = await createAndDownload(page, 'PDF', []);
    await page.screenshot({ path: path.join(SHOTS, '02-pdf-hazir-ve-indirildi.png'), fullPage: true });
    return downloads.pdf;
  });

  await step('R-UI-04', 'JSON raporu (2 bölüm: özet + bulgular) oluşturuldu ve indirildi', page, async () => {
    downloads.json = await createAndDownload(page, 'JSON', [/Üretilen testler/, /Test yürütme sonuçları/]);
    // Sayfa createAndDownload'da yeniden yüklenir; rapor listesi ilk isteği yavaş kalırsa liste hâlâ
    // "Raporlar yükleniyor" durumundadır ve count() beklemeden 0 döner (main 51393634440, hata-R-UI-04.png).
    // Listenin yüklenmesi beklenir; beklenen satır sayısı (tam 2) değişmez.
    await page.getByRole('status').filter({ hasText: 'Raporlar yükleniyor' }).waitFor({ state: 'detached', timeout: 30_000 });
    const rows = await settledRowCount(page, 2);
    expect(rows === 2, `analiz rapor listesinde ${rows} satır`);
    await page.screenshot({ path: path.join(SHOTS, '03-json-hazir-liste.png'), fullPage: true });
    return { ...downloads.json, listedReports: rows };
  });

  await step('R-UI-05', 'Kenar çubuğu "Raporlar" gerçek sayfayı açar ve iki raporu listeler', page, async () => {
    await page.getByRole('link', { name: 'Raporlar' }).click();
    await page.waitForURL(/\/reports$/);
    await page.getByRole('heading', { name: 'Raporlar' }).waitFor();
    const rows = page.getByRole('table').locator('tbody tr');
    await rows.first().waitFor();
    const n = await settledRowCount(page, 2);
    expect(n === 2, `Raporlar sayfasında ${n} satır`);
    await page.screenshot({ path: path.join(SHOTS, '04-raporlar-sayfasi.png'), fullPage: true });
    return { rows: n, first: (await rows.first().innerText()).replace(/\s+/g, ' ') };
  });

  await step('R-UI-06', 'Rapor arayüzden onayla silinir (vazgeçilirse silinmez)', page, async () => {
    const del = page.getByRole('button', { name: /^Rapor #\d+ sil$/ }).first();
    const label = await del.getAttribute('aria-label');
    await del.click();
    await page.getByRole('button', { name: 'Vazgeç' }).click();
    expect((await page.getByRole('table').locator('tbody tr').count()) === 2, 'vazgeç sonrası satır silindi');
    await del.click();
    await page.screenshot({ path: path.join(SHOTS, '05-silme-onayi.png') });
    await page.getByRole('button', { name: 'Raporu sil' }).click();
    await page.getByText(/Rapor #\d+ silindi\./).waitFor();
    const n = await page.getByRole('table').locator('tbody tr').count();
    expect(n === 1, `silme sonrası ${n} satır`);
    return { deleted: label, remaining: n, deletedId: Number(/#(\d+)/.exec(label)[1]) };
  });

  await browser.close();
  process.stdout.write(`${JSON.stringify({ steps, downloads, consoleIssues })}\n`);
})().catch((e) => {
  process.stdout.write(`${JSON.stringify({ steps, downloads, consoleIssues, fatal: String(e) })}\n`);
  process.exit(1);
});
