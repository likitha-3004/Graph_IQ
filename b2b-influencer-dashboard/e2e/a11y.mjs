/**
 * Responsive and accessibility checks against a running stack (UI audit):
 * mobile layout at 390 px, reduced motion, keyboard focus, accessible names.
 *   BASE_URL=http://127.0.0.1:3000 CHROME_PATH=<chrome> node e2e/a11y.mjs
 */
import { chromium } from 'playwright-core';
const BASE = (process.env.BASE_URL || 'http://127.0.0.1:3000').replace(/\/$/, '');
const OUT = process.env.E2E_OUT || '/tmp/graphiq-a11y';
import('fs').then((fs) => fs.mkdirSync(OUT, { recursive: true }));
const stamp = Date.now().toString(36);
const U = { u: `a11y_${stamp}`, p: `Accessible${stamp}9z`, e: `a11y_${stamp}@example.com` };
const out = [];
const ok = (name, pass, detail = '') => { out.push({ name, pass, detail }); console.log(`${pass ? '✓' : '✗'} ${name}${detail ? ' — ' + detail : ''}`); };
const browser = await chromium.launch({ ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : { channel: 'chrome' }) });
const SECTIONS = ['Overview', 'Network Topology', 'Influencer Explorer', 'Network Analytics', 'Community Detection', 'Influence Propagation', 'Campaign Relevance',
  'Budget Optimizer', 'Algorithm Comparison', 'Monte Carlo Simulation', 'Campaigns', 'Reports', 'Settings'];

async function signUp(page) {
  await page.goto(BASE, { waitUntil: 'networkidle' });
  await page.getByRole('button', { name: /launch studio/i }).first().click();
  await page.getByRole('button', { name: 'Create an account' }).click();
  await page.locator('#auth-username').fill(U.u + page.viewportSize().width);
  await page.locator('#auth-email').fill(`${page.viewportSize().width}${U.e}`);
  await page.locator('#auth-password').fill(U.p);
  await page.locator('#auth-confirm').fill(U.p);
  await page.locator('button[type="submit"]').click();
}

// ── mobile ──
{
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, reducedMotion: 'reduce' });
  const page = await ctx.newPage();
  const errors = [];
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  await page.goto(BASE, { waitUntil: 'networkidle' });
  const landOverflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  ok('mobile landing has no horizontal overflow', landOverflow <= 1, `${landOverflow}px`);
  await page.screenshot({ path: `${OUT}/m-landing.png` });
  await signUp(page);
  const menu = page.getByRole('button', { name: 'Open navigation' });
  await menu.waitFor({ timeout: 20000 });
  const mh = await menu.evaluate((b) => b.getBoundingClientRect().height);
  await menu.click();
  const mnav = page.getByRole('navigation', { name: 'Mobile navigation' });
  const labels = await mnav.getByRole('button').allInnerTexts();
  ok('mobile navigation lists every section', JSON.stringify(labels) === JSON.stringify(SECTIONS), labels.join(' | '));
  const heights = await mnav.getByRole('button').evaluateAll((bs) => bs.map((b) => b.getBoundingClientRect().height));
  ok('mobile nav targets ≥ 32px tall', heights.every((h) => h >= 32) && mh >= 32, `min ${Math.min(...heights, mh).toFixed(0)}px`);
  await page.getByRole('button', { name: 'Close navigation' }).click();
  for (const s of SECTIONS) {
    await page.getByRole('button', { name: 'Open navigation' }).click();
    await page.getByRole('navigation', { name: 'Mobile navigation' }).getByRole('button', { name: s, exact: true }).click();
    await page.waitForTimeout(s === 'Network Topology' ? 3500 : 1800);
    const over = await page.evaluate(() => Math.max(document.documentElement.scrollWidth, window.innerWidth) - 390);
    ok(`mobile ${s}: no page-level horizontal overflow`, over <= 1, `${over}px`);
    await page.screenshot({ path: `${OUT}/m-${s.replace(/ /g, '_')}.png`, fullPage: false });
  }
  const running = await page.evaluate(() => document.getAnimations().filter((a) => a.playState === 'running' && Number(a.effect?.getTiming().duration) > 1).length);
  ok('reduced motion: no long-running CSS animations', running === 0, `${running} running`);
  ok('mobile: no console errors', errors.length === 0, errors.slice(0, 3).join(' / '));
  await ctx.close();
}

// ── desktop keyboard ──
{
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  await signUp(page);
  await page.getByRole('navigation', { name: 'Main navigation' }).waitFor({ timeout: 20000 });
  await page.getByTestId('kpi-creators').waitFor({ timeout: 20000 });
  for (const s of SECTIONS) {
    await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('button', { name: new RegExp('^' + s) }).click();
    await page.waitForTimeout(1500);
    await page.screenshot({ path: `${OUT}/d-${s.replace(/ /g, '_')}.png` });
  }
  // keyboard: Tab through the shell; every focused control shows an outline
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('button', { name: /^Overview/ }).click();
  await page.mouse.click(1000, 500);
  let missing = [], seen = 0;
  await page.keyboard.press('Tab');
  for (let i = 0; i < 25; i++) {
    const info = await page.evaluate(() => {
      const el = document.activeElement; if (!el || el === document.body) return null;
      const cs = getComputedStyle(el);
      return { tag: el.tagName, name: el.getAttribute('aria-label') || el.textContent.trim().slice(0, 30), outline: cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) > 0 };
    });
    if (info) { seen++; if (!info.outline) missing.push(info.name); }
    await page.keyboard.press('Tab');
  }
  ok('keyboard focus is visible on every tabbed control (first 25)', missing.length === 0 && seen > 10, missing.length ? missing.join(', ') : `${seen} controls`);
  // keyboard-only navigation: Enter on a nav item opens it
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('button', { name: /Community Detection/ }).focus();
  await page.keyboard.press('Enter');
  await page.getByTestId('community-overview').waitFor({ timeout: 10000 });
  ok('Enter on a focused nav item opens the section', true);
  // every button (on every section) has an accessible name once decorative icons are excluded
  const unnamedAll = [];
  for (const sec of SECTIONS) {
    await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('button', { name: new RegExp('^' + sec) }).click();
    await page.waitForTimeout(1200);
    const u = await page.evaluate(() => [...document.querySelectorAll('button')].filter((b) => {
      if (b.getAttribute('aria-label') || b.getAttribute('aria-labelledby') || b.getAttribute('title')) return false;
      const clone = b.cloneNode(true); clone.querySelectorAll('[aria-hidden="true"]').forEach((x) => x.remove());
      return !clone.textContent.trim();
    }).map((b) => b.outerHTML.slice(0, 120)));
    unnamedAll.push(...u.map((x) => `${sec}: ${x}`));
  }
  ok('every button has an accessible name (all sections)', unnamedAll.length === 0, unnamedAll.slice(0, 3).join(' | ') || 'all named');
  // dialog: Esc closes, focus returns
  await ctx.close();
}
await browser.close();
const failed = out.filter((r) => !r.pass);
console.log(`\n${out.length - failed.length}/${out.length} passed`);
import('fs').then((fs) => fs.writeFileSync(`${OUT}/results.json`, JSON.stringify(out, null, 2)));
process.exitCode = failed.length ? 1 : 0;
