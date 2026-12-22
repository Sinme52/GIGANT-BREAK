const { chromium } = require('playwright');
require('fs').mkdirSync('/tmp/gbtest', { recursive: true });
(async () => {
  const boss = process.argv[2] || 'borg';
  const secs = +(process.argv[3] || 90);
  const vw = process.argv[4] === 'phone' ? { width: 844, height: 390 } : { width: 640, height: 360 };
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const ctx = await browser.newContext({ viewport: vw, hasTouch: process.argv[4] === 'phone', isMobile: process.argv[4] === 'phone' });
  const page = await ctx.newPage();
  const errs = [];
  page.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  page.on('pageerror', e => errs.push('pageerror: ' + e.message + '\n' + e.stack));
  await page.goto(`http://localhost:8765/?test&lowgfx&boss=${boss}`);
  await page.waitForFunction(() => window.__G && window.__G.boss && window.__G.state === 'battle', null, { timeout: 90000 });
  await page.evaluate(() => {
    const G = window.__G;
    G.player.hp = G.player.maxHp = 1e6;
    G.log = []; G.modes = {}; G.locks = [];
    let last = '', lastLock = null, lastRadio = '';
    function bot() {
      requestAnimationFrame(bot);
      const b = G.boss; if (!b) return;
      if (b.state !== last) { G.log.push(G.stats.time.toFixed(1) + ' ' + b.state); last = b.state; }
      if (G.lock.target !== lastLock) { lastLock = G.lock.target; G.locks.push(G.stats.time.toFixed(1) + ' ' + (lastLock && lastLock.label)); }
      const r = G.ui.radioState; if (r && r.name.includes('カザマ') && r.text !== lastRadio) { lastRadio = r.text; G.locks.push('  司令: ' + r.text.slice(0, 30)); }
      G.modes[G.player.mode] = (G.modes[G.player.mode] || 0) + 1;
      // 近づきながら回る。ときどき離れる
      const t = G.stats.time % 12;
      G.input.stick.x = 0.7;
      G.input.stick.y = t < 9 ? 1 : -1;
    }
    bot();
  });
  const t0 = Date.now(); let shot = 0;
  while (Date.now() - t0 < secs * 1000) {
    await page.waitForTimeout(secs * 1000 / 6);
    const st = await page.evaluate(() => { const G = window.__G, b = G.boss; return { st: G.state, t: G.stats.time.toFixed(1), core: Math.round(b.coreHp), down: b.down, phase: b.phase, broken: b.parts.filter(p => p.broken).map(p => p.label).join(','), latched: !!G.player.latched, mode: G.player.mode }; });
    console.log(JSON.stringify(st));
    await page.screenshot({ path: `/tmp/gbtest/${boss}-${shot++}.jpg`, type: 'jpeg', quality: 70 });
    if (st.st !== 'battle') break;
  }
  console.log(await page.evaluate(() => JSON.stringify(window.__G.modes)));
  console.log(await page.evaluate(() => window.__G.locks.join('\n')));
  console.log(await page.evaluate(() => window.__G.log.join(' | ')));
  console.log('ERRORS:\n' + errs.slice(0, 8).join('\n'));
  await browser.close();
})();
