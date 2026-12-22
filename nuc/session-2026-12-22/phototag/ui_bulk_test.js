// ui_bulk_test.js (2026-12-22): read-only check of the bulk buttons. Key + email come from env (never printed).
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ extraHTTPHeaders: { 'x-phototag-key': process.env.K, 'x-auth-email': process.env.E } });
  const p = await ctx.newPage(); const errs = [];
  p.on('pageerror', (e) => errs.push(e.message));
  await p.goto('http://100.64.0.13:8560/'); await p.waitForTimeout(1500);
  await p.click('button.view[data-view="unsure"]'); await p.waitForTimeout(2000);
  const n = await p.locator('.crop').count();
  await p.click('#b-all');
  console.log('unsure faces', n, 'yes visible', await p.isVisible('#b-yes'), 'sel', await p.textContent('#selcount'));
  await p.screenshot({ path: 'D:/scratchpad/nuc/session-2026-12-22/phototag/shots/unsure-bulk.png' });
  await p.click('button.view[data-view="names"]'); await p.waitForTimeout(1500);
  await p.locator('.card', { hasText: 'Casey' }).first().click(); await p.waitForTimeout(2500);
  await p.locator('.crop').first().click();
  console.log('name page button:', await p.textContent('#b-accept'), 'yes hidden', !(await p.isVisible('#b-yes')));
  await p.fill('#nameinput', 'Mom'); console.log('typed:', await p.textContent('#b-accept'));
  console.log('errors', errs.length ? errs : 0); await b.close();
})();
