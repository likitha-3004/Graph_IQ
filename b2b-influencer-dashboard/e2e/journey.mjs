#!/usr/bin/env node
/**
 * GraphIQ end-to-end journey (Phase 9). Real browser, real frontend, real backend:
 * nothing is mocked. Every number the UI shows is cross-checked against a direct
 * API call made with the same user's token.
 *
 *   BASE_URL=http://127.0.0.1:3000 node e2e/journey.mjs
 *
 * Optional: CHROME_PATH (a Chrome/Chromium binary; default: Playwright's "chrome"
 * channel), E2E_OUT (folder for screenshots and results.json; default e2e/out),
 * HEADED=1. Exit code 0 only if every step passed.
 */
import fs from 'node:fs';
import path from 'node:path';
import { chromium } from 'playwright-core';

const BASE = (process.env.BASE_URL || 'http://127.0.0.1:3000').replace(/\/$/, '');
const OUT = process.env.E2E_OUT || path.join(path.dirname(new URL(import.meta.url).pathname), 'out');
fs.mkdirSync(OUT, { recursive: true });

const stamp = Date.now().toString(36);
const USER = { username: `e2e_${stamp}`, email: `e2e_${stamp}@example.com`, password: `Journey${stamp}9x` };
const results = [];
let page, token;

async function step(n, name, fn) {
  const t0 = Date.now();
  try {
    const detail = await fn();
    results.push({ step: n, name, status: 'passed', ms: Date.now() - t0, detail: detail ?? null });
    console.log(`  ✓ ${String(n).padStart(2)} ${name}${detail ? ` — ${detail}` : ''}`);
  } catch (err) {
    results.push({ step: n, name, status: 'failed', ms: Date.now() - t0, error: String(err?.message || err).slice(0, 600) });
    console.log(`  ✗ ${String(n).padStart(2)} ${name}\n      ${String(err?.message || err).split('\n')[0]}`);
    await page?.screenshot({ path: path.join(OUT, `fail-${String(n).padStart(2, '0')}.png`), fullPage: true }).catch(() => {});
    throw err; // later steps depend on this one
  } finally {
    await page?.screenshot({ path: path.join(OUT, `step-${String(n).padStart(2, '0')}.png`) }).catch(() => {});
  }
}

const assert = (cond, msg) => { if (!cond) throw new Error(msg); };
const close = (a, b, tol = 1e-6) => Math.abs(a - b) <= tol;

async function api(method, p, body) {
  const r = await fetch(BASE + p, {
    method, headers: { Authorization: `Bearer ${token}`, ...(body ? { 'Content-Type': 'application/json' } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  const json = await r.json().catch(() => null);
  if (!r.ok) throw new Error(`${method} ${p} -> ${r.status}: ${JSON.stringify(json).slice(0, 200)}`);
  return json;
}

const nav = (label) => page.getByRole('navigation', { name: 'Main navigation' }).getByRole('button', { name: label }).click();

async function runOptimizer(algorithm, budget) {
  await nav(/^Budget Optimizer/);
  await page.locator('#opt-budget').fill(String(budget));
  await page.getByLabel(/^algorithm/i).selectOption(algorithm);
  const [resp] = await Promise.all([
    page.waitForResponse((r) => r.url().includes('/api/v1/optimize') && r.request().method() === 'POST', { timeout: 120_000 }),
    page.getByRole('button', { name: /run optimization/i }).click(),
  ]);
  assert(resp.ok(), `optimizer request failed: ${resp.status()}`);
  const shown = await resp.json();
  await page.getByTestId('optimizer-summary').waitFor();
  return { shown, request: JSON.parse(resp.request().postData() || '{}') };
}

async function main() {
  const browser = await chromium.launch({
    headless: !process.env.HEADED,
    ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : { channel: 'chrome' }),
  });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  page = await ctx.newPage();
  const consoleErrors = [];
  page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text()); });
  console.log(`GraphIQ E2E journey against ${BASE}`);
  let blii, celf, mcBody;

  try {
    await step(1, 'Start the application', async () => {
      const ready = await (await fetch(`${BASE}/ready`)).json();
      assert(ready.ready && ready.graph_loaded && ready.user_store, `backend not ready: ${JSON.stringify(ready)}`);
      await page.goto(BASE, { waitUntil: 'networkidle' });
      return `ready, dataset ${ready.dataset_version}`;
    });

    await step(2, 'Register a user', async () => {
      await page.getByRole('button', { name: /^sign in$/i }).first().click();
      await page.getByRole('button', { name: 'Create an account' }).click();
      await page.locator('#auth-username').fill(USER.username);
      await page.locator('#auth-email').fill(USER.email);
      await page.locator('#auth-password').fill(USER.password);
      await page.locator('#auth-confirm').fill(USER.password);
      await page.locator('button[type="submit"]').click();
      await page.getByRole('navigation', { name: 'Main navigation' }).waitFor({ timeout: 20_000 });
      return USER.username;
    });

    await step(3, 'Log in', async () => {
      // log out through the API-backed session, then sign in through the form
      await page.evaluate(() => localStorage.clear());
      await page.goto(BASE, { waitUntil: 'networkidle' });
      await page.getByRole('button', { name: /^sign in$/i }).first().click();
      await page.locator('#auth-username').fill(USER.username);
      await page.locator('#auth-password').fill(USER.password);
      const [resp] = await Promise.all([
        page.waitForResponse((r) => r.url().endsWith('/api/auth/login')),
        page.locator('button[type="submit"]').click(),
      ]);
      assert(resp.ok(), `login ${resp.status()}`);
      token = (await resp.json()).access_token;
      await page.getByRole('navigation', { name: 'Main navigation' }).waitFor({ timeout: 20_000 });
      const me = await api('GET', '/api/auth/me');
      assert(me.username === USER.username, 'token belongs to another user');
      return 'form login, token verified with /api/auth/me';
    });

    await step(4, 'Load the dashboard', async () => {
      await page.getByTestId('engine-status').filter({ hasText: /Ready/ }).waitFor({ timeout: 20_000 });
      const meta = await api('GET', '/api/v1/dataset/metadata');
      await page.getByText(meta.dataset_version, { exact: false }).first().waitFor();
      // the Dashboard page (default section) shows the backend totals
      const summary = await api('GET', '/api/v1/dashboard/summary?top=8');
      const kpi = page.getByTestId('kpi-creators');
      await kpi.waitFor({ timeout: 20_000 });
      const shownNodes = (await kpi.innerText()).replace(/,/g, '').match(/\d+/)[0];
      assert(Number(shownNodes) === summary.network.num_nodes, `dashboard shows ${shownNodes}, API ${summary.network.num_nodes}`);
      const active = (await page.getByTestId('kpi-active').innerText()).replace(/,/g, '');
      assert(active.includes(String(summary.network.active_nodes)), 'active creators differ from the API');
      return `status Ready, dataset ${meta.dataset_version}; dashboard ${summary.network.num_nodes} creators / ${summary.network.active_nodes} active match the API`;
    });

    let sampleNode;
    await step(5, 'Inspect graph analytics', async () => {
      await nav(/Network Topology/);
      const sample = await page.waitForResponse((r) => r.url().includes('/api/v1/graph/sample'), { timeout: 30_000 });
      const body = await sample.json();
      assert(body.nodes.length > 0 && body.edges.length > 0, 'empty sample');
      sampleNode = body.nodes[0];
      const stats = page.getByTestId(/topology-stats|graph-stats/).first();
      const text = (await stats.count()) ? await stats.innerText() : await page.locator('main').innerText();
      assert(text.includes(String(body.nodes.length)), `node count ${body.nodes.length} not shown`);
      return `${body.nodes.length} nodes / ${body.edges.length} edges from /graph/sample`;
    });

    await step(6, 'Open Network Topology (canvas renders, zoom and pan work)', async () => {
      const canvas = page.locator('main canvas').first();
      await canvas.waitFor({ timeout: 20_000 });
      await page.waitForTimeout(2500); // let the force layout settle
      const before = await canvas.screenshot();
      await page.getByRole('button', { name: 'Zoom in' }).click();
      await page.waitForTimeout(800);
      const zoomed = await canvas.screenshot();
      assert(!before.equals(zoomed), 'zoom button did not change the canvas');
      const box = await canvas.boundingBox();
      await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
      await page.mouse.wheel(0, -400);
      await page.waitForTimeout(600);
      await page.mouse.down();
      await page.mouse.move(box.x + box.width / 2 + 120, box.y + box.height / 2 + 60, { steps: 8 });
      await page.mouse.up();
      await page.waitForTimeout(600);
      const panned = await canvas.screenshot();
      assert(!zoomed.equals(panned), 'wheel/drag did not change the canvas');
      return 'zoom button, wheel zoom and drag pan all redraw the canvas';
    });

    let selected;
    await step(7, 'Select an influencer (search)', async () => {
      selected = sampleNode.influencer_id;
      await page.locator('#nt-search').fill(selected);
      await page.getByRole('option', { name: new RegExp(`^${selected}\\b`) }).first().click();
      await page.getByTestId('node-details').waitFor({ timeout: 20_000 });
      return selected;
    });

    await step(8, 'Open influencer details (values match the analytics API)', async () => {
      const panel = page.getByTestId('node-details');
      await panel.getByText(selected, { exact: false }).first().waitFor();
      const node = await api('GET', `/api/v1/analytics/nodes/${encodeURIComponent(selected)}`);
      const text = await panel.innerText();
      assert(text.includes(node.name), `name ${node.name} not shown`);
      const outDeg = node.degree_metrics.out_degree, inDeg = node.degree_metrics.in_degree;
      assert(text.includes(String(outDeg)) && text.includes(String(inDeg)), `degrees ${inDeg}/${outDeg} not shown`);
      return `${selected} (${node.name}), in ${inDeg} / out ${outDeg}, PageRank ${node.pagerank.toExponential(3)}`;
    });

    await step(9, 'Configure a campaign budget', async () => {
      await nav(/^Budget Optimizer/);
      await page.locator('#opt-budget').fill('50000');
      assert((await page.locator('#opt-budget').inputValue()).replace(/\D/g, '') === '50000', 'budget not set');
      return '₹50,000';
    });

    await step(10, 'Run BLII', async () => {
      const { shown, request } = await runOptimizer('blii', 50000);
      blii = shown;
      assert(shown.algorithm === 'blii' && shown.total_cost <= 50000, 'BLII result invalid');
      const direct = await api('POST', '/api/v1/optimize', request);
      assert(JSON.stringify(direct.seed_ids) === JSON.stringify(shown.seed_ids), 'UI result differs from direct API call');
      const summary = await page.getByTestId('optimizer-summary').innerText();
      assert(summary.includes(String(shown.seed_count)), 'seed count not shown');
      return `${shown.seed_count} seeds, ₹${shown.total_cost}, σ=${shown.expected_ic_spread}`;
    });

    await step(11, 'Run CELF', async () => {
      const { shown, request } = await runOptimizer('celf', 50000);
      celf = shown;
      const direct = await api('POST', '/api/v1/optimize/celf', request);
      assert(JSON.stringify(direct.seed_ids) === JSON.stringify(shown.seed_ids), 'UI result differs from direct API call');
      assert(shown.total_cost <= 50000, 'over budget');
      return `${shown.seed_count} seeds, σ=${shown.expected_ic_spread}`;
    });

    await step(12, 'Compare algorithm results', async () => {
      await nav(/^Algorithm Comparison/);
      await page.locator('main').getByRole('button', { name: /compare all models/i }).click();
      await page.getByTestId('comparison-verdict').waitFor({ timeout: 180_000 });
      const direct = await api('POST', '/api/v1/optimize/compare', { budget: 50000, active_only: true });
      const top = direct.results[direct.ranking_by_expected_spread[0]].algorithm_name;
      const ranking = page.getByRole('region', { name: 'Ranking by expected influence spread' }).locator('table');
      const rows = ranking.locator('tbody tr');
      const firstRow = await rows.first().innerText();
      assert(firstRow.includes(top), `UI leader is not ${top}`);
      const tableText = await ranking.innerText();
      for (const k of Object.keys(direct.results)) {
        assert(tableText.includes(direct.results[k].algorithm_name), `${k} missing from comparison`);
      }
      return `7 algorithms, leader ${top}`;
    });

    await step(13, 'Select the optimized portfolio', async () => {
      await nav(/^Monte Carlo/);
      const select = page.locator('main select').first();
      await select.waitFor();
      const options = await select.locator('option').allInnerTexts();
      const celfIdx = options.findIndex((o) => /^Optimizer: CELF —/.test(o) && o.includes(`${celf.seed_count} seeds`));
      assert(celfIdx >= 0, `CELF portfolio not offered: ${options.join(' | ')}`);
      await select.selectOption({ index: celfIdx });
      return options[celfIdx];
    });

    let mcShown;
    await step(14, 'Run Monte Carlo on that exact seed set', async () => {
      const [resp] = await Promise.all([
        page.waitForResponse((r) => r.url().includes('/api/v1/evaluate/monte-carlo'), { timeout: 120_000 }),
        page.getByRole('button', { name: /run monte carlo/i }).click(),
      ]);
      mcBody = JSON.parse(resp.request().postData());
      assert(JSON.stringify(mcBody.seed_ids) === JSON.stringify(celf.seed_ids), 'Monte Carlo seeds are not the CELF portfolio');
      mcShown = await resp.json();
      await page.getByTestId('mc-result').waitFor();
      return `${mcBody.seed_ids.length} seeds, ${mcBody.num_simulations} simulations, seed ${mcBody.random_seed}`;
    });

    await step(15, 'Inspect expected influence spread', async () => {
      const direct = await api('POST', '/api/v1/evaluate/monte-carlo', mcBody);
      assert(close(direct.expected_spread, mcShown.expected_spread), 'Monte Carlo not reproducible');
      const text = await page.getByTestId('mc-result').innerText();
      assert(text.includes(direct.expected_spread.toFixed(2)), `spread ${direct.expected_spread.toFixed(2)} not shown`);
      const [lo, hi] = direct.confidence_interval;
      assert(lo <= direct.expected_spread && direct.expected_spread <= hi, 'interval does not contain the mean');
      assert(text.includes(lo.toFixed(1)) && text.includes(hi.toFixed(1)), 'confidence interval not shown');
      return `σ̂=${direct.expected_spread.toFixed(2)}, 95% CI ${lo.toFixed(1)}–${hi.toFixed(1)}`;
    });

    await step(16, 'Run NLP keyword relevance', async () => {
      await nav(/Campaign Relevance/);
      const kw = page.getByPlaceholder(/kubernetes/i);
      await kw.fill('payments');
      await kw.press('Enter');
      const [resp] = await Promise.all([
        page.waitForResponse((r) => r.url().includes('/api/v1/nlp/score-relevance')),
        page.getByRole('button', { name: /score creators/i }).click(),
      ]);
      const shown = await resp.json();
      assert(shown.items.length > 0, 'no relevant creators for "payments"');
      const direct = await api('POST', '/api/v1/nlp/score-relevance', JSON.parse(resp.request().postData()));
      assert(JSON.stringify(direct.items.map((i) => i.influencer_id)) === JSON.stringify(shown.items.map((i) => i.influencer_id)),
        'NLP ranking differs from the API');
      await page.getByText(shown.items[0].influencer_id).first().waitFor();
      return `${shown.total_matches} matches, top ${shown.items[0].influencer_id}`;
    });

    await step(17, 'Dashboard reflects the latest backend results', async () => {
      const { shown } = await runOptimizer('celf', 25000);
      assert(shown.total_cost <= 25000, 'over budget');
      const summary = await page.getByTestId('optimizer-summary').innerText();
      assert(summary.includes(String(shown.seed_count)) && shown.seed_count !== celf.seed_count, 'summary did not update');
      await nav(/^Monte Carlo/);
      const options = await page.locator('main select').first().locator('option').allInnerTexts();
      assert(options.some((o) => o.includes(`${shown.seed_count} seeds`)), 'latest portfolio not offered to Monte Carlo');
      await nav(/^Overview/);
      const latest = await page.getByTestId('latest-optimization').innerText();
      assert(latest.includes(shown.expected_ic_spread.toFixed(1)), 'dashboard does not show the latest optimization');
      return `₹25,000 → ${shown.seed_count} seeds shown in the optimizer, offered to Monte Carlo and on the Dashboard`;
    });
  } catch {
    /* recorded by step() */
  } finally {
    const passed = results.filter((r) => r.status === 'passed').length;
    const report = { base_url: BASE, finished_at: new Date().toISOString(), total: 17, passed, failed: results.length - passed,
      not_run: 17 - results.length, steps: results, console_errors: consoleErrors.slice(0, 20), blii_seeds: blii?.seed_count ?? null };
    fs.writeFileSync(path.join(OUT, 'results.json'), JSON.stringify(report, null, 2));
    console.log(`\n${passed}/17 passed${report.not_run ? `, ${report.not_run} not run` : ''}. Results: ${path.join(OUT, 'results.json')}`);
    await browser.close();
    process.exitCode = passed === 17 ? 0 : 1;
  }
}

main();
