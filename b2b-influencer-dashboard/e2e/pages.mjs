/**
 * Real-stack checks for the redesigned pages: each result shown is compared with a
 * direct API call. Run against a backend and a production frontend build:
 *   BASE_URL=http://127.0.0.1:3000 CHROME_PATH=<chrome> node e2e/pages.mjs
 */
import fs from 'node:fs';
import path from 'node:path';
import { chromium } from 'playwright-core';

const BASE = (process.env.BASE_URL || 'http://127.0.0.1:3000').replace(/\/$/, '');
const OUT = process.env.E2E_OUT || path.join(path.dirname(new URL(import.meta.url).pathname), 'out', 'pages');
fs.mkdirSync(OUT, { recursive: true });
const stamp = Date.now().toString(36);
const U = { username: `pages_${stamp}`, email: `pages_${stamp}@example.com`, password: `Check-${stamp.slice(-4)}-pw7` };
const results = [];
const assert = (c, m) => { if (!c) throw new Error(m); };
let page, token;
async function step(n, name, fn) {
  const t0 = Date.now();
  try {
    const detail = await fn();
    results.push({ n, name, status: 'passed', ms: Date.now() - t0, detail });
    console.log(`  ✓ ${String(n).padStart(2)} ${name} — ${detail}`);
  } catch (e) {
    results.push({ n, name, status: 'failed', ms: Date.now() - t0, error: String(e.message ?? e).slice(0, 400) });
    console.log(`  ✗ ${String(n).padStart(2)} ${name}\n      ${String(e.message ?? e).split('\n')[0]}`);
    await page.screenshot({ path: path.join(OUT, `fail-${n}.png`) }).catch(() => {});
  }
}
const api = async (method, p, body) => {
  const r = await fetch(BASE + p, { method, headers: { Authorization: `Bearer ${token}`, ...(body ? { 'Content-Type': 'application/json' } : {}) }, body: body ? JSON.stringify(body) : undefined });
  return r.json();
};
const nav = (re) => page.getByRole('navigation', { name: 'Main navigation' }).getByRole('button', { name: re }).click();

const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : { channel: 'chrome' });
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true });
page = await ctx.newPage();
const consoleErrors = [];
page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text().slice(0, 200)); });
page.on('pageerror', (e) => consoleErrors.push(`pageerror: ${e.message.slice(0, 200)}`));
console.log(`GraphIQ page checks against ${BASE}`);

await step(1, 'Register and land on Overview', async () => {
  await page.goto(BASE, { waitUntil: 'networkidle' });
  await page.getByRole('button', { name: /launch studio/i }).first().click();
  await page.getByRole('button', { name: 'Create an account' }).click();
  await page.locator('#auth-username').fill(U.username);
  await page.locator('#auth-email').fill(U.email);
  await page.locator('#auth-password').fill(U.password);
  await page.locator('#auth-confirm').fill(U.password);
  await page.locator('button[type="submit"]').click();
  await page.getByTestId('kpi-creators').waitFor({ timeout: 20000 });
  token = await page.evaluate(() => localStorage.getItem('graphiq_token'));
  const crumb = await page.getByRole('navigation', { name: 'Breadcrumb' }).innerText();
  assert(/Overview/.test(crumb), `breadcrumb ${crumb}`);
  return `${U.username}; breadcrumb “${crumb.replace(/\n/g, ' ')}”`;
});

await step(2, 'Explorer cost and influence filters match the API', async () => {
  await nav(/Influencer Explorer/);
  await page.getByLabel('Min cost (INR)').fill('2000');
  await page.getByLabel('Max cost (INR)').fill('6000');
  await page.getByLabel('Minimum influence score').selectOption('0.1');
  const direct = await api('GET', '/api/v1/analytics/rankings?rank_by=influence_score&min_cost=2000&max_cost=6000&min_influence_score=0.1&page_size=25');
  await page.getByTestId('rankings-total').filter({ hasText: `${direct.total.toLocaleString('en-IN')} creators` }).waitFor({ timeout: 15000 });
  const first = await page.getByTestId('rankings-table').locator('tbody tr').first().innerText();
  assert(first.includes(direct.items[0].influencer_id), 'first row differs');
  return `${direct.total} creators between ₹2,000 and ₹6,000 with score ≥ 0.1; #1 ${direct.items[0].influencer_id}`;
});

let seeds;
await step(3, 'Select rows and simulate them in Influence Propagation', async () => {
  const rows = page.getByTestId('rankings-table').locator('tbody tr');
  seeds = [];
  for (let i = 0; i < 2; i++) {
    const id = (await rows.nth(i).locator('td').nth(2).locator('.font-mono').innerText()).split(' ')[0];
    seeds.push(id);
    await page.getByLabel(`Select ${id}`).check();
  }
  await page.getByTestId('selection-bar').getByRole('button', { name: /Simulate as seed set/ }).click();
  await page.getByTestId('seed-list').waitFor();
  const [resp] = await Promise.all([
    page.waitForResponse((r) => r.url().endsWith('/api/v1/evaluate/monte-carlo'), { timeout: 60000 }),
    page.getByRole('button', { name: /Run simulation/ }).click(),
  ]);
  const body = JSON.parse(resp.request().postData());
  assert(JSON.stringify(body.seed_ids) === JSON.stringify(seeds), `sent ${body.seed_ids}, selected ${seeds}`);
  const mc = await resp.json();
  const direct = await api('POST', '/api/v1/evaluate/monte-carlo', { seed_ids: seeds, num_simulations: 200, random_seed: 2026 });
  assert(mc.expected_spread === direct.expected_spread, 'UI result differs from direct call');
  await page.getByTestId('propagation-result').getByText(mc.expected_spread.toFixed(2), { exact: true }).waitFor();
  return `${seeds.join(', ')} → expected spread ${mc.expected_spread.toFixed(2)} (same as a direct call)`;
});

await step(4, 'Marginal gain of one more creator matches the API', async () => {
  const cand = 'user_3153';
  await page.getByLabel('Candidate creator ID').fill(seeds.includes(cand) ? 'user_618' : cand);
  const c = seeds.includes(cand) ? 'user_618' : cand;
  await page.getByRole('button', { name: /Estimate marginal gain/ }).click();
  const box = page.getByTestId('marginal-gain');
  await box.waitFor({ timeout: 60000 });
  const direct = await api('POST', '/api/v1/evaluate/marginal-gain', { seed_ids: seeds, candidate_id: c, num_simulations: 200, random_seed: 2026 });
  assert((await box.innerText()).includes(`+${direct.marginal_gain.toFixed(2)}`), 'marginal gain differs');
  return `${c}: +${direct.marginal_gain.toFixed(2)} expected activations`;
});

await step(5, 'Network Analytics shows backend degree bins and methodology', async () => {
  await nav(/Network Analytics/);
  const stats = await api('GET', '/api/v1/graph/stats');
  await page.getByTestId('network-stats').getByText(stats.num_edges.toLocaleString('en-IN'), { exact: true }).waitFor();
  await page.getByText(/Louvain, resolution/).waitFor();
  const bars = await page.getByRole('img', { name: 'In-degree histogram' }).locator('.recharts-bar-rectangle').count();
  assert(bars === Object.keys(stats.in_degree.histogram).length, `${bars} bars vs ${Object.keys(stats.in_degree.histogram).length} bins`);
  assert((await page.getByTestId('unavailable').count()) === 2, 'clustering/diameter notices missing');
  return `${bars} in-degree bins drawn (backend has ${Object.keys(stats.in_degree.histogram).length}); clustering and diameter marked unavailable`;
});

await step(6, 'Community → Network Topology shows that community', async () => {
  await nav(/Community Detection/);
  const cm = await api('GET', '/api/v1/analytics/communities?page_size=200');
  const target = cm.items[3].community_id;
  await page.getByRole('button', { name: `Open community ${target}`, exact: true }).click();
  await page.getByTestId('community-detail').getByRole('button', { name: /Highlight in Network Topology/ }).click();
  await page.getByTestId('graph-meta').getByText(`Community ${target}`).waitFor({ timeout: 30000 });
  assert(page.url().includes(`#/topology?community=${target}`), page.url());
  return `community ${target} opened in the topology (${page.url().split('#')[1]})`;
});

await step(7, 'Reports download CSV built from the API', async () => {
  await nav(/^Reports/);
  const [dl] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: 'Download Communities report as CSV' }).click()]);
  const file = path.join(OUT, dl.suggestedFilename());
  await dl.saveAs(file);
  const lines = fs.readFileSync(file, 'utf8').trim().split('\n');
  const cm = await api('GET', '/api/v1/analytics/communities?page_size=200');
  assert(lines.length - 1 === cm.items.length, `${lines.length - 1} rows vs ${cm.items.length}`);
  assert(lines[1].startsWith(`${cm.items[0].community_id},${cm.items[0].size},`), 'first row differs');
  assert(await page.getByRole('button', { name: 'Download Latest optimization report as CSV' }).isDisabled(), 'optimization report should wait for a run');
  return `${dl.suggestedFilename()}: ${lines.length - 1} communities, first row matches`;
});

await step(8, 'Sidebar collapse persists; settings show the account', async () => {
  await page.getByRole('button', { name: 'Collapse sidebar' }).click();
  await page.reload({ waitUntil: 'networkidle' });
  await page.getByRole('button', { name: 'Expand sidebar' }).waitFor({ timeout: 15000 });
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('button', { name: 'Settings' }).click();
  await page.getByText(U.email).waitFor();
  await page.getByRole('button', { name: 'Expand sidebar' }).click();
  return 'collapsed state survived a reload; Settings lists the account e-mail';
});

await step(9, 'User menu signs out (token revoked)', async () => {
  await page.getByRole('button', { name: `Account menu for ${U.username}` }).click();
  await page.getByRole('menuitem', { name: 'Sign out' }).click();
  await page.getByRole('button', { name: /launch studio/i }).first().waitFor();
  const r = await fetch(`${BASE}/api/auth/me`, { headers: { Authorization: `Bearer ${token}` } });
  assert(r.status === 401, `token still valid (${r.status})`);
  return 'back on the landing page; /api/auth/me answers 401 for the old token';
});

await step(10, 'No console errors', async () => {
  const real = consoleErrors.filter((e) => !/401|Unauthorized/.test(e));
  assert(real.length === 0, real.join(' | '));
  return `${consoleErrors.length} messages, none unexpected`;
});

const passed = results.filter((r) => r.status === 'passed').length;
fs.writeFileSync(path.join(OUT, 'results.json'), JSON.stringify({ base_url: BASE, total: 10, passed, steps: results, console_errors: consoleErrors.slice(0, 20) }, null, 2));
console.log(`\n${passed}/10 passed. Results: ${path.join(OUT, 'results.json')}`);
await browser.close();
process.exitCode = passed === 10 ? 0 : 1;
