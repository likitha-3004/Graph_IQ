#!/usr/bin/env node
/**
 * Frontend initial-load timing (Phase 10). For each BASE_URL given, opens the
 * landing page in a fresh browser context (empty cache) RUNS times and records
 * navigation timing and first contentful paint; then, with a valid token in
 * localStorage, the time from navigation through clicking "Launch Studio" until the
 * dashboard shows "Ready" (session check, dashboard bundle, live status call).
 *
 *   CHROME_PATH=... TOKEN_KEY=graphiq_token node e2e/load-timing.mjs http://127.0.0.1:3000 [more URLs]
 */
import { chromium } from 'playwright-core';

const RUNS = Number(process.env.RUNS || 5);
const urls = process.argv.slice(2);
const median = (a) => { const s = [...a].sort((x, y) => x - y); return s[Math.floor(s.length / 2)]; };

async function token(base) {
  const u = `load_${Date.now().toString(36)}${Math.floor(Math.random() * 1e4)}`;
  const pw = 'LoadTiming2026Secure';
  await fetch(`${base}/api/auth/register`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username: u, email: `${u}@example.com`, password: pw }) });
  const r = await fetch(`${base}/api/auth/login`, { method: 'POST', body: new URLSearchParams({ username: u, password: pw }) });
  return (await r.json()).access_token;
}

const browser = await chromium.launch({ ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : { channel: 'chrome' }) });
const out = {};
for (const base of urls) {
  const rows = [];
  for (let i = 0; i < RUNS; i++) {
    const ctx = await browser.newContext();
    const page = await ctx.newPage();
    await page.goto(base, { waitUntil: 'load' });
    await page.waitForTimeout(300); // let the paint entries land
    const t = await page.evaluate(() => {
      const n = performance.getEntriesByType('navigation')[0];
      const fcp = performance.getEntriesByName('first-contentful-paint')[0];
      const js = performance.getEntriesByType('resource').filter((r) => r.name.endsWith('.js'));
      return { ttfb: n.responseStart, dcl: n.domContentLoadedEventEnd, load: n.loadEventEnd, fcp: fcp ? fcp.startTime : null,
        js_files: js.length, js_bytes: js.reduce((s, r) => s + (r.encodedBodySize || 0), 0) };
    });
    const tok = await token(base);
    await page.evaluate(([k, v]) => localStorage.setItem(k, v), [process.env.TOKEN_KEY || 'graphiq_token', tok]);
    const t0 = Date.now();
    await Promise.all([
      page.waitForResponse((r) => r.url().endsWith('/api/auth/me')),             // stored token verified
      page.goto(base, { waitUntil: 'commit' }),
    ]);
    await page.getByRole('button', { name: /launch studio/i }).first().click();   // landing -> dashboard, as a user does
    await page.getByTestId('engine-status').filter({ hasText: /Ready/ }).waitFor({ timeout: 30_000 });
    t.dashboard_ready = Date.now() - t0;
    rows.push(t);
    await ctx.close();
  }
  out[base] = Object.fromEntries(Object.keys(rows[0]).map((k) => [k, median(rows.map((r) => r[k]))]));
  console.log(base, JSON.stringify(out[base]));
}
await browser.close();
console.log(JSON.stringify(out));
