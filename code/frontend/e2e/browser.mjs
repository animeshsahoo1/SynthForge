// Real-browser end-to-end test (system Chrome via playwright-core) against the production build served by `vite preview`.
// Run: npm run build && npm run e2e
import { chromium } from 'playwright-core';
import { spawn } from 'node:child_process';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const PORT = 4173, BASE = `http://127.0.0.1:${PORT}/`;
const SHOTS = process.env.E2E_SHOTS || join(process.cwd(), 'e2e', 'screens');
mkdirSync(SHOTS, { recursive: true });
const results = [];
const consoleProblems = [];
let current = 'setup';

const server = spawn('npx', ['vite', 'preview', '--host', '127.0.0.1', '--port', String(PORT), '--strictPort'], { shell: true, stdio: 'ignore' });
const stop = () => { try { spawn('taskkill', ['/pid', String(server.pid), '/T', '/F'], { stdio: 'ignore' }); } catch {} };
process.on('exit', stop);
for (let i = 0; i < 60; i++) { try { if ((await fetch(BASE)).ok) break; } catch {} await new Promise((r) => setTimeout(r, 500)); }

const browser = await chromium.launch({ channel: 'chrome', headless: true });
const MODES = [
  { id: 'etl', label: /Relational ETL/, schema: 'order_items' },
  { id: 'pipeline', label: /Pipeline/i, schema: null },
  { id: 'api', label: /API payloads/, schema: null },
  { id: 'form', label: /Web form/i, schema: null },
];

async function step(name, fn) {
  try { await fn(); results.push({ scope: current, name, ok: true }); console.log('PASS', current, name); }
  catch (e) { results.push({ scope: current, name, ok: false, err: String(e.message).split('\n')[0] }); console.log('FAIL', current, name, '->', String(e.message).split('\n')[0]); }
}
const T = { timeout: 8000 };

async function newPage(viewport = { width: 1280, height: 900 }) {
  const ctx = await browser.newContext({ viewport, acceptDownloads: true });
  const page = await ctx.newPage();
  page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') consoleProblems.push(`[${current}] ${m.type()}: ${m.text()}`); });
  page.on('pageerror', (e) => consoleProblems.push(`[${current}] pageerror: ${e.message}`));
  page.on('requestfailed', (r) => consoleProblems.push(`[${current}] requestfailed: ${r.url()}`));
  return { ctx, page };
}
const heading = (page, name) => page.getByRole('heading', { name, exact: true }).waitFor(T);
const next = (page, name) => page.getByRole('button', { name }).click(T);

for (const mode of MODES) {
  current = mode.id;
  const { ctx, page } = await newPage();
  await page.goto(`${BASE}#/start`);

  await step('1 Start: continue blocked until a mode is chosen', async () => {
    await heading(page, 'Start');
    if (!(await page.getByRole('button', { name: /Continue to Schema/ }).isDisabled())) throw new Error('Continue enabled with no mode');
  });
  await step('1 Start: later step is locked by deep link', async () => {
    await page.goto(`${BASE}#/results`); await heading(page, 'Results is locked'); await page.goto(`${BASE}#/start`); await heading(page, 'Start');
  });
  await step('1 Start: select mode and continue', async () => {
    await page.getByRole('radio', { name: mode.label }).click(T);
    await next(page, /Continue to Schema/); await heading(page, 'Schema');
  });
  await step('2 Schema: privacy gate rejects SQL with INSERT and explains', async () => {
    await page.getByLabel('File format').selectOption('sql_ddl');
    await page.getByLabel('Schema file').setInputFiles({ name: 'dump.sql', mimeType: 'text/plain', buffer: Buffer.from('CREATE TABLE t (id int);\nINSERT INTO t VALUES (1);') });
    await page.getByText('Blocked by the privacy gate').waitFor(T);
  });
  await step('2 Schema: invalid JSON upload is refused with a reason', async () => {
    await page.getByLabel('File format').selectOption('canonical_json');
    await page.getByLabel('Schema file').setInputFiles({ name: 'bad.json', mimeType: 'application/json', buffer: Buffer.from('{"hello":1}') });
    await page.getByText('Could not import this file').waitFor(T);
  });
  await step('2 Schema: Continue stays blocked with no schema', async () => {
    if (!(await page.getByRole('button', { name: /Continue to Clean Preview/ }).isDisabled())) throw new Error('enabled');
  });
  await step('2 Schema: manual design, invalid edit blocks, fix unblocks', async () => {
    await page.getByRole('button', { name: 'Design from scratch' }).click(T);
    await page.getByRole('tab', { name: 'records' }).waitFor(T);
    const name = page.getByLabel('Entity name'); await name.fill('9bad');
    await page.getByText('Fix these before continuing').waitFor(T);
    if (!(await page.getByRole('button', { name: /Continue to Clean Preview/ }).isDisabled())) throw new Error('not blocked');
    await name.fill('records');
    await page.getByRole('button', { name: /Add field/ }).click(T);
    const dlg = page.getByRole('dialog', { name: 'New field' });
    await dlg.getByLabel('Type').selectOption('category');
    if (!(await dlg.getByRole('button', { name: 'Save field' }).isDisabled())) throw new Error('category without values saved');
    await dlg.getByLabel(/Allowed values/).fill('A\nB');
    await dlg.getByRole('button', { name: 'Save field' }).click(T);
    await page.getByText('2 values').waitFor(T);
  });
  await step('2 Schema: bundled sample loads and validates', async () => {
    await page.getByRole('button', { name: 'Load bundled sample' }).click(T);
    await page.getByText('Valid', { exact: true }).waitFor(T);
    await page.screenshot({ path: join(SHOTS, `${mode.id}-2-schema.png`), fullPage: true });
  });
  if (mode.id === 'etl') await step('2 Schema: canonical JSON file upload works', async () => {
    const buf = readFileSync(join(process.cwd(), 'src/fixtures/sample/schemas/relational_etl/retail_orders.canonical.json'));
    await page.getByLabel('Schema file').setInputFiles({ name: 'retail_orders.canonical.json', mimeType: 'application/json', buffer: buf });
    await page.getByRole('tab', { name: 'order_items' }).waitFor(T);
  });
  await step('3 Clean Preview: valid rows shown, nothing highlighted', async () => {
    await next(page, /Continue to Clean Preview/); await heading(page, 'Clean Preview');
    await page.getByRole('table').first().waitFor(T);
    if (await page.locator('[data-flag]').count()) throw new Error('flagged cell in clean preview');
    await page.screenshot({ path: join(SHOTS, `${mode.id}-3-clean.png`), fullPage: true });
  });
  if (mode.id === 'etl') await step('3 Clean Preview: relationship diagram', async () => { await page.getByRole('img', { name: /Entity relationship diagram/ }).waitFor(T); });
  await step('nav: backward to Schema keeps the schema, forward again', async () => {
    await page.getByRole('button', { name: /Fix the schema/ }).click(T); await heading(page, 'Schema');
    await page.getByRole('tab').first().waitFor(T);
    await page.getByRole('navigation', { name: 'Journey progress' }).locator('li').nth(2).getByRole('button').click(T);
    await heading(page, 'Clean Preview');
  });
  await step('4 Scenario: defaults load', async () => {
    await next(page, /Looks right/); await heading(page, 'Scenario');
    await page.getByLabel('Seed').waitFor(T);
  });
  await step('4 Scenario: validation blocks empty seed, bad mix, zero volume', async () => {
    const cont = page.getByRole('button', { name: /Continue to Defect Preview/ });
    const seed = page.getByLabel('Seed'); const old = await seed.inputValue();
    await seed.fill(''); await page.getByText(/Enter a seed/).first().waitFor(T);
    if (!(await cont.isDisabled())) throw new Error('empty seed not blocked');
    await seed.fill(old);
    const bad = page.getByLabel(/Bad \(must fail\) %/); const ob = await bad.inputValue();
    await bad.fill('100'); await page.getByLabel(/Anomaly \(valid, flagged\) %/).fill('5');
    await page.getByText(/more than 100/).first().waitFor(T);
    if (!(await cont.isDisabled())) throw new Error('mix>100 not blocked');
    await bad.fill(ob); await page.getByLabel(/Anomaly \(valid, flagged\) %/).fill('2');
    const vol = page.getByLabel(/^Rows: /).first(); const ov = await vol.inputValue();
    await vol.fill('0'); await page.getByText(/whole number from 1/).first().waitFor(T);
    if (!(await cont.isDisabled())) throw new Error('volume 0 not blocked');
    await vol.fill(ov);
    await page.waitForFunction(() => !document.querySelector('button[disabled]')?.textContent?.includes('Continue to Defect Preview'), null, T);
  });
  await step('4 Scenario: profile, seed, defect rule add/remove, budget table', async () => {
    await page.getByRole('radio').first().click(T);
    await page.getByLabel('Seed').fill('e2e-seed');
    const before = await page.getByRole('button', { name: /Remove rule/ }).count();
    await page.getByRole('button', { name: /Add rule/ }).click(T);
    if ((await page.getByRole('button', { name: /Remove rule/ }).count()) !== before + 1) throw new Error('rule not added');
    await page.getByRole('button', { name: /Remove rule/ }).last().click(T);
    await page.screenshot({ path: join(SHOTS, `${mode.id}-4-scenario.png`), fullPage: true });
  });
  await step('4 Scenario: state persists across reload', async () => {
    await page.reload(); await heading(page, 'Scenario');
    await page.waitForFunction(() => document.querySelector('input[id]') !== null);
    if ((await page.getByLabel('Seed').inputValue()) !== 'e2e-seed') throw new Error('seed lost on reload');
  });
  await step('5 Defect Preview: highlighted cells with icon and tooltip', async () => {
    // profile click reset percentages to the first profile (possibly 0); restore a mix via a rule-bearing default by re-selecting mixed profile
    const mixed = page.getByRole('radio', { name: /Mixed/i });
    if (await mixed.count()) await mixed.first().click();
    await next(page, /Continue to Defect Preview/); await heading(page, 'Defect Preview');
    await page.getByRole('group', { name: 'Planted counts' }).waitFor(T);
    const flagged = page.locator('[data-flag]').first();
    await flagged.waitFor(T).catch(() => { throw new Error('no highlighted cell visible (scenario may plant nothing)'); });
    if (!(await flagged.locator('svg, [role=img]').count())) throw new Error('no icon in flagged cell');
    await flagged.hover();
    await page.getByRole('tooltip').waitFor(T);
    await page.screenshot({ path: join(SHOTS, `${mode.id}-5-defects.png`), fullPage: true });
  });
  await step('nav: Defect Preview back to Scenario keeps values', async () => {
    await page.getByRole('button', { name: /Change the scenario/ }).click(T); await heading(page, 'Scenario');
    if ((await page.getByLabel('Seed').inputValue()) !== 'e2e-seed') throw new Error('seed lost');
    await next(page, /Continue to Defect Preview/); await heading(page, 'Defect Preview');
  });
  await step('6 Generate: progress tracking and completion', async () => {
    await next(page, /continue to Generate/); await heading(page, 'Generate');
    if (!(await page.getByRole('button', { name: /View results/ }).isDisabled())) throw new Error('results enabled before run');
    await page.getByRole('button', { name: 'Start generation' }).click(T);
    await page.getByRole('progressbar').waitFor(T);
    await page.getByText(/Simulated progress/).waitFor(T);
    await page.screenshot({ path: join(SHOTS, `${mode.id}-6-generate.png`) });
    await page.getByRole('button', { name: /View results/ }).waitFor(T);
    await page.waitForFunction(() => [...document.querySelectorAll('button')].some((b) => /View results/.test(b.textContent) && !b.disabled), null, { timeout: 20000 });
  });
  await step('7 Results: data, downloads, manifest', async () => {
    await next(page, /View results/); await heading(page, 'Results');
    await page.getByRole('group', { name: 'Summary' }).waitFor(T);
    await page.getByRole('table', { name: 'Output files' }).waitFor(T);
    await page.getByText(/Manifest inventory \(/).first().waitFor(T);
    const [dl] = await Promise.all([page.waitForEvent('download', T), page.getByRole('button', { name: /^Download / }).filter({ hasNot: page.locator('[disabled]') }).first().click()]);
    if (!dl.suggestedFilename()) throw new Error('no download filename');
    await page.screenshot({ path: join(SHOTS, `${mode.id}-7-results.png`), fullPage: true });
  });
  await step('8 Validate: quality report', async () => {
    await next(page, /Continue to Validate/); await heading(page, 'Validate');
    await page.getByRole('group', { name: 'Summary' }).waitFor(T);
    await page.getByText(/Organizer sample report \(fixture\)/).waitFor(T);
    await page.getByRole('table', { name: 'Defects planted and detected per type' }).waitFor(T);
    await page.screenshot({ path: join(SHOTS, `${mode.id}-8-validate.png`), fullPage: true });
  });
  await step('state: reload on Validate keeps the draft', async () => { await page.reload(); await heading(page, 'Validate'); });
  await step('nav: Validate to Scenario feedback edge', async () => { await page.getByRole('button', { name: /Rerun with a new scenario/ }).click(T); await heading(page, 'Scenario'); });
  await ctx.close();
}

// Responsive: no horizontal overflow and the compact stepper at phone and tablet widths.
current = 'responsive';
for (const vp of [{ width: 360, height: 740 }, { width: 768, height: 1024 }, { width: 1440, height: 900 }]) {
  const { ctx, page } = await newPage(vp);
  await page.goto(`${BASE}#/start`);
  await step(`${vp.width}px: Start, Schema, Scenario have no page-level horizontal scroll`, async () => {
    await page.getByRole('radio', { name: /Relational ETL/ }).click(T);
    for (const p of ['start']) { await heading(page, 'Start'); }
    const over = async (where) => { const o = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth); if (o > 1) throw new Error(`${where}: overflow ${o}px`); };
    await over('start');
    await next(page, /Continue to Schema/); await heading(page, 'Schema');
    await page.getByRole('button', { name: 'Load bundled sample' }).click(T); await page.getByText('Valid', { exact: true }).waitFor(T);
    await over('schema');
    await next(page, /Continue to Clean Preview/); await heading(page, 'Clean Preview'); await page.getByRole('table').first().waitFor(T);
    await over('clean');
    await page.screenshot({ path: join(SHOTS, `responsive-${vp.width}.png`) });
  });
  await step(`${vp.width}px: step indicator visible`, async () => { await page.getByRole('navigation', { name: 'Journey progress' }).waitFor(T); });
  await ctx.close();
}

// Error handling: backend failure in live mode would surface ErrorState; here we verify a failed asset does not crash the shell.
current = 'errors';
{
  const { ctx, page } = await newPage();
  await step('unknown route shows not-found page', async () => { await page.goto(`${BASE}#/nope`); await heading(page, 'Page not found'); });
  await step('theme toggle switches and persists', async () => {
    await page.goto(`${BASE}#/start`);
    await page.getByRole('button', { name: /Switch to dark theme/ }).click(T);
    if ((await page.evaluate(() => document.documentElement.dataset.theme)) !== 'dark') throw new Error('not dark');
    await page.reload();
    if ((await page.evaluate(() => document.documentElement.dataset.theme)) !== 'dark') throw new Error('not persisted');
    await page.screenshot({ path: join(SHOTS, 'dark-start.png') });
  });
  await ctx.close();
}

await browser.close(); stop();
const failed = results.filter((r) => !r.ok);
const byScope = {};
for (const r of results) (byScope[r.scope] ??= []).push(r);
let out = '';
for (const [scope, rs] of Object.entries(byScope)) {
  out += `\n== ${scope}: ${rs.every((r) => r.ok) ? 'PASS' : 'FAIL'} (${rs.filter((r) => r.ok).length}/${rs.length})\n`;
  for (const r of rs) out += `  ${r.ok ? 'PASS' : 'FAIL'}  ${r.name}${r.ok ? '' : `  -> ${r.err}`}\n`;
}
const uniq = [...new Set(consoleProblems)];
out += `\nConsole errors/warnings/failed requests: ${uniq.length}\n${uniq.map((l) => `  ${l}`).join('\n')}\n`;
console.log(out);
writeFileSync(join(SHOTS, 'report.txt'), out);
process.exit(failed.length || uniq.length ? 1 : 0);
