const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch();
  for (const [name, w, h] of [['desktop', 1280, 1500], ['phone', 390, 1900]]) {
    const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
    await p.goto('file:///D:/scratchpad/nuc/session-2026-12-16/garden-theme/garden-mockup.html');
    await p.waitForTimeout(2500);
    await p.screenshot({ path: `garden-${name}.png`, fullPage: true });
  }
  await b.close();
})();
