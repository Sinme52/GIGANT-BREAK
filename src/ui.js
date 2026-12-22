// 画面（タイトル・ボス選択・一時停止・結果）と戦闘中の HUD。DOM で描く。
const $ = (sel, root = document) => root.querySelector(sel);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

export class UI {
  constructor(root) {
    this.root = root;
    root.innerHTML = `
      <div id="hud" class="hidden">
        <div id="bossbar">
          <div class="bname"><span id="bossName"></span><span id="bossTitle"></span></div>
          <div class="bar big"><div id="bossHp" class="fill boss"></div></div>
          <div class="bar thin"><div id="bossStagger" class="fill stagger"></div></div>
          <div id="downTimer"></div>
        </div>
        <div id="parts"></div>
        <div id="pstat">
          <div class="row"><span class="lbl">AP</span><div class="bar"><div id="php" class="fill hp"></div></div><span id="phpNum" class="num"></span></div>
          <div class="row"><span class="lbl">EN</span><div class="bar"><div id="pen" class="fill en"></div></div></div>
          <div class="row"><span class="lbl">MSL</span><div class="bar"><div id="pmsl" class="fill msl"></div></div><span id="pmslTxt" class="num"></span></div>
        </div>
        <div id="cross"><div class="ch"></div><div id="hitmark"></div><div id="aimLabel"></div></div>
        <div id="prompt"></div>
        <div id="radio" class="hidden"><div id="radioName"></div><div id="radioText"></div></div>
        <div id="toast"></div>
        <div id="timer"></div>
        <div id="keys">A・D（←→）ロック先の周りを回る / W・S（↑↓）近づく・離れる / Shift か Space ブースト（移動なしで上へ） / 部位をクリック・Tab ロック変更 / Esc 一時停止 / M 音</div>
        <div id="touch">
          <div id="stickBase"><div id="stickKnob"></div></div>
          <button id="btnBoost" class="tbtn">ブースト</button>
        </div>
        <button id="btnPause" class="tbtn small">II</button>
      </div>
      <div id="vignette"></div>
      <div id="screen"></div>
    `;
    this.el = {
      hud: $('#hud', root), bossName: $('#bossName', root), bossTitle: $('#bossTitle', root), bossHp: $('#bossHp', root),
      bossStagger: $('#bossStagger', root), downTimer: $('#downTimer', root), parts: $('#parts', root),
      php: $('#php', root), phpNum: $('#phpNum', root), pen: $('#pen', root), pmsl: $('#pmsl', root), pmslTxt: $('#pmslTxt', root),
      cross: $('#cross', root), hitmark: $('#hitmark', root), aimLabel: $('#aimLabel', root), prompt: $('#prompt', root),
      radio: $('#radio', root), radioName: $('#radioName', root), radioText: $('#radioText', root), toast: $('#toast', root),
      timer: $('#timer', root), vignette: $('#vignette', root), screen: $('#screen', root),
      stickBase: $('#stickBase', root), stickKnob: $('#stickKnob', root), btnBoost: $('#btnBoost', root), btnPause: $('#btnPause', root),
    };
    // 画面のボタンは押した瞬間に反応させる（click だと遅れる）
    const tap = (el, fn) => el.addEventListener('pointerdown', (e) => { e.preventDefault(); e.stopPropagation(); fn(); });
    tap(this.el.btnBoost, () => this.onBoost?.());
    tap(this.el.btnPause, () => this.onPause?.());
    this.touchMode(matchMedia('(pointer: coarse)').matches);
    addEventListener('pointerdown', (e) => { if (e.pointerType === 'touch') this.touchMode(true); }, { capture: true });
    this.radioState = null;
    this.toastT = 0;
    this.hitT = 0;
    this.hurtT = 0;
  }

  showHud(v) { this.el.hud.classList.toggle('hidden', !v); }
  touchMode(on) { document.body.classList.toggle('touch', on); }
  // 仮想スティックの見た目
  stick(st) {
    const b = this.el.stickBase;
    b.classList.toggle('on', st.active);
    if (!st.active) return;
    b.style.left = `${st.x0}px`; b.style.top = `${st.y0}px`;
    this.el.stickKnob.style.transform = `translate(${st.x * 48}px, ${-st.y * 48}px)`;
  }

  setupBoss(boss, info) {
    this.el.bossName.textContent = info.name;
    this.el.bossTitle.textContent = info.title;
    this.el.bossName.style.color = info.color;
    this.el.parts.innerHTML = '';
    this.partRows = [];
    for (const p of boss.parts) {
      if (!p.listed || p.isCore) continue;
      const row = document.createElement('div');
      row.className = 'part';
      row.innerHTML = `<span class="pl">${esc(p.label)}</span><div class="bar mini"><div class="fill part"></div></div>`;
      row.addEventListener('pointerdown', (e) => { e.preventDefault(); e.stopPropagation(); this.onPickPart?.(p); });
      this.el.parts.appendChild(row);
      this.partRows.push({ p, row, fill: row.querySelector('.fill') });
    }
  }

  radio(name, text, color) {
    this.radioState = { name, text, color, shown: 0, hold: Math.max(3, text.length * 0.09) };
    this.el.radio.classList.remove('hidden');
    this.el.radioName.textContent = name;
    this.el.radioName.style.color = color;
    this.el.radioText.textContent = '';
  }
  radioBusy() { return !!this.radioState; }

  toast(text, dur = 1.8) {
    this.el.toast.textContent = text;
    this.el.toast.classList.remove('show');
    void this.el.toast.offsetWidth;
    this.el.toast.classList.add('show');
    this.toastT = dur;
  }
  hitmarker(weak) {
    this.hitT = 0.12;
    this.el.hitmark.className = weak ? 'weak' : 'good';
  }
  hurtFlash() { this.hurtT = 0.35; }

  update(dt, G) {
    const b = G.boss, p = G.player;
    if (b) {
      this.el.bossHp.style.width = `${Math.max(0, b.coreHp / b.maxCoreHp) * 100}%`;
      this.el.bossStagger.style.width = `${b.down ? 100 : Math.min(1, b.stagger / b.staggerMax) * 100}%`;
      this.el.bossStagger.classList.toggle('downed', b.down);
      this.el.downTimer.textContent = b.down ? `ダウン中 ${b.downT.toFixed(1)}` : '';
      for (const r of this.partRows) {
        r.fill.style.width = `${Math.max(0, r.p.hp / r.p.maxHp) * 100}%`;
        r.row.classList.toggle('broken', r.p.broken);
        r.row.classList.toggle('locked', G.lock.target === r.p);
      }
    }
    this.el.php.style.width = `${p.hp / p.maxHp * 100}%`;
    this.el.php.classList.toggle('low', p.hp < 30);
    this.el.phpNum.textContent = Math.ceil(p.hp);
    this.el.pen.style.width = `${p.en}%`;
    const mslReady = p.missileCd <= 0;
    this.el.pmsl.style.width = `${(1 - p.missileCd / 6.5) * 100}%`;
    this.el.pmslTxt.textContent = mslReady ? 'READY' : p.missileCd.toFixed(1);

    // ロック先の印と、距離で決まる攻撃の種類
    const at = G.lock.target;
    let label = '', cls = '';
    if (at && b) {
      const mode = { blade: 'ブレード', ranged: '射撃', far: '射程外', none: '' }[p.mode] ?? '';
      if (at.isCore) { label = `${at.label}（弱点）`; cls = 'weak'; }
      else if (at.armor <= 0.25) { label = `${at.label}（効きが悪い）`; cls = 'bad'; }
      else { label = at.label; cls = 'ok'; }
      if (p.mode === 'far') cls += ' far';
      if (mode && !p.latched) label += ` ・ ${mode}`;
      const v = G.lock.point.clone().project(G.camera);
      const onScreen = v.z < 1 && Math.abs(v.x) < 1.1 && Math.abs(v.y) < 1.1;
      const x = Math.min(Math.max((v.x * 0.5 + 0.5) * innerWidth, 30), innerWidth - 30);
      const y = Math.min(Math.max((-v.y * 0.5 + 0.5) * innerHeight, 30), innerHeight - 30);
      this.el.cross.style.left = `${x}px`;
      this.el.cross.style.top = `${y}px`;
      this.el.cross.style.visibility = onScreen ? 'visible' : 'hidden';
    }
    this.el.aimLabel.textContent = label;
    this.el.aimLabel.className = cls;
    this.el.cross.className = cls + ' mode-' + (p.mode ?? 'none');
    this.hitT -= dt;
    this.el.hitmark.style.opacity = this.hitT > 0 ? 1 : 0;

    // 取りつき・ダウン時の案内
    let prompt = '';
    if (p.latched) prompt = 'ブレードで突き刺し中（ブーストで離れる）';
    else if (b?.down && !b.dead && G.lock.target === b.core) prompt = '弱点に近づけば取りつく';
    else if (b?.down && !b.dead) prompt = '弱点をタップしてロック';
    else if (p.mode === 'far') prompt = '遠すぎる。近づけ';
    this.el.prompt.textContent = prompt;
    this.el.prompt.classList.toggle('hot', !!G.latchable || !!p.latched);

    // 無線
    const r = this.radioState;
    if (r) {
      r.shown += dt * 38;
      const n = Math.min(r.text.length, Math.floor(r.shown));
      this.el.radioText.textContent = r.text.slice(0, n);
      if (n >= r.text.length) {
        r.hold -= dt;
        if (r.hold <= 0) { this.radioState = null; this.el.radio.classList.add('hidden'); }
      }
    }
    this.toastT -= dt;
    if (this.toastT <= 0) this.el.toast.classList.remove('show');
    this.hurtT = Math.max(0, this.hurtT - dt);
    const low = p.hp < 30 && !p.dead ? 0.25 + Math.sin(G.realTime * 6) * 0.1 : 0;
    this.el.vignette.style.opacity = Math.max(this.hurtT * 2.2, low);
    const t = G.stats.time;
    this.el.timer.textContent = `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`;
  }

  // ---- 画面 ----
  screen(html, layout = '') {
    this.el.screen.innerHTML = html;
    this.el.screen.className = layout;
    this.el.screen.classList.toggle('hidden', !html);
  }

  title(onStart, onGallery) {
    this.screen(`
      <div class="panel title">
        <h1 class="logo"><img src="art/title-logo.webp" width="1200" height="589" alt="GIGANT BREAK"></h1>
        <div class="sub">巨機討伐 ― 試作版</div>
        <p class="lead">砂漠に現れる巨大ロボを、一体ずつ狩る。<br>部位を壊して崩し、倒れたら弱点に取りついて止めを刺せ。</p>
        <button id="btnStart" class="btn primary">出撃</button>
        <button id="btnGallery" class="btn">図鑑</button>
        <div class="controls">
          <div><b>左右</b> ロック先の周りを回る</div><div><b>上下</b> 近づく・離れる</div>
          <div><b>近い</b> 自動でブレード</div><div><b>離れている</b> 自動で射撃</div>
          <div><b>ブースト</b> 移動中はその向きへダッシュ</div><div><b>止まってブースト</b> 上へ飛ぶ（空中でも左右へ）</div><div><b>部位をタップ</b> ロック先を変える</div>
        </div>
        <div class="note">スマホは左半分をなぞって移動、右下の「ブースト」。PC は WASD／矢印、Shift か Space でブースト、クリックか Tab でロック変更。司令官の指示でもロック先が変わります。音が出ます。</div>
      </div>`, 'left');
    $('#btnStart', this.root).addEventListener('click', onStart);
    $('#btnGallery', this.root).addEventListener('click', onGallery);
  }

  select(infos, best, onHover, onPick, onBack) {
    const cards = infos.map((i) => `
      <button class="card" data-id="${i.id}" style="--c:${i.color}">
        <div class="cname">${esc(i.name)}</div>
        <div class="ctitle">${esc(i.title)}</div>
        <div class="stars">${'★'.repeat(i.stars)}${'☆'.repeat(3 - i.stars)}</div>
        <p>${esc(i.blurb)}</p>
        <p class="pers">性格: ${esc(i.personality)}</p>
        <div class="best">${best[i.id] ? `最速 ${fmt(best[i.id].time)}　ランク ${best[i.id].rank}` : '未討伐'}</div>
      </button>`).join('');
    this.screen(`
      <div class="panel select">
        <h2>標的を選ぶ</h2>
        <div class="cards">${cards}</div>
        <button id="btnBack" class="btn">戻る</button>
      </div>`, 'bottom');
    this.root.querySelectorAll('.card').forEach((c) => {
      c.addEventListener('mouseenter', () => onHover(c.dataset.id));
      c.addEventListener('focus', () => onHover(c.dataset.id));
      c.addEventListener('click', () => onPick(c.dataset.id));
    });
    $('#btnBack', this.root).addEventListener('click', onBack);
  }

  briefing(info) {
    this.screen(`
      <div class="brief">
        <div class="bt" style="color:${info.color}">${esc(info.name)}</div>
        <div class="bs">${esc(info.title)}</div>
        <div class="bh">${esc(info.hint)}</div>
      </div>`, 'passive');
  }

  pause(onResume, onQuit) {
    this.screen(`
      <div class="panel pause">
        <h2>一時停止</h2>
        <button id="btnResume" class="btn primary">再開</button>
        <button id="btnQuit" class="btn">作戦中止</button>

      </div>`);
    $('#btnResume', this.root).addEventListener('click', onResume);
    $('#btnQuit', this.root).addEventListener('click', onQuit);
  }

  result(win, info, s, rank, isBest, onRetry, onSelect) {
    this.screen(`
      <div class="panel result ${win ? 'win' : 'lose'}">
        <h2>${win ? '討伐完了' : '作戦失敗'}</h2>
        <div class="rname" style="color:${info.color}">${esc(info.name)}</div>
        ${win ? `<div class="rank r${rank}">${rank}</div>${isBest ? '<div class="newbest">自己ベスト更新</div>' : ''}` : ''}
        <table>
          <tr><td>時間</td><td>${fmt(s.time)}</td></tr>
          <tr><td>壊した部位</td><td>${s.partsBroken}</td></tr>
          <tr><td>取りついた回数</td><td>${s.latches}</td></tr>
          <tr><td>与えたダメージ</td><td>${Math.round(s.damageDealt)}</td></tr>
          <tr><td>受けたダメージ</td><td>${Math.round(s.damageTaken)}</td></tr>
          ${s.drones ? `<tr><td>落としたドローン</td><td>${s.drones}</td></tr>` : ''}
        </table>
        <button id="btnRetry" class="btn primary">もう一度</button>
        <button id="btnSel" class="btn">ボス選択へ</button>
      </div>`);
    $('#btnRetry', this.root).addEventListener('click', onRetry);
    $('#btnSel', this.root).addEventListener('click', onSelect);
  }
}

export function fmt(t) {
  return `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}.${String(Math.floor((t % 1) * 10))}`;
}
