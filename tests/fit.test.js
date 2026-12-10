const test = require('node:test'), a = require('node:assert/strict');
const { plan, picture, bars } = require('../extension/fit.js');
const near = (x, y) => a.ok(Math.abs(x - y) < 0.6, `${x} vs ${y}`);

test('16:9 over two screens: smart fills the whole width, cuts at most 20 %, middle keeps its shape', () => {
  const p = plan('smart', 3840, 1080, 16 / 9);
  near(p.tw, 3840); near(p.th, 1350); near(p.k, 1.48);
});
test('16:9 zoom: no stretch, both outer edges reached', () => { const p = plan('zoom', 3840, 1080, 16 / 9); near(p.tw, 3840); near(p.th, 2160); a.equal(p.k, 1); });
test('16:9 original: whole picture', () => { const p = plan('original', 3840, 1080, 16 / 9); near(p.tw, 1920); near(p.th, 1080); });
test('cinema 2.39:1 needs less stretch than 16:9', () => { const p = plan('smart', 3840, 1080, 2.39); near(p.tw, 3840); a.ok(p.k < 1.3 && p.trim < 1.25); });
test('4:3 never stretched past the limit in the middle', () => a.equal(plan('smart', 3840, 1080, 4 / 3).k, 1.6));
test('one screen, normal film: hands off in every mode', () => { for (const m of ['smart', 'zoom', 'original']) a.equal(plan(m, 1920, 1080, 16 / 9).none, true); });
test('one screen, cinema film: smart does not stretch it', () => a.equal(plan('smart', 1920, 1080, 2.39).k, 1));
test('picture inside its box', () => {
  a.deepEqual(picture(3840, 1080, 1280, 720, 'contain'), { w: 1920, h: 1080 });
  a.deepEqual(picture(1920, 1080, 1280, 720, 'contain'), { w: 1920, h: 1080 });
  a.deepEqual(picture(3840, 1080, 1280, 720, 'cover'), { w: 3840, h: 2160 });
  a.deepEqual(picture(3840, 1080, 1280, 720, 'fill'), { w: 3840, h: 1080 });
});
test('black bars: cinema film inside 16:9', () => { const r = Array(180).fill(120); for (let i = 0; i < 23; i++) r[i] = r[179 - i] = 5; near(bars(r) * 180, 23); });
test('black bars: none, too dark, one side only', () => {
  a.equal(bars(Array(180).fill(120)), 0); a.equal(bars(Array(180).fill(8)), null);
  const r = Array(180).fill(120); for (let i = 0; i < 30; i++) r[i] = 3; a.equal(bars(r), 0);
});

const { keyMatch, siteOf, blocked } = require('../extension/fit.js');
test('stretch: whole picture, evenly', () => { const p = plan('stretch', 3840, 1080, 16 / 9); a.deepEqual([p.tw, p.th, p.k, p.trim], [3840, 1080, 1, 1]); });
test('smart options: less cut = more stretch, 0 % middle = faces untouched', () => {
  const less = plan('smart', 3840, 1080, 16 / 9, { maxCut: 5 }), base = plan('smart', 3840, 1080, 16 / 9);
  a.ok(less.trim < base.trim && less.k >= base.k);
  near(plan('smart', 3840, 1080, 16 / 9, { maxCut: 0 }).th, 1080);
  a.ok(plan('smart', 3840, 1080, 16 / 9, { centre: 0 }).k > base.k);
});
test('keys: layout-independent letters, exact modifiers', () => {
  const e = (code, key, m = {}) => ({ code, key, altKey: !!m.alt, ctrlKey: !!m.ctrl, shiftKey: !!m.shift, metaKey: false });
  a.ok(keyMatch('Alt+S', e('KeyS', 'ß', { alt: true })));
  a.ok(!keyMatch('Alt+S', e('KeyS', 's', { alt: true, shift: true })));
  a.ok(!keyMatch('Alt+S', e('KeyS', 's')));
  a.ok(keyMatch('Ctrl+Shift+2', e('Digit2', '@', { ctrl: true, shift: true })));
  a.ok(keyMatch('Alt+F9', e('F9', 'F9', { alt: true })));
  a.ok(!keyMatch('', e('KeyS', 's', { alt: true })));
});
test('site of an embedded player = the page that shows it', () => {
  a.equal(siteOf({ hostname: 'player.example.net', ancestorOrigins: ['https://www.show.com', 'https://films.example.org'] }), 'films.example.org');
  a.equal(siteOf({ hostname: 'www.show.com', ancestorOrigins: [] }), 'www.show.com');
});
test('never-list covers sub-sites only', () => {
  a.ok(blocked('www.example.com', ['example.com'])); a.ok(blocked('example.com', ['*.example.com']));
  a.ok(!blocked('notexample.com', ['example.com'])); a.ok(!blocked('example.com', []));
});
