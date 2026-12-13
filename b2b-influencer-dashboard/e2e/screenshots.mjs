/**
 * Captures the README screenshots from the running application (no mocks).
 * Start the backend (:8000) and a production frontend build (:3000), then:
 *   BASE_URL=http://127.0.0.1:3000 CHROME_PATH=<chrome> node e2e/screenshots.mjs
 * Output: ../docs/screenshots/*.png (override with SCREENSHOT_DIR).
 */
import fs from 'node:fs';
import path from 'node:path';
import { chromium } from 'playwright-core';

const BASE = (process.env.BASE_URL || 'http://127.0.0.1:3000').replace(/\/$/, '');
const HERE = path.dirname(new URL(import.meta.url).pathname);
const OUT = process.env.SCREENSHOT_DIR || path.join(HERE, '..', '..', 'docs', 'screenshots');
fs.mkdirSync(OUT, { recursive: true });
const stamp = Date.now().toString(36);
const U = { username: `shots_${stamp}`, email: `shots_${stamp}@example.com`, password: `Shots-${stamp.slice(-4)}-pw7` };

const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : { channel: 'chrome' });
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
const page = await ctx.newPage();
const nav = (re) => page.getByRole('navigation', { name: 'Main navigation' }).getByRole('button', { name: re }).click();
const shot = async (name) => {
  await page.waitForTimeout(1200); // let charts and the force layout settle
  await page.screenshot({ path: path.join(OUT, `${name}.png`) });
  console.log(`  saved ${name}.png`);
};

await page.goto(BASE, { waitUntil: 'networkidle' });
await page.getByRole('button', { name: /launch studio/i }).first().click();
await page.getByRole('button', { name: 'Create an account' }).click();
await page.locator('#auth-username').fill(U.username);
await page.locator('#auth-email').fill(U.email);
await page.locator('#auth-password').fill(U.password);
await page.locator('#auth-confirm').fill(U.password);
await page.locator('button[type="submit"]').click();
await page.getByTestId('kpi-creators').waitFor({ timeout: 30000 });
await page.getByTestId('top-influencers').waitFor({ timeout: 30000 });
await shot('overview');

await nav(/Network Topology/);
await page.locator('canvas').first().waitFor({ timeout: 30000 });
await page.waitForTimeout(3000);
await shot('topology');

await nav(/Influencer Explorer/);
await page.getByTestId('rankings-table').locator('tbody tr').first().waitFor({ timeout: 30000 });
await shot('explorer');

await nav(/^Budget Optimizer/);
await page.locator('#opt-budget').fill('50000');
await page.getByLabel(/^algorithm/i).selectOption('celf');
await Promise.all([
  page.waitForResponse((r) => r.url().includes('/api/v1/optimize') && r.request().method() === 'POST', { timeout: 120000 }),
  page.getByRole('button', { name: /run optimization/i }).click(),
]);
await page.getByTestId('optimizer-summary').waitFor();
await shot('optimizer');

await nav(/^Algorithm Comparison/);
await page.locator('main').getByRole('button', { name: /compare all models/i }).click();
await page.getByTestId('comparison-verdict').waitFor({ timeout: 180000 });
await shot('comparison');

await nav(/^Monte Carlo/);
const select = page.locator('main select').first();
await select.waitFor();
const options = await select.locator('option').allInnerTexts();
const idx = options.findIndex((o) => /^Optimizer: CELF/.test(o));
if (idx >= 0) await select.selectOption({ index: idx });
await Promise.all([
  page.waitForResponse((r) => r.url().includes('/api/v1/evaluate/monte-carlo'), { timeout: 120000 }),
  page.getByRole('button', { name: /run monte carlo/i }).click(),
]);
await page.getByTestId('mc-result').waitFor();
await shot('monte-carlo');

await browser.close();
console.log(`Screenshots written to ${OUT}`);
