// 攻撃と爆発の見た目を、時計を手で進めて撮る。
// 使い方: python3 -m http.server 8765 のあと  node tools/test/fx.js <ボス> <攻撃名:コマ-コマ,…> [phone] [出力先]
const { chromium } = require('playwright');
const [boss = 'borg', states = 'mortar', mode = '', out = '/tmp/gbfx'] = process.argv.slice(2);
require('fs').mkdirSync(out, { recursive: true });
(async () => {
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const phone = mode === 'phone';
  const ctx = await browser.newContext(phone ? { viewport: { width: 844, height: 390 }, hasTouch: true, isMobile: true } : { viewport: { width: 960, height: 540 } });
  const page = await ctx.newPage();
  const errs = [];
  page.on('console', (m) => { if (['error', 'warning'].includes(m.type())) errs.push(m.text().slice(0, 600)); });
  page.on('pageerror', (e) => errs.push('pageerror: ' + e.stack));
  // 描画のループを止め、呼ばれた分だけ進める
  await page.addInitScript(() => { window.__q = []; window.requestAnimationFrame = (f) => window.__q.push(f); });
  await page.goto(`http://localhost:8765/?test&boss=${boss}`);
  await page.waitForFunction(() => window.__G?.state === 'battle', null, { timeout: 60000, polling: 250 }).catch((e) => { console.log(errs.join('\n')); throw e; });
  await page.evaluate(() => {
    const G = window.__G;
    G.player.hp = G.player.maxHp = 1e6;
    const real = G.renderer.render.bind(G.renderer);
    let now = performance.now();
    window.__tick = (n, draw = true) => {
      for (let i = 0; i < n; i++) {
        G.renderer.render = draw && i === n - 1 ? real : () => {};
        now += 33.3;
        const q = window.__q; window.__q = [];
        for (const f of q) f(now);
      }
    };
    window.__tick(1);
    G.ui.screen('');
    window.__tick(75, false);
  });
  let n = 0;
  for (const st of states.split(',')) {
    const [name, frames = '20-30-40-50-60-70'] = st.split(':');
    await page.evaluate((s) => {
      const G = window.__G, b = G.boss;
      G.combat.clear(); G.fx.clear();
      // ボスから 38m の所に立たせて、撮るものを見やすくする
      const p = G.player.pos, o = b.root.position, d = p.clone().sub(o).setY(0).normalize();
      p.copy(o).addScaledVector(d, 38); p.y = 0; G.cam.snap?.(G.player, G.lock.point);
      if (s === 'break') b.breakPart(b.parts.find((p) => !p.isCore && !p.broken && p.listed));
      else if (s === 'die') b.die();
      else if (s === 'boom') {
        // 3種類の爆発を、自機とボスの間に横に並べる
        const p = G.player.pos, d = b.root.position.clone().sub(p).setY(0).normalize();
        ['fire', 'rock', 'plasma'].forEach((k, i) => {
          const q = p.clone().addScaledVector(d, 14).add({ x: d.z * (i - 1) * 17, y: 1, z: -d.x * (i - 1) * 17 });
          G.fx.explosion(q, 1, k, 0xff50c0);
        });
      }
      else b.setState(s);
    }, name);
    let at = 0;
    for (const f of frames.split('-').map(Number)) {
      const url = await page.evaluate((k) => { window.__tick(k); return window.__G.renderer.domElement.toDataURL('image/jpeg', 0.85); }, f - at);
      at = f;
      require('fs').writeFileSync(`${out}/${boss}-${name}-${String(f).padStart(3, '0')}.jpg`, Buffer.from(url.split(',')[1], 'base64'));
      n++;
    }
  }
  console.log(boss, n, 'shots', await page.evaluate(() => JSON.stringify({ calls: window.__G.renderer.info.render.calls, live: window.__G.fx.sprites.live.length })));
  if (errs.length) console.log('ERRORS:\n' + [...new Set(errs)].slice(0, 6).join('\n'));
  await browser.close();
})();
