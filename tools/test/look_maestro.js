// 横から・前から・ダウン・攻撃の姿をゲームの描画で撮る
const OUT = process.argv[2] || '/tmp/g';
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const p = await b.newPage({ viewport: { width: 560, height: 720 } }); const errs = [];
  p.on('console', m => { if (m.type() === 'error') errs.push(m.text()); }); p.on('pageerror', e => errs.push(e.message + e.stack));
  await p.goto('http://localhost:8765/?test&lowgfx&boss=maestro');
  await p.waitForFunction(() => window.__G && window.__G.boss && window.__G.state === 'battle', null, { timeout: 90000 });
  const out = await p.evaluate((names) => {
    window.requestAnimationFrame = () => 0;
    const G = window.__G, B = G.boss, res = {}; G.player.hp = G.player.maxHp = 1e6;
    const cam = G.camera; const c = G.renderer.domElement;
    const shot = (n, az, dist, dy) => {
      B.shieldMesh.visible = false; for (const q of B.pods) { q.pg.visible = false; q.link.visible = false; }
      for (const q of B.parts) { q.flash = 0; for (const m of q.meshes) if (m.userData.baseEmissive) m.material.emissive.copy(m.userData.baseEmissive); }
      B.root.updateMatrixWorld(true); const y = B.root.rotation.y + az; const o = B.root.position;
      cam.position.set(o.x + Math.sin(y) * dist, o.y + dy, o.z + Math.cos(y) * dist); cam.lookAt(o.x, o.y + 2, o.z); cam.updateMatrixWorld();
      (G.composer ? G.composer.render() : G.renderer.render(G.scene, cam)); res[n] = c.toDataURL('image/jpeg', .9);
    };
    const step = (k, st) => { for (let i = 0; i < k; i++) { if (st) B.state = st; B.stateT += 1 / 30; B.think(1 / 30); } };
    step(60, 'none'); shot('side', Math.PI / 2, 34, 1); shot('front', 0, 34, 1); shot('q', .7, 34, -4);
    step(40, 'summonx'); 
    B.stateData = { done: true, fired: 99, started: true, said: true }; for (let i = 0; i < 34; i++) { B.state = 'summon'; B.stateT = .5; B.think(1 / 30); } shot('conduct', .8, 34, 0); shot('conductS', Math.PI / 2, 34, 0);
    B.down = true; B.state = 'down'; step(150, 'down'); shot('down', .5, 34, 4); shot('downS', Math.PI / 2, 34, 2);
    return res;
  }, []);
  const fs = require('fs'); fs.mkdirSync(OUT, { recursive: true });
  for (const [k, v] of Object.entries(out)) fs.writeFileSync(`${OUT}/${k}.jpg`, Buffer.from(v.split(',')[1], 'base64'));
  console.log(Object.keys(out).join(), 'ERR', errs.slice(0, 5).join('\n')); await b.close();
})();
