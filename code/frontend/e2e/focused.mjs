// Focused real-browser checks for the handover changes: Chen ER diagram, profile selection keeping rules,
// restyled stepper/empty state, no console errors. Run: npm run build && npm run e2e:focused
import { chromium } from 'playwright-core';
import { preview } from 'vite';
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';

const SHOTS = process.env.E2E_SHOTS || join(process.cwd(), 'e2e', 'screens');
mkdirSync(SHOTS, { recursive: true });
const server = await preview({ preview: { host: '127.0.0.1', port: 4174, strictPort: true, open: false } });
const BASE = 'http://127.0.0.1:4174/';
const browser = await chromium.launch({ channel: 'chrome', headless: true });
const problems = [], results = [];
const T = { timeout: 8000 };
const step = async (name, fn) => { try { await fn(); results.push([true, name]); console.log('PASS', name); } catch (e) { results.push([false, name]); console.log('FAIL', name, '->', String(e.message).split('\n')[0]); } };
const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
const page = await ctx.newPage();
page.on('console', (m) => { if (['error', 'warning'].includes(m.type())) problems.push(`${m.type()}: ${m.text()}`); });
page.on('pageerror', (e) => problems.push(`pageerror: ${e.message}`));
page.on('requestfailed', (r) => problems.push(`requestfailed: ${r.url()}`));
const scale = async () => Number(/scale\(([\d.]+)\)/.exec(await page.getByTestId('chen-canvas').getAttribute('transform'))[1]);

await page.goto(`${BASE}#/start`);
await step('stepper: eight steps with markers, current step has aria-current', async () => {
  await page.getByRole('radio', { name: /Relational ETL/ }).click(T);
  const li = page.getByRole('navigation', { name: 'Journey progress' }).locator('li');
  if ((await li.count()) !== 8) throw new Error('not 8 steps');
  await page.getByRole('navigation', { name: 'Journey progress' }).locator('[aria-current=step]').waitFor(T);
  await page.screenshot({ path: join(SHOTS, 'focused-stepper.png'), clip: { x: 0, y: 0, width: 1280, height: 200 } });
});
await page.getByRole('button', { name: /Continue to Schema/ }).click(T);
await page.getByRole('button', { name: 'Load bundled sample' }).click(T);
await page.getByText('Valid', { exact: true }).waitFor(T);
await page.getByRole('button', { name: /Continue to Clean Preview/ }).click(T);

await step('chen: diagram renders entities, diamonds and cardinalities from the schema', async () => {
  await page.getByRole('group', { name: /Chen notation/ }).waitFor(T);
  if ((await page.locator('[data-entity]').count()) < 4) throw new Error('entities missing');
  if ((await page.locator('[data-relationship] polygon').count()) < 3) throw new Error('relationship diamonds missing');
  if ((await page.locator('[data-card]').count()) < 6) throw new Error('cardinality labels missing');
  if (await page.locator('[data-attr]').count()) throw new Error('attributes should start collapsed');
});
await step('chen: click expands attributes, PK underlined, FK dashed; click again collapses', async () => {
  const orders = page.locator('[data-entity="orders"]');
  await orders.click(T);
  await page.locator('[data-attr^="orders."]').first().waitFor(T);
  if (!(await page.locator('[data-attr="orders.order_id"][data-pk]').count())) throw new Error('PK not marked');
  if (!(await page.locator('[data-attr="orders.customer_id"][data-fk]').count())) throw new Error('FK not marked');
  if ((await orders.getAttribute('aria-expanded')) !== 'true') throw new Error('aria-expanded');
  await page.screenshot({ path: join(SHOTS, 'focused-chen-expanded.png'), fullPage: true });
  await orders.click(T);
  if (await page.locator('[data-attr^="orders."]').count()) throw new Error('did not collapse');
});
await step('chen: zoom in/out, wheel zoom, drag pan, fit to view', async () => {
  const k0 = await scale();
  await page.getByRole('button', { name: 'Zoom in' }).click(T);
  if (!((await scale()) > k0)) throw new Error('zoom in');
  await page.getByRole('button', { name: 'Zoom out' }).click(T); await page.getByRole('button', { name: 'Zoom out' }).click(T);
  if (!((await scale()) < k0)) throw new Error('zoom out');
  const vp = page.getByTestId('chen-viewport'); await vp.scrollIntoViewIfNeeded(); const box = await vp.boundingBox();
  const before = await page.getByTestId('chen-canvas').getAttribute('transform');
  await page.mouse.move(box.x + box.width - 40, box.y + 30); await page.mouse.down(); await page.mouse.move(box.x + box.width - 140, box.y + 90, { steps: 5 }); await page.mouse.up();
  if ((await page.getByTestId('chen-canvas').getAttribute('transform')) === before) throw new Error('pan did nothing');
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2); const k1 = await scale(); await page.mouse.wheel(0, -300);
  await page.waitForFunction((k) => Number(/scale\(([\d.]+)\)/.exec(document.querySelector('[data-testid=chen-canvas]').getAttribute('transform'))[1]) > k, k1, T);
  await page.getByRole('button', { name: 'Fit to view' }).click(T);
  if (Math.abs((await scale()) - k0) > 0.02) throw new Error('fit did not restore the fitted scale');
});
await step('chen: Expand all shows every entity\'s attributes; keyboard toggle works', async () => {
  await page.getByRole('button', { name: 'Expand all' }).click(T);
  if ((await page.locator('[data-attr]').count()) < 20) throw new Error('too few attributes');
  await page.getByRole('button', { name: 'Collapse all' }).click(T);
  await page.locator('[data-entity="customers"]').focus(); await page.keyboard.press('Enter');
  await page.locator('[data-attr^="customers."]').first().waitFor(T);
});
await step('chen: no page-level horizontal overflow at 360 px', async () => {
  await page.setViewportSize({ width: 360, height: 740 });
  await page.getByRole('group', { name: /Chen notation/ }).waitFor(T);
  const o = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  if (o > 1) throw new Error(`overflow ${o}px`);
  await page.screenshot({ path: join(SHOTS, 'focused-chen-360.png'), fullPage: true });
  await page.setViewportSize({ width: 1280, height: 900 });
});
await step('scenario: choosing a profile keeps defect rules, seed and shows an idle-rule warning', async () => {
  await page.getByRole('button', { name: /Looks right/ }).click(T);
  await page.getByLabel('Seed').waitFor(T);
  const rules = await page.getByRole('button', { name: /Remove rule/ }).count();
  const seed = await page.getByLabel('Seed').inputValue();
  if (rules < 1) throw new Error('no default rules');
  await page.getByRole('radio', { name: /Valid/i }).first().click(T);
  if ((await page.getByRole('button', { name: /Remove rule/ }).count()) !== rules) throw new Error('rules lost');
  if ((await page.getByLabel('Seed').inputValue()) !== seed) throw new Error('seed lost');
  await page.getByText(/nothing will be planted/).first().waitFor(T);
  await page.getByRole('radio', { name: /Mixed/i }).first().click(T);
  await page.getByRole('button', { name: /Continue to Defect Preview/ }).click(T);
  await page.locator('[data-flag]').first().waitFor(T);
});
await step('empty state: restyled component renders in Schema step', async () => {
  await page.goto(`${BASE}#/start`); await page.getByRole('button', { name: /Start over/ }).click(T); await page.getByRole('button', { name: 'Discard and restart' }).click(T);
  await page.getByRole('radio', { name: /API payloads/ }).click(T); await page.getByRole('button', { name: /Continue to Schema/ }).click(T);
  await page.getByRole('heading', { name: 'No schema yet' }).waitFor(T);
  await page.screenshot({ path: join(SHOTS, 'focused-empty.png') });
});

await browser.close(); await server.close();
const uniq = [...new Set(problems)];
console.log(`\nConsole errors/warnings/failed requests: ${uniq.length}`); uniq.forEach((p) => console.log('  ', p));
const bad = results.filter((r) => !r[0]).length;
console.log(`${results.length - bad}/${results.length} focused browser checks passed`);
process.exit(bad || uniq.length ? 1 : 0);
