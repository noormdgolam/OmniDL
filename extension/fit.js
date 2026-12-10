// How big the picture must be. Pure sums, no page access (tested in tests/fit.test.js).
'use strict';
(root => {
  const DEFAULTS = { maxCut: 20, centre: 8 };
  // mode, viewport W x H, picture shape -> target picture size (centred in the viewport).
  // trim = how much taller than the screen it is (top/bottom edge cut), k = how much the middle keeps its real shape.
  // smart: trims at most maxCut % of the height, widens the rest - mostly at the sides, the middle only `centre` %.
  function plan(mode, W, H, aspect, opt = {}) {
    const o = { ...DEFAULTS, ...opt };
    const R = W / H / aspect;
    const contain = R >= 1 ? { tw: H * aspect, th: H } : { tw: W, th: W / aspect };
    if (Math.abs(R - 1) <= 0.02) return { ...contain, k: 1, trim: 1, none: true };   // normal one-screen fullscreen: hands off
    if (mode === 'original') return { ...contain, k: 1, trim: 1 };
    if (mode === 'stretch') return { tw: W, th: H, k: 1, trim: 1 };
    if (mode === 'zoom' || R <= 1.02) return R >= 1 ? { tw: W, th: W / aspect, k: 1, trim: R } : { tw: H * aspect, th: H, k: 1, trim: 1 };
    const most = 1 / (1 - Math.min(Math.max(o.maxCut, 0), 45) / 100);
    const trim = Math.min(R ** 0.35, most), F = R / trim;
    return { tw: W, th: H * trim, k: Math.max(1, Math.min(F / (1 + Math.max(o.centre, 0) / 100), 1.6)), trim };
  }
  // Size of the picture inside the video's own box.
  function picture(bw, bh, vw, vh, fit) {
    if (fit === 'fill') return { w: bw, h: bh };
    if (fit === 'none') return { w: vw, h: vh };
    const s = fit === 'cover' ? Math.max(bw / vw, bh / vh) : Math.min(bw / vw, bh / vh);
    return { w: vw * s, h: vh * s };
  }
  // Baked-in black bars: rows = brightness of each line of a small copy of the picture. Returns the bar as a share of the height (0 = none, null = too dark to tell).
  function bars(rows) {
    const n = rows.length;
    if (Math.max(...rows.slice(Math.floor(n / 3), Math.ceil(n * 2 / 3))) < 50) return null;
    let a = 0, b = 0;
    while (a < n / 2 && rows[a] < 22) a++;
    while (b < n / 2 && rows[n - 1 - b] < 22) b++;
    const bar = Math.min(a, b) / n;
    return bar >= 0.04 && bar <= 0.2 ? bar : 0;
  }
  // "Alt+S" -> does this key event match? Letters/digits by their place on the keyboard, so other layouts work too.
  function keyMatch(spec, e) {
    if (!spec) return false;
    const parts = String(spec).split('+').map(s => s.trim().toLowerCase()).filter(Boolean);
    const key = parts.pop();
    const want = { alt: parts.includes('alt'), ctrl: parts.includes('ctrl'), shift: parts.includes('shift'), meta: parts.includes('meta') };
    if (want.alt !== e.altKey || want.ctrl !== e.ctrlKey || want.shift !== e.shiftKey || want.meta !== e.metaKey) return false;
    if (/^[a-z]$/.test(key)) return e.code === 'Key' + key.toUpperCase();
    if (/^[0-9]$/.test(key)) return e.code === 'Digit' + key;
    return (e.key || '').toLowerCase() === key;
  }
  // The site a frame belongs to (an embedded player counts as the page that shows it).
  function siteOf(loc) {
    const a = loc.ancestorOrigins;
    try { return a && a.length ? new URL(a[a.length - 1]).hostname : loc.hostname; } catch { return loc.hostname; }
  }
  function blocked(host, list) {
    return (list || []).some(d => { d = String(d).trim().toLowerCase().replace(/^\*?\./, ''); return d && (host === d || host.endsWith('.' + d)); });
  }
  const api = { plan, picture, bars, keyMatch, siteOf, blocked, DEFAULTS };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.BothFit = api;
})(globalThis);
