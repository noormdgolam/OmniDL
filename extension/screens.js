// Both Screens - runs in every frame. A video goes fullscreen (the site's own button) -> the window is stretched over
// all screens and the picture is fitted. Fullscreen ends -> everything is put back. Nothing is read, saved or sent.
'use strict';
(() => {
  const F = globalThis.BothFit, MODES = ['smart', 'zoom', 'stretch', 'original'];
  const DEF = { enabled: true, span: 'all', mode: 'smart', maxCut: 20, centre: 8, bezel: 0, pan: 0, bars: true,
    subSize: 40, subPos: 8, bar: true, barHide: 2.5, fitKey: 'Alt+S', screenKey: 'Alt+B', never: [] };
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const send = m => new Promise(done => { try { chrome.runtime.sendMessage(m, r => done(chrome.runtime.lastError ? {} : r || {})); } catch { done({}); } });
  let s = null, gen = 0, starting = false, set = { ...DEF };   // s = the running session, set = the user's options
  chrome.storage.local.get({ screens: {} }, v => { set = { ...DEF, ...v.screens }; });
  chrome.storage.onChanged.addListener(c => {
    if (!c.screens) return;
    set = { ...DEF, ...c.screens.newValue };
    if (s && !set.enabled) { gen++; stop(); return; }
    fit(); pillText();
  });
  const save = () => chrome.storage.local.set({ screens: set });

  // ---------- find the video ----------
  function* deep(root) {
    const inside = e => { try { return e.shadowRoot || (e instanceof HTMLElement && e.localName.includes('-') && chrome.dom.openOrClosedShadowRoot(e)) || null; } catch { return null; } };
    const own = inside(root); if (own) yield* deep(own);
    yield root;
    for (const e of root.querySelectorAll('*')) { yield e; const sh = inside(e); if (sh) yield* deep(sh); }
  }
  function look(root) {
    let best = null, area = 0, frames = false;
    for (const e of deep(root)) {
      if (e.localName === 'iframe' || e.localName === 'frame') frames = true;
      if (e.localName !== 'video' || !e.videoWidth) continue;
      const r = e.getBoundingClientRect(), a = r.width * r.height;
      if (a > area) { best = e; area = a; }
    }
    return { video: best, frames, area };
  }
  const allowed = () => set.enabled && !F.blocked(F.siteOf(location), set.never);

  async function onFullscreen() {
    const el = document.fullscreenElement, my = ++gen;
    stop();
    if (!el) return void send({ t: 'end' });
    if (!allowed()) return;
    const t0 = Date.now(), seeks = [300, 1000, 2000, 4000];
    while (my === gen && Date.now() - t0 < 6000) {
      const f = look(el);
      if (f.video) return start(f.video);
      if (f.frames && Date.now() - t0 >= seeks[0]) { seeks.shift(); send({ t: 'seek' }); }   // the video is in a frame inside: ask the frames
      await sleep(100);
    }
  }
  document.addEventListener('fullscreenchange', onFullscreen, true);

  chrome.runtime.onMessage.addListener(m => {
    if (m.t === 'end' && !document.fullscreenElement) { gen++; stop(); }
    if (m.t === 'key') press(m.which);
    if (m.t === 'seek' && !s && allowed() && innerWidth >= screen.width * 0.8 && innerHeight >= screen.height * 0.8) {
      const f = look(document.documentElement);
      if (f.video && f.area >= innerWidth * innerHeight * 0.4) start(f.video);
    }
  });

  // ---------- session ----------
  async function start(video) {
    if (s || starting) return;
    starting = true;
    const my = gen;
    let span = {};
    for (let i = 0; i < 3 && my === gen && !span.ok; i++) {   // a busy PC can answer late: ask again while still fullscreen
      if (i) await sleep(700);
      span = await send({ t: 'both' });
      if (span.error === 'off') break;
    }
    starting = false;
    if (!span.ok && my === gen) document.documentElement.dataset.bothScreens = JSON.stringify({ error: span.error || 'no answer' });   // for tests only
    if (!span.ok || my !== gen || s) return;
    s = { v: null, span, two: true, last: Date.now(), off: [], old: {}, sx: 1, sy: 1, dx: 0, dy: 0, bar: 0, seen: [] };
    const on = (t, type, f, o) => { t.addEventListener(type, f, o); s.off.push(() => t.removeEventListener(type, f, o)); };
    on(window, 'resize', () => { fit(); keepBoth(); });
    on(window, 'focus', keepBoth);
    on(window, 'mousemove', pillShow, { capture: true, passive: true });
    const tick = setInterval(() => { fit(); keepBoth(); }, 400), look4bars = setInterval(findBars, 1500);
    s.off.push(() => { clearInterval(tick); clearInterval(look4bars); });
    use(video);
  }

  function use(v) {   // also when a site swaps its video element (next episode, ad -> film)
    clean();
    s.v = v; s.bar = 0; s.seen = []; s.noCanvas = false;
    s.ro?.disconnect(); s.ro = new ResizeObserver(fit); s.ro.observe(v);
    for (const t of ['loadedmetadata', 'resize']) v.addEventListener(t, fit);
    fit();
  }

  function clean() {
    if (!s?.v) return;
    s.ro?.disconnect();
    for (const t of ['loadedmetadata', 'resize']) s.v.removeEventListener(t, fit);
    canvasOff(); unstyle();
  }

  function stop() {
    delete document.documentElement.dataset.bothScreens;
    if (!s) return;
    clean(); pillOff();
    for (const f of s.off) f();
    s = null;
  }

  // Chrome pulls the window back to one screen after Alt+Tab; put it over both again, only while the user is in it.
  function keepBoth() {
    const lost = () => s && s.two && document.hasFocus() && innerWidth * devicePixelRatio < s.span.w * 0.9;   // span.w is in screen pixels
    if (!lost() || Date.now() - s.last < 2000) return;
    s.last = Date.now();
    setTimeout(() => { if (lost()) { s.again = (s.again || 0) + 1; send({ t: 'both' }); } }, 350);
  }

  // ---------- fit the picture ----------
  function style(props) {
    const v = s.v;
    for (const [p, val] of Object.entries(props)) {
      if (!(p in s.old)) s.old[p] = [v.style.getPropertyValue(p), v.style.getPropertyPriority(p)];
      if (v.style.getPropertyValue(p) !== val) v.style.setProperty(p, val, 'important');
    }
  }
  function unstyle(keep = []) {
    for (const p of Object.keys(s.old)) {
      if (keep.includes(p)) continue;
      const [val, pri] = s.old[p];
      if (val) s.v.style.setProperty(p, val, pri); else s.v.style.removeProperty(p);
      delete s.old[p];
    }
    if (!keep.includes('scale')) { s.sx = s.sy = 1; s.dx = s.dy = 0; }
    if (s.v.getAttribute('style') === '') s.v.removeAttribute('style');
  }

  // Seams between screens in CSS px, and the bezel width to skip at each (only while spread over the screens).
  function seams(W) {
    const k = 1 / devicePixelRatio;   // the helper counts screen pixels
    if (!s.two || !set.bezel || W < s.span.w * k * 0.9 || !Array.isArray(s.span.cuts)) return { cuts: [], gap: 0 };
    return { cuts: s.span.cuts.slice(0, 3).map(c => c * k), gap: Math.max(0, +set.bezel) * k };
  }

  function fit() {
    if (!s) return;
    if (!s.v.isConnected || !s.v.videoWidth) {
      const v = look(document.fullscreenElement || document.documentElement).video;
      if (v && v !== s.v) use(v);
      return;
    }
    const v = s.v, W = innerWidth, H = innerHeight, real = 1 - (set.bars ? 2 * s.bar : 0), mode = set.mode;
    const opt = { maxCut: +set.maxCut, centre: +set.centre }, aspect = v.videoWidth / (v.videoHeight * real), pan = Math.max(-1, Math.min(1, (+set.pan || 0) / 100));
    let p = F.plan(mode, W, H, aspect, opt), way = 'B';
    const sm = seams(W), wide = !p.none && p.tw >= W - 1 && mode !== 'original';
    if (v.matches(':fullscreen')) way = 'A';
    else if (p.k > 1.001 || (sm.gap && wide)) way = v.mediaKeys || s.noCanvas ? 'D' : 'C';

    if (way === 'C' && sm.gap) p = F.plan(mode, W + sm.gap * sm.cuts.length, H, aspect, opt);   // the picture also covers the hidden strips
    if (way === 'A') {          // the video itself is fullscreen: crop inside it, its own controls stay where they are
      canvasOff();
      const cut = p.none ? (1 - real) / 2 : (1 - real / (wide ? p.trim : 1)) / 2;
      const view = cut > 0.0005 ? `inset(${(cut * (1 + pan) * 100).toFixed(3)}% 0px ${(cut * (1 - pan) * 100).toFixed(3)}%)` : 'none';
      style({ 'object-view-box': view, 'object-fit': (mode === 'smart' || mode === 'stretch') && !p.none ? 'fill' : 'contain' });
    } else if (way === 'C' && canvasOn(p, real, pan, sm)) {
      unstyle();
    } else if (p.none && !s.bar) {
      canvasOff(); unstyle();
    } else {
      if (way === 'C') way = 'D';
      canvasOff();
      unstyle(['scale', 'translate', 'transition']);
      const cy = H / 2 - pan * Math.max(0, p.th - H) / 2;
      for (let pass = 0; pass < 2; pass++) {   // measure, move, measure again: works whatever layout the player uses
        const r = v.getBoundingClientRect(), pic = F.picture(v.offsetWidth, v.offsetHeight, v.videoWidth, v.videoHeight, getComputedStyle(v).objectFit);
        if (!r.width || !v.offsetWidth) break;
        s.dx += W / 2 - (r.left + r.width / 2); s.dy += cy - (r.top + r.height / 2);
        s.sx = p.tw / (pic.w * (r.width / s.sx / v.offsetWidth)); s.sy = p.th / real / (pic.h * (r.height / s.sy / v.offsetHeight));
        if (pass === 0 && !s.old.scale && Math.abs(s.sx - 1) < 0.01 && Math.abs(s.sy - 1) < 0.01 && Math.abs(s.dx) < 2 && Math.abs(s.dy) < 2) { unstyle(); break; }
        style({ transition: 'none', scale: `${s.sx.toFixed(4)} ${s.sy.toFixed(4)}`, translate: `${s.dx.toFixed(1)}px ${s.dy.toFixed(1)}px` });
      }
    }
    const note = JSON.stringify({ way, mode, W, H, k: +p.k.toFixed(2), bar: +s.bar.toFixed(3), gap: way === 'C' ? Math.round(sm.gap) : 0, again: s.again || 0 });
    if (document.documentElement.dataset.bothScreens !== note) document.documentElement.dataset.bothScreens = note;
  }

  // Films with black bars baked in: look at a tiny copy of a few frames, cut the bars. Nothing leaves this page or is kept.
  function findBars() {
    if (!s || !set.bars || s.noCanvas || s.v.paused || s.v.mediaKeys || s.v.readyState < 2 || s.seen.length > 40) return;
    const c = s.tiny ||= new OffscreenCanvas(16, 180), g = c.getContext('2d', { willReadFrequently: true });
    let d;
    try { g.drawImage(s.v, 0, 0, 16, 180); d = g.getImageData(0, 0, 16, 180).data; } catch { s.tiny = null; s.seen = Array(41); return; }
    const rows = [];
    for (let y = 0; y < 180; y++) { let m = 0; for (let x = 0; x < 16; x++) { const i = (y * 16 + x) * 4; m = Math.max(m, d[i] * 0.3 + d[i + 1] * 0.6 + d[i + 2] * 0.1); } rows.push(m); }
    const b = F.bars(rows);
    if (b === null) return;
    s.seen.push(b);
    const bar = s.seen.length < 3 ? 0 : Math.min(...s.seen);
    if (Math.abs(bar - s.bar) > 0.004) { s.bar = bar; fit(); }
  }

  // ---------- picture drawn by the graphics card: middle keeps its shape, sides widen, bezels skipped ----------
  const VS = 'attribute vec2 a;varying vec2 p;void main(){p=a;gl_Position=vec4(a,0.,1.);}';
  const FS = 'precision highp float;varying vec2 p;uniform sampler2D t;uniform float k,v,o,W,g;uniform vec3 c;' +
    'void main(){float xo=(p.x*.5+.5)*W;vec3 on=step(0.,c);vec3 past=step(c,vec3(xo))*on;' +
    'float q=(xo+g*(past.x+past.y+past.z))/(W+g*(on.x+on.y+on.z))*2.-1.;float x=q*(k+(1.-k)*abs(q));' +
    'gl_FragColor=texture2D(t,vec2(x*.5+.5,.5-p.y*.5*v+o));}';
  function canvasOn(p, real, pan, sm) {
    const c = s.c || canvasMake();
    if (!c) return false;
    const vy = Math.min(1, real / p.trim), d = devicePixelRatio;   // draw at full screen resolution, not CSS pixels
    c.k = p.k; c.vy = vy; c.o = pan * (1 - vy) / 2; c.gap = sm.gap * d; c.cuts = [0, 1, 2].map(i => i < sm.cuts.length ? sm.cuts[i] * d : -1);
    const W = innerWidth, H = innerHeight, st = c.el.style, bw = Math.round(W * d), bh = Math.round(H * d);
    if (c.el.width !== bw || c.el.height !== bh) { c.el.width = bw; c.el.height = bh; }
    if (st.width !== W + 'px' || st.height !== H + 'px') { st.width = W + 'px'; st.height = H + 'px'; }
    if (c.el.previousSibling !== s.v) s.v.after(c.el, c.cc);
    const r = c.el.getBoundingClientRect();
    if (Math.abs(r.left) > 0.5 || Math.abs(r.top) > 0.5) { c.x -= r.left; c.y -= r.top; st.left = c.cc.style.left = c.x + 'px'; st.top = c.y + 'px'; }
    const cs = c.cc.style;
    cs.width = W + 'px'; cs.top = c.y + H * (1 - Math.max(0, Math.min(60, +set.subPos)) / 100) + 'px'; cs.fontSize = Math.max(12, Math.min(120, +set.subSize)) + 'px';
    return c.draw();
  }
  function canvasMake() {
    const v = s.v, el = document.createElement('canvas'), gl = el.getContext('webgl', { alpha: false, antialias: false, depth: false, powerPreference: 'high-performance' });
    if (!gl) { s.noCanvas = true; return null; }
    const z = getComputedStyle(v).zIndex;
    el.style.cssText = `all:initial;position:absolute;left:0;top:0;pointer-events:none;display:block;z-index:${z}`;
    const cc = document.createElement('div');
    cc.style.cssText = `all:initial;position:absolute;left:0;transform:translateY(-100%);pointer-events:none;text-align:center;white-space:pre-line;color:#fff;font:600 40px/1.3 "Segoe UI",sans-serif;text-shadow:0 0 4px #000,0 0 4px #000,2px 2px 3px #000;z-index:${z}`;
    const prog = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, FS]]) { const sh = gl.createShader(type); gl.shaderSource(sh, src); gl.compileShader(sh); gl.attachShader(prog, sh); }
    gl.bindAttribLocation(prog, 0, 'a'); gl.linkProgram(prog); gl.useProgram(prog);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
    for (const [a, b] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, a, b);
    const u = n => gl.getUniformLocation(prog, n), U = { k: u('k'), v: u('v'), o: u('o'), W: u('W'), g: u('g'), c: u('c') };
    const c = s.c = { el, cc, gl, x: 0, y: 0, k: 1, vy: 1, o: 0, gap: 0, cuts: [-1, -1, -1], text: '', n: 0, bad: 0, base: null };
    const fail = () => { s && (s.noCanvas = true); canvasOff(); return false; };
    c.draw = () => {
      if (s?.c !== c) return false;
      if (v.readyState < 2) return true;
      try {
        gl.viewport(0, 0, el.width, el.height);
        gl.uniform1f(U.k, c.k); gl.uniform1f(U.v, c.vy); gl.uniform1f(U.o, c.o); gl.uniform1f(U.W, el.width); gl.uniform1f(U.g, c.gap); gl.uniform3fv(U.c, c.cuts);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, v);   // throws when the site forbids reading its picture
      } catch { return fail(); }
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      subtitles();
      return true;
    };
    const subtitles = () => {   // the browser's own subtitles sit under our picture: show them again on top
      let t = '';
      for (const tr of v.textTracks) if (tr.mode === 'showing') for (const q of tr.activeCues || []) t += (q.getCueAsHTML ? q.getCueAsHTML().textContent : q.text || '') + '\n';
      if (t !== c.text) c.cc.textContent = c.text = t;
    };
    const loop = (now, meta) => {
      if (s?.c !== c || !c.draw()) return;
      c.n++;
      c.base ||= { at: now, n: c.n, f: meta.presentedFrames };
      if (now - c.base.at > 5000) {   // this PC cannot keep up with this video -> plain stretch, which costs nothing
        const shown = meta.presentedFrames - c.base.f;
        c.bad = shown > 50 && (c.n - c.base.n) / shown < 0.7 ? c.bad + 1 : 0;
        c.base = null;
        if (c.bad >= 2) { fail(); return fit(); }
      }
      v.requestVideoFrameCallback(loop);
    };
    c.lost = () => { fail(); fit(); };
    el.addEventListener('webglcontextlost', c.lost);
    v.addEventListener('seeked', c.draw);
    v.after(el, cc);
    v.requestVideoFrameCallback(loop);
    return c;
  }
  function canvasOff() {
    const c = s?.c;
    if (!c) return;
    s.c = null;
    s.v.removeEventListener('seeked', c.draw);
    c.el.removeEventListener('webglcontextlost', c.lost);
    c.gl.getExtension('WEBGL_lose_context')?.loseContext();
    c.el.remove(); c.cc.remove();
  }

  // ---------- small bar at the top + keys ----------
  let pill = null;
  const NAMES = { smart: 'Smart', zoom: 'Zoom', stretch: 'Stretch', original: 'Original', options: '⚙' };
  function pillMake() {
    const host = document.createElement('div');
    host.popover = 'manual';   // top layer: sits above whatever is fullscreen
    const bar = document.createElement('div');
    bar.style.cssText = 'all:initial;display:flex;gap:4px;padding:5px;border-radius:12px;background:rgba(18,20,24,.88);font:600 14px "Segoe UI",sans-serif;box-shadow:0 2px 14px rgba(0,0,0,.5)';
    const buttons = {};
    for (const b of [...MODES, 'screens', 'options']) {
      const e = buttons[b] = document.createElement('div');
      e.addEventListener('click', () => b === 'screens' ? press('screens') : b === 'options' ? send({ t: 'options' }) : setMode(b));
      bar.append(e);
    }
    host.attachShadow({ mode: 'closed' }).append(bar);
    for (const t of ['pointerdown', 'pointerup', 'mousedown', 'mouseup', 'click', 'dblclick']) host.addEventListener(t, e => e.stopPropagation());   // the player must not pause
    document.documentElement.append(host);
    pill = { host, buttons, timer: 0 };
  }
  function pillText() {
    if (!pill || !s) return;
    for (const [b, e] of Object.entries(pill.buttons)) {
      const on = b === set.mode;
      e.textContent = b === 'screens' ? (s.two ? '1 screen' : 'All screens') : NAMES[b];
      e.title = b === 'options' ? 'Options' : '';
      e.style.cssText = `all:initial;cursor:pointer;padding:7px 14px;border-radius:8px;font:inherit;color:${on ? '#111' : '#fff'};background:${on ? '#fdc62a' : 'rgba(255,255,255,.1)'}`;
    }
  }
  function pillShow(e) {
    if (!s || !set.bar) return;
    if (pill && e && e.screenX === pill.sx && e.screenY === pill.sy) return;   // a real move only
    if (!pill) pillMake();
    pill.sx = e?.screenX; pill.sy = e?.screenY;
    pillText();
    const h = pill.host, cuts = s.span.cuts || [];
    const mid = s.two && cuts.length && innerWidth > screen.width * 1.2 ? cuts[0] / devicePixelRatio / 2 : innerWidth / 2;   // middle of the first screen
    h.style.cssText = `all:initial;position:fixed;inset:auto;top:14px;left:${mid}px;transform:translateX(-50%);display:block;z-index:2147483647`;
    try { if (!h.matches(':popover-open')) h.showPopover(); } catch { }
    clearTimeout(pill.timer);
    pill.timer = setTimeout(pillHide, Math.max(1, +set.barHide || 2.5) * 1000);
  }
  function pillHide() { if (!pill) return; pill.host.style.display = 'none'; try { pill.host.hidePopover(); } catch { } }
  function pillOff() { if (!pill) return; clearTimeout(pill.timer); pill.host.remove(); pill = null; }

  function setMode(m) { set = { ...set, mode: m }; save(); fit(); pillText(); }
  async function press(which) {
    if (!s) return;
    if (which === 'fit') return setMode(MODES[(MODES.indexOf(set.mode) + 1) % MODES.length]);
    s.two = !s.two; s.last = Date.now(); pillText();
    await send({ t: s.two ? 'both' : 'one' });
  }
  addEventListener('keydown', e => {
    const which = F.keyMatch(set.fitKey, e) ? 'fit' : F.keyMatch(set.screenKey, e) ? 'screens' : null;
    if (!which) return;
    if (s) press(which); else if (document.fullscreenElement) send({ t: 'key', which }); else return;
    e.preventDefault(); e.stopImmediatePropagation();
  }, true);
})();
