#!/usr/bin/env node
/**
 * GraphIQ final walkthrough: the 14 steps of the Phase 10 delivery spec plus the UI-audit save/delete flow, in a
 * real browser against a running backend and production frontend, nothing
 * mocked. Every number checked on screen is compared with a direct API call
 * made with the same user's token, so the screen is proven to show backend
 * computations, not placeholders.
 *
 *   BASE_URL=http://127.0.0.1:3000 CHROME_PATH=<chrome> node e2e/walkthrough.mjs
 * Output: e2e/out/walkthrough/ (screenshots, results.json). Exit 0 only if all 15 pass.
 */
import fs from 'node:fs';
import path from 'node:path';
import { chromium } from 'playwright-core';

const BASE = (process.env.BASE_URL || 'http://127.0.0.1:3000').replace(/\/$/, '');
const OUT = process.env.E2E_OUT || path.join(path.dirname(new URL(import.meta.url).pathname), 'out', 'walkthrough');
fs.mkdirSync(OUT, { recursive: true });
const stamp = Date.now().toString(36);
const A = { username: `walk_a_${stamp}`, email: `walk_a_${stamp}@example.com`, password: `Walkthrough${stamp}7q` };
const B = { username: `walk_b_${stamp}`, email: `walk_b_${stamp}@example.com`, password: `Separate${stamp}8r` };
const results = [];
let page, browser;

const assert = (c, m) => { if (!c) throw new Error(m); };
async function step(n, name, fn) {
  const t0 = Date.now();
  try {
    const detail = await fn();
    results.push({ step: n, name, status: 'passed', ms: Date.now() - t0, detail: detail ?? null });
    console.log(`  ✓ ${String(n).padStart(2)} ${name}${detail ? ` — ${detail}` : ''}`);
  } catch (e) {
    results.push({ step: n, name, status: 'failed', ms: Date.now() - t0, error: String(e?.message || e).slice(0, 600) });
    console.log(`  ✗ ${String(n).padStart(2)} ${name}\n      ${String(e?.message || e).split('\n')[0]}`);
    await page?.screenshot({ path: path.join(OUT, `fail-${String(n).padStart(2, '0')}.png`), fullPage: true }).catch(() => {});
    throw e;
  } finally {
    await page?.screenshot({ path: path.join(OUT, `step-${String(n).padStart(2, '0')}.png`) }).catch(() => {});
  }
}
async function api(token, method, p, body) {
  const r = await fetch(BASE + p, { method, headers: { Authorization: `Bearer ${token}`, ...(body ? { 'Content-Type': 'application/json' } : {}) },
    body: body ? JSON.stringify(body) : undefined });
  const j = await r.json().catch(() => null);
  return { status: r.status, body: j };
}
const nav = (label) => page.getByRole('navigation', { name: 'Main navigation' }).getByRole('button', { name: label }).click();
const fmt = (n) => Number(n).toLocaleString('en-IN');

async function signUp(u) {
  await page.goto(BASE, { waitUntil: 'networkidle' });
  await page.getByRole('button', { name: /^sign in$/i }).first().click();
  await page.getByRole('button', { name: 'Create an account' }).click();
  await page.locator('#auth-username').fill(u.username);
  await page.locator('#auth-email').fill(u.email);
  await page.locator('#auth-password').fill(u.password);
  await page.locator('#auth-confirm').fill(u.password);
  await page.locator('button[type="submit"]').click();
  await page.getByRole('navigation', { name: 'Main navigation' }).waitFor({ timeout: 20000 });
}
async function signIn(u) {
  await page.goto(BASE, { waitUntil: 'networkidle' });
  await page.getByRole('button', { name: /^sign in$/i }).first().click();
  await page.locator('#auth-username').fill(u.username);
  await page.locator('#auth-password').fill(u.password);
  const [resp] = await Promise.all([page.waitForResponse((r) => r.url().endsWith('/api/auth/login')), page.locator('button[type="submit"]').click()]);
  assert(resp.ok(), `login ${resp.status()}`);
  await page.getByRole('navigation', { name: 'Main navigation' }).waitFor({ timeout: 20000 });
  return (await resp.json()).access_token;
}

async function main() {
  browser = await chromium.launch({ ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : { channel: 'chrome' }) });
  let ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  page = await ctx.newPage();
  const consoleErrors = [];
  page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text()); });
  console.log(`GraphIQ final walkthrough against ${BASE}`);
  let tokA, cid, stats, portfolio;

  try {
    await step(1, 'User registration and login', async () => {
      await signUp(A);
      await page.evaluate(() => localStorage.clear());
      tokA = await signIn(A);
      const me = await api(tokA, 'GET', '/api/auth/me');
      assert(me.body.username === A.username, 'token belongs to someone else');
      return `${A.username} registered, signed out, signed in`;
    });

    await step(2, 'Dashboard loading', async () => {
      await page.getByTestId('engine-status').filter({ hasText: /Ready/ }).waitFor({ timeout: 20000 });
      const ready = await (await fetch(`${BASE}/ready`)).json();
      assert(ready.ready, 'backend not ready');
      return `status Ready; dataset ${ready.dataset_version}; metrics ${ready.graph_metrics}`;
    });

    await step(3, 'Graph statistics', async () => {
      await nav(/^Overview/);
      stats = (await api(tokA, 'GET', '/api/v1/graph/stats')).body;
      const summary = (await api(tokA, 'GET', '/api/v1/dashboard/summary?top=8')).body;
      const panel = page.getByTestId('graph-stats');
      await panel.getByText(fmt(stats.num_nodes), { exact: true }).waitFor();
      const text = await panel.innerText();
      assert(text.includes(fmt(stats.num_edges)), `edges ${stats.num_edges} not shown`);
      assert(text.includes(fmt(summary.network.active_nodes)), 'active creators not shown');
      assert(text.includes(`${(stats.reciprocity * 100).toFixed(1)}%`), 'reciprocity not shown');
      const top = await page.getByTestId('top-influencers').locator('tbody tr').first().innerText();
      assert(top.includes(summary.top_influencers[0].influencer_id), 'top influencer differs from the API');
      return `${fmt(stats.num_nodes)} creators (${fmt(summary.network.active_nodes)} active), ${fmt(stats.num_edges)} edges, reciprocity ${(stats.reciprocity * 100).toFixed(1)}%`;
    });

    await step(4, 'Influencer rankings', async () => {
      await nav(/Influencer Explorer/);
      const rows = page.getByTestId('rankings-table').locator('tbody tr');
      await rows.first().waitFor();
      const r1 = (await api(tokA, 'GET', '/api/v1/analytics/rankings?rank_by=influence_score&page_size=25')).body;
      assert((await rows.first().innerText()).includes(r1.items[0].influencer_id), 'first row differs from API');
      await page.getByLabel('Rank by').selectOption('pagerank');
      const r2 = (await api(tokA, 'GET', '/api/v1/analytics/rankings?rank_by=pagerank&page_size=25')).body;
      await rows.first().filter({ hasText: r2.items[0].influencer_id }).waitFor({ timeout: 15000 });
      await page.getByRole('button', { name: /^Degree c/ }).click();
      const r3 = (await api(tokA, 'GET', '/api/v1/analytics/rankings?rank_by=degree_centrality&page_size=25')).body;
      await rows.first().filter({ hasText: r3.items[0].influencer_id }).waitFor({ timeout: 15000 });
      const q = r1.items[3].influencer_id;
      await page.getByLabel('Search creators by ID or name').fill(q);
      const r4 = (await api(tokA, 'GET', `/api/v1/analytics/rankings?rank_by=degree_centrality&page_size=25&search=${q}`)).body;
      await rows.first().filter({ hasText: r4.items[0].influencer_id }).waitFor({ timeout: 15000 });
      assert((await rows.count()) === r4.items.length, `search shows ${await rows.count()} rows, API ${r4.items.length}`);
      return `influence #1 ${r1.items[0].influencer_id}; PageRank #1 ${r2.items[0].influencer_id}; degree #1 ${r3.items[0].influencer_id}; search “${q}” → ${r4.total}`;
    });

    await step(5, 'Network topology', async () => {
      const [resp] = await Promise.all([
        page.waitForResponse((r) => r.url().includes('/api/v1/graph/sample'), { timeout: 30000 }),
        nav(/Network Topology/),
      ]);
      const body = await resp.json();
      await page.locator('main canvas').first().waitFor({ timeout: 20000 });
      assert((await page.locator('main').innerText()).includes(String(body.nodes.length)), 'node count not shown');
      return `${body.nodes.length} nodes / ${body.edges.length} directed edges drawn from /graph/sample`;
    });

    await step(6, 'Community detection', async () => {
      await nav(/Community Detection/);
      const cm = (await api(tokA, 'GET', '/api/v1/analytics/communities?page_size=200')).body;
      const overview = page.getByTestId('community-overview');
      await overview.getByText(cm.modularity.toFixed(4), { exact: true }).waitFor();
      assert((await overview.innerText()).includes(String(cm.count)), 'community count not shown');
      const target = cm.items[2].community_id;
      await page.getByRole('button', { name: `Open community ${target}`, exact: true }).click();
      const members = (await api(tokA, 'GET', `/api/v1/analytics/rankings?rank_by=influence_score&page_size=20&active_only=false&community_id=${target}`)).body;
      const detail = page.getByTestId('community-detail');
      await detail.getByText(`Community #${target}`).waitFor();
      await detail.getByTestId('community-members').locator('tbody tr').first().filter({ hasText: members.items[0].influencer_id }).waitFor({ timeout: 15000 });
      return `${cm.count} Louvain communities, modularity ${cm.modularity.toFixed(4)}; community ${target}: ${members.total} members, top ${members.items[0].influencer_id}`;
    });

    await step(7, 'Campaign creation', async () => {
      await nav(/^Campaigns/);
      await page.locator('#camp-name').fill('UPI checkout launch');
      await page.locator('#camp-desc').fill('Payments creators for a UPI checkout launch');
      await page.locator('#camp-budget').fill('30000');
      await page.locator('#camp-industry').selectOption('FinTech');
      await page.locator('#camp-keywords').fill('payments, upi');
      const [resp] = await Promise.all([page.waitForResponse((r) => r.url().endsWith('/api/v1/campaigns') && r.request().method() === 'POST'),
        page.getByRole('button', { name: /create campaign/i }).click()]);
      assert(resp.status() === 201, `create ${resp.status()}`);
      cid = (await resp.json()).campaign_id;
      await page.getByTestId('campaign-panel').getByRole('heading', { name: 'UPI checkout launch' }).waitFor();
      const stored = (await api(tokA, 'GET', `/api/v1/campaigns/${cid}`)).body;
      assert(stored.config.industry_filter === 'FinTech' && stored.config.keywords.join() === 'payments,upi', 'settings not stored');
      return `campaign ${cid.slice(0, 8)} stored with FinTech filter and keywords`;
    });

    await step(8, 'Budget configuration', async () => {
      await page.getByLabel('New budget').fill('40000');
      await Promise.all([page.waitForResponse((r) => r.url().endsWith(`/api/v1/campaigns/${cid}`) && r.request().method() === 'PATCH'),
        page.getByRole('button', { name: 'Save budget' }).click()]);
      await page.getByTestId('campaign-config').getByText('₹40,000').first().waitFor({ timeout: 10000 });
      const stored = (await api(tokA, 'GET', `/api/v1/campaigns/${cid}`)).body;
      assert(stored.budget === 40000, `budget ${stored.budget}`);
      return 'budget saved as ₹40,000';
    });

    await step(9, 'Influencer optimization', async () => {
      await page.getByLabel('Campaign algorithm').selectOption('celf');
      const [resp] = await Promise.all([page.waitForResponse((r) => r.url().endsWith(`/campaigns/${cid}/optimize`), { timeout: 120000 }),
        page.getByRole('button', { name: /Optimize \(CELF\)/ }).click()]);
      const run = await resp.json();
      const direct = (await api(tokA, 'POST', '/api/v1/optimize/celf', { budget: 40000, industry_filter: 'FinTech' })).body;
      assert(JSON.stringify(run.optimization.seed_ids) === JSON.stringify(direct.seed_ids), 'campaign result differs from a direct optimisation');
      assert(run.optimization.total_cost <= 40000, 'over budget');
      portfolio = direct.seed_ids;
      await page.getByTestId('campaign-portfolio').getByText(portfolio[0], { exact: true }).waitFor({ timeout: 15000 });
      return `${direct.seed_count} creators, ₹${direct.total_cost} of ₹40,000, σ=${direct.expected_ic_spread}`;
    });

    await step(10, 'Algorithm comparison', async () => {
      const [resp] = await Promise.all([page.waitForResponse((r) => r.url().endsWith(`/campaigns/${cid}/compare/jobs`)),
        page.getByRole('button', { name: /Compare all/ }).click()]);
      const job = await resp.json();
      await page.getByTestId('campaign-job').filter({ hasText: /completed/ }).waitFor({ timeout: 180000 });
      const st = (await api(tokA, 'GET', `/api/v1/jobs/${job.job_id}`)).body;
      assert(st.status === 'completed' && Object.keys(st.result.results).length === 7, 'comparison incomplete');
      const leader = st.result.ranking_by_expected_spread[0];
      await page.getByTestId('campaign-runs').getByText(new RegExp(`leader: ${st.result.results[leader].algorithm_name.replace(/[+()]/g, '\\$&')}`)).waitFor({ timeout: 15000 });
      return `7 algorithms in ${st.duration_s}s; leader ${st.result.results[leader].algorithm_name}`;
    });

    await step(11, 'Monte Carlo evaluation', async () => {
      const [resp] = await Promise.all([page.waitForResponse((r) => r.url().endsWith(`/campaigns/${cid}/simulate`), { timeout: 120000 }),
        page.getByRole('button', { name: /Simulate portfolio/ }).click()]);
      const run = await resp.json();
      assert(JSON.stringify(run.run.seed_ids) === JSON.stringify(portfolio), 'simulation did not use the selected portfolio');
      const direct = (await api(tokA, 'POST', '/api/v1/evaluate/monte-carlo', { seed_ids: portfolio, num_simulations: 500, random_seed: 2026 })).body;
      assert(direct.expected_spread === run.simulation.expected_spread, 'simulation differs from direct Monte Carlo');
      await page.getByTestId('campaign-runs').getByText(direct.expected_spread.toFixed(2)).first().waitFor({ timeout: 15000 });
      const [lo, hi] = direct.confidence_interval;
      return `σ̂=${direct.expected_spread.toFixed(2)}, 95% CI ${lo.toFixed(1)}–${hi.toFixed(1)} on the selected portfolio`;
    });

    await step(12, 'NLP relevance scoring', async () => {
      const [resp] = await Promise.all([page.waitForResponse((r) => r.url().endsWith(`/campaigns/${cid}/relevance`)),
        page.getByRole('button', { name: /Score relevance/ }).click()]);
      const run = await resp.json();
      const direct = (await api(tokA, 'POST', '/api/v1/nlp/score-relevance', {
        campaign_name: 'UPI checkout launch', campaign_description: 'Payments creators for a UPI checkout launch',
        keywords: ['payments', 'upi'], industries: ['FinTech'], top_n: 20 })).body;
      assert(run.relevance.total_matches === direct.total_matches, 'relevance differs from direct scoring');
      await page.getByTestId('campaign-runs').getByText(`${direct.total_matches} matches`).waitFor({ timeout: 15000 });
      return `${direct.total_matches} matching creators; top ${direct.items[0]?.influencer_id}`;
    });

    await step(13, 'Campaign result persistence', async () => {
      await ctx.close();
      ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } });   // fresh browser: nothing cached locally
      page = await ctx.newPage();
      await signIn(A);
      await nav(/^Campaigns/);
      const rows = page.getByTestId('campaign-runs').locator('tbody tr');
      await rows.first().waitFor({ timeout: 15000 });
      const kinds = await rows.evaluateAll((trs) => trs.map((tr) => tr.children[1].textContent.trim()));
      assert(['optimization', 'comparison', 'simulation', 'relevance'].every((k) => kinds.includes(k)), `history: ${kinds}`);
      const det = (await api(tokA, 'GET', `/api/v1/campaigns/${cid}`)).body;
      assert(JSON.stringify(det.portfolio.map((p) => p.influencer_id)) === JSON.stringify(portfolio), 'portfolio not persisted');
      return `after a new sign-in in a fresh browser: ${kinds.length} runs (${[...new Set(kinds)].join(', ')}) and the portfolio`;
    });

    await step(14, 'User-specific result retrieval', async () => {
      await ctx.close();
      ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
      page = await ctx.newPage();
      await signUp(B);
      const tokB = await page.evaluate(() => localStorage.getItem('graphiq_token'));
      await nav(/^Campaigns/);
      await page.getByText('No campaigns yet').waitFor({ timeout: 15000 });
      assert(!(await page.locator('main').innerText()).includes('UPI checkout launch'), "another user's campaign is visible");
      const list = await api(tokB, 'GET', '/api/v1/campaigns');
      const get = await api(tokB, 'GET', `/api/v1/campaigns/${cid}`);
      const runs = await api(tokB, 'GET', `/api/v1/campaigns/${cid}/runs`);
      const opt = await api(tokB, 'POST', `/api/v1/campaigns/${cid}/optimize`, {});
      assert(list.body.count === 0 && get.status === 404 && runs.status === 404 && opt.status === 404, 'isolation broken');
      const still = (await api(tokA, 'GET', `/api/v1/campaigns/${cid}/runs`)).body;
      return `${B.username} sees 0 campaigns; A's campaign, runs and optimize all 404 for B; A still has ${still.count} runs`;
    });

    await step(15, 'Save an optimizer result as a campaign, then delete it with confirmation', async () => {
      const tokB = await page.evaluate(() => localStorage.getItem('graphiq_token'));
      await nav(/^Budget Optimizer/);
      await page.locator('#opt-budget').fill('20000');
      const [optResp] = await Promise.all([page.waitForResponse((r) => r.url().includes('/api/v1/optimize/') && r.request().method() === 'POST', { timeout: 60000 }),
        page.getByRole('button', { name: /run optimization/i }).click()]);
      const shown = await optResp.json();
      await page.getByTestId('optimizer-summary').waitFor();
      await page.getByRole('button', { name: /save as campaign/i }).click();
      const dialog = page.getByRole('dialog', { name: 'Save as campaign' });
      await dialog.getByRole('button', { name: 'Save campaign' }).click();
      await dialog.getByText('Enter a campaign name.').waitFor();
      await dialog.getByLabel('Name').fill('B portfolio');
      await Promise.all([page.waitForResponse((r) => r.url().includes('/optimize') && r.url().includes('/campaigns/'), { timeout: 60000 }),
        dialog.getByRole('button', { name: 'Save campaign' }).click()]);
      await page.getByTestId('save-campaign-done').waitFor();
      await page.getByTestId('toasts').getByText(/saved with/).waitFor();
      const list = (await api(tokB, 'GET', '/api/v1/campaigns')).body;
      assert(list.count === 1 && list.items[0].name === 'B portfolio', 'campaign not saved');
      const det = (await api(tokB, 'GET', `/api/v1/campaigns/${list.items[0].campaign_id}`)).body;
      assert(JSON.stringify(det.portfolio.map((p) => p.influencer_id).sort()) === JSON.stringify([...shown.seed_ids].sort()), 'stored portfolio differs from the optimizer result');
      await page.getByRole('dialog').getByRole('button', { name: 'Open Campaigns' }).click();
      await page.getByTestId('campaign-panel').getByRole('heading', { name: 'B portfolio' }).waitFor();
      await page.getByRole('button', { name: 'Delete', exact: true }).click();
      await page.keyboard.press('Escape');
      assert((await api(tokB, 'GET', '/api/v1/campaigns')).body.count === 1, 'Escape deleted the campaign');
      await page.getByRole('button', { name: 'Delete', exact: true }).click();
      await Promise.all([page.waitForResponse((r) => r.request().method() === 'DELETE'),
        page.getByRole('dialog', { name: 'Delete campaign?' }).getByRole('button', { name: 'Delete campaign' }).click()]);
      await page.getByText('No campaigns yet').waitFor({ timeout: 15000 });
      assert((await api(tokB, 'GET', '/api/v1/campaigns')).body.count === 0, 'campaign not deleted');
      return `${shown.seed_count}-creator ${shown.algorithm_name} portfolio saved (persisted seeds match), Escape kept it, confirmed delete removed it`;
    });
  } catch {
    /* recorded */
  } finally {
    const passed = results.filter((r) => r.status === 'passed').length;
    fs.writeFileSync(path.join(OUT, 'results.json'), JSON.stringify({ base_url: BASE, finished_at: new Date().toISOString(),
      total: 15, passed, failed: results.length - passed, not_run: 15 - results.length, steps: results, console_errors: consoleErrors.slice(0, 20) }, null, 2));
    console.log(`\n${passed}/15 passed. Results: ${path.join(OUT, 'results.json')}`);
    await browser.close();
    process.exitCode = passed === 15 ? 0 : 1;
  }
}
main();
