const { chromium } = require('playwright');
(async () => {
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const page = await (await browser.newContext({ viewport: { width: 960, height: 540 } })).newPage();
  const errs = [];
  page.on('pageerror', e => errs.push('pageerror: ' + e.message));
  page.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  await page.goto(`http://localhost:8766/?test&boss=${process.argv[2] || 'dredge'}`);
  await page.waitForFunction(() => window.__G && window.__G.boss && window.__G.state === 'battle', null, { timeout: 120000 });
  await page.waitForTimeout(3000);
  await page.screenshot({ path: '/tmp/drt/art.jpg', type: 'jpeg', quality: 70 });
  console.log('meshes', await page.evaluate(() => { let n = 0; window.__G.boss.root.traverse(o => { if (o.isMesh) n++; }); return n; }));
  console.log('ERRORS:\n' + errs.slice(0, 8).join('\n'));
  await browser.close();
})();
