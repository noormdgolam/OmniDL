// Real Chrome + the OmniDL extension + the real Both Screens helper, on an invisible desktop (nothing moves on your screens).
// Needs 2+ screens and the helper set up (python -m core.both_screens). From the repo root:
//   python tests/e2e/hidden.py <log> 240 node.exe tests/e2e/e2e.mjs <work folder> [real [site] | options]
// The work folder gets a test video (ffmpeg) and a fresh Chrome profile.  real = also YouTube / archive.org / Vimeo
import { spawn, execFileSync } from 'node:child_process';
import fs from 'node:fs'; import http from 'node:http'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const HERE = path.dirname(fileURLToPath(import.meta.url)), EXT = path.join(HERE, '..', '..', 'extension');
const WORK = path.resolve(process.argv[2]), REAL = process.argv[3] === 'real', ONLY = process.argv[4], OPTIONS_ONLY = process.argv[3] === 'options'   // real youtube = only that site;
const SCALE = +(process.env.BS_SCALE || 1), WIDE = `${3840 / SCALE}x${1080 / SCALE}`, ONE = `${1920 / SCALE}x${1080 / SCALE}`;   // BS_SCALE=1.25: Windows display scaling
const sleep = ms => new Promise(r => setTimeout(r, ms));

const player = (extra = '') => `<!doctype html><title>player</title><style>body{margin:0;background:#222}#p{position:relative;width:800px;height:450px;background:#000}
#p:fullscreen,#p.big{width:100%;height:100%}#p video{width:100%;height:100%;display:block}
#bar{position:absolute;left:0;right:0;bottom:0;height:48px;background:#c22;z-index:5}#fs{position:absolute;right:8px;top:8px;width:60px;height:32px}</style>
<div id=p><video src="/v.mp4" muted loop autoplay playsinline>${extra}</video><div id=bar><button id=fs>full</button></div></div>
<script>fs.onclick=()=>document.fullscreenElement?document.exitFullscreen():p.requestFullscreen()</script>`;
const pages = {
  '/player': player(),
  '/native': `<!doctype html><title>native</title><body style="margin:0"><video id=v src="/v.mp4" muted loop autoplay controls width=800></video><button id=fs style="position:fixed;left:820px;top:20px">full</button><script>fs.onclick=()=>v.requestFullscreen()</script>`,
  '/embed': `<!doctype html><title>embed</title><body style="margin:0"><iframe src="http://127.0.0.1:PORT/mid" width=820 height=470 allowfullscreen allow="fullscreen;autoplay"></iframe>`,
  '/mid': `<!doctype html><body style="margin:0"><iframe src="http://localhost:PORT/player" width=805 height=455 style="border:0" allowfullscreen allow="fullscreen;autoplay"></iframe>`,
  '/wrap': `<!doctype html><title>wrap</title><style>body{margin:0}#w{position:relative;width:820px;height:470px}#w:fullscreen{width:100%;height:100%}iframe{width:100%;height:100%;border:0}#fs{position:absolute;left:4px;top:4px}</style><div id=w><iframe src="http://127.0.0.1:PORT/bare" allow="autoplay"></iframe><button id=fs>full</button></div><script>fs.onclick=()=>w.requestFullscreen()</script>`,
  '/bare': `<!doctype html><style>html,body{margin:0;height:100%;background:#000}video{width:100%;height:100%}</style><video src="/v.mp4" muted loop autoplay></video>`,
  '/yt': `<!doctype html><title>ytbox</title><style>body{margin:0;background:#000}#p{position:relative;width:800px;height:450px;background:#000;overflow:hidden}#p:fullscreen{width:100%;height:100%}video{position:absolute}#fs{position:absolute;right:8px;bottom:8px;z-index:9}</style><div id=p><video id=v src="/v.mp4" muted loop autoplay></video><button id=fs>full</button></div><script>
    const lay=()=>{const W=p.clientWidth,H=p.clientHeight,s=Math.min(W/16,H/9);v.style.width=s*16+'px';v.style.height=s*9+'px';v.style.left=(W-s*16)/2+'px';v.style.top=(H-s*9)/2+'px'};lay();addEventListener('resize',lay);fs.onclick=()=>p.requestFullscreen()</script>`,
  '/cors': player().replace('/v.mp4', 'http://127.0.0.1:PORT/v.mp4'),   // other site's file: the picture may not be read, plain stretch must take over
  '/subs': player('<track default kind=subtitles src="/s.vtt" srclang=en>'),
  '/slides': `<!doctype html><title>slides</title><div id=d style="background:#369">slide, no video</div><button id=fs>full</button><script>fs.onclick=()=>d.requestFullscreen()</script>`,
};
let PORT;
const server = http.createServer((q, s) => {
  const u = q.url.split('?')[0];
  if (u === '/v.mp4') {
    const b = fs.readFileSync(path.join(WORK, 'v.mp4')), m = /bytes=(\d+)-(\d*)/.exec(q.headers.range || ''), a = m ? +m[1] : 0, z = m && m[2] ? +m[2] : b.length - 1;
    s.writeHead(m ? 206 : 200, { 'content-type': 'video/mp4', 'accept-ranges': 'bytes', 'content-length': z - a + 1, ...(m ? { 'content-range': `bytes ${a}-${z}/${b.length}` } : {}) });
    return s.end(b.subarray(a, z + 1));
  }
  if (u === '/s.vtt') { s.writeHead(200, { 'content-type': 'text/vtt' }); return s.end('WEBVTT\n\n00:00.000 --> 10:00.000\nsubtitle <i>check</i>\n'); }
  if (!pages[u]) { s.writeHead(404); return s.end(); }
  s.writeHead(200, { 'content-type': 'text/html', 'content-security-policy': u === '/yt' ? "style-src 'unsafe-inline'; img-src 'none'" : "img-src 'none'" });
  s.end(pages[u].replaceAll('PORT', PORT));
});
fs.mkdirSync(WORK, { recursive: true });
if (!fs.existsSync(path.join(WORK, 'v.mp4'))) execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=1920x1080:r=30:d=12', '-vf', 'drawgrid=w=120:h=120:t=2:c=white@0.6', '-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', path.join(WORK, 'v.mp4')]);
await new Promise(r => server.listen(0, r)); PORT = server.address().port;

fs.mkdirSync(WORK, { recursive: true }); fs.rmSync(path.join(WORK, 'prof'), { recursive: true, force: true });   // fresh profile: no option left from an earlier run
const chrome = spawn('C:/Program Files/Google/Chrome/Application/chrome.exe', [`--user-data-dir=${path.join(WORK, 'prof')}`, '--remote-debugging-pipe',
  '--enable-unsafe-extension-debugging', '--no-first-run', '--no-default-browser-check', '--disable-sync', '--disable-backgrounding-occluded-windows', '--mute-audio', '--autoplay-policy=no-user-gesture-required',
  '--disable-features=CalculateNativeWinOcclusion', `--force-device-scale-factor=${SCALE}`, '--window-position=100,80', '--window-size=1300,850', 'about:blank'], { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'] });
let id = 0, buf = ''; const wait = new Map(), contexts = new Map();
chrome.stdio[4].on('data', d => { buf += d; let i; while ((i = buf.indexOf('\0')) >= 0) { const m = JSON.parse(buf.slice(0, i)); buf = buf.slice(i + 1);
  if (m.id) { const w = wait.get(m.id); wait.delete(m.id); m.error ? w[1](new Error(JSON.stringify(m.error))) : w[0](m.result); }
  else if (m.method === 'Target.attachedToTarget') kids.push({ s: m.params.sessionId, i: m.params.targetInfo }); } });
const kids = [];
const cdp = (method, params = {}, sessionId) => new Promise((a, b) => { wait.set(++id, [a, b]); chrome.stdio[3].write(JSON.stringify({ id, method, params, sessionId }) + '\0'); });
let wake, fails = 0; const ok = (name, pass, info) => { if (!pass) fails++; console.log((pass ? 'ok   ' : 'FAIL ') + name + (info === undefined ? '' : '  ' + JSON.stringify(info))); };

try {
  const ext = await cdp('Extensions.loadUnpacked', { path: EXT });
  console.log('extension', ext.id);
  const { targetInfos } = await cdp('Target.getTargets');
  const t = targetInfos.find(x => x.type === 'page').targetId;
  const { sessionId: S } = await cdp('Target.attachToTarget', { targetId: t, flatten: true });
  await cdp('Page.enable', {}, S); await cdp('Runtime.enable', {}, S);
  await cdp('Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: false, flatten: true }, S);
  const ev = async (expression, s = S) => { const r = await cdp('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }, s); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description); return r.result.value; };
  const until = async (f, ms = 8000) => { const e = Date.now() + ms; let v; do { v = await f().catch(() => null); if (v) return v; await sleep(100); } while (Date.now() < e); return v; };
  const click = async (x, y) => { for (const [type, n] of [['mouseMoved', 0], ['mousePressed', 1], ['mouseReleased', 1]]) await cdp('Input.dispatchMouseEvent', { type, x, y, button: n ? 'left' : 'none', clickCount: n }, S); };
  const key = async k => { for (const type of ['rawKeyDown', 'keyUp']) await cdp('Input.dispatchKeyEvent', { type, ...k }, S); };
  const esc = () => wake('esc');
  const shot = async n => fs.writeFileSync(path.join(WORK, n + '.png'), Buffer.from((await cdp('Page.captureScreenshot', { format: 'png' }, S)).data, 'base64'));
  const size = () => ev('innerWidth+"x"+innerHeight'), state = s => ev('document.documentElement.dataset.bothScreens||""', s);
  const win = async () => (await cdp('Browser.getWindowForTarget', { targetId: t })).bounds;
  const open = async (u, w = 1200) => { kids.length = 0; await cdp('Page.navigate', { url: u.includes('://') ? u : `http://localhost:${PORT}${u}` }, S); await sleep(w); };
  // state of whichever frame holds the session (iframes are other targets or same-process frames)
  const anyState = async () => { const top = await state(); if (top) return top; for (const c of kids) { const v = await state(c.s).catch(() => ''); if (v) return v; }
    return await ev(`(()=>{const f=(w)=>{for(let i=0;i<w.frames.length;i++){try{const d=w.frames[i].document.documentElement.dataset.bothScreens;if(d)return d}catch{}const r=f(w.frames[i]);if(r)return r}return ''};return f(window)})()`).catch(() => ''); };
  wake = (...a) => execFileSync('python', [path.join(HERE, 'wake.py'), ...a]).toString();
  await open('/bare'); wake('click'); await sleep(600);
  const before = await win();

  const round = async (name, url, at, { way, pad = 1200, done = esc } = {}) => {
    await open(url, pad);
    const t0 = Date.now(); await click(...at);
    const wide = await until(async () => (await size()) === WIDE); const ms = Date.now() - t0;
    ok(`${name}: window covers both screens`, wide, { size: await size(), ms });
    const st = await until(anyState, 4000); await sleep(1200); const now = await anyState();
    ok(`${name}: picture fitted`, st && (!way || JSON.parse(now || '{}').way === way), now);
    await shot(name);
    await done(); const back = await until(async () => (await size()) !== WIDE); await sleep(500);
    const b = await win();
    ok(`${name}: Esc puts the window back`, back && b.left === before.left && b.width === before.width && b.windowState === 'normal' && !(await anyState()), b);
  };
  if (!ONLY && !OPTIONS_ONLY) {
  await round('player', '/player', [762, 426], { way: 'C' });
  await round('native', '/native', [840, 30], { way: 'A' });
  await round('embed', '/embed', [770, 436], { pad: 2500, way: 'C' });
  await round('wrap', '/wrap', [20, 14], { pad: 2000, way: 'C' });
  await round('ytbox', '/yt', [780, 432], { way: 'C' });
  await round('cors', '/cors', [762, 426], { way: 'D' });
  await round('subs', '/subs', [762, 426], { way: 'C' });

  await open('/slides'); const b = await ev('(r=>[r.left+5,r.top+5])(document.getElementById("fs").getBoundingClientRect())'); await click(...b); await sleep(2500);
  ok('slides (no video): stays on one screen', (await size()) === ONE, await size()); await esc(); await sleep(800);

  // keys: fit modes + one/two screens
  await open('/player'); await click(762, 426); await until(async () => (await size()) === WIDE); await until(anyState); await sleep(800);
  const alt = (c, v) => key({ key: c, code: 'Key' + c.toUpperCase(), windowsVirtualKeyCode: v, modifiers: 1 });
  const modes = [JSON.parse(await anyState()).mode];
  for (let i = 0; i < 3; i++) { await alt('s', 83); await sleep(700); modes.push(JSON.parse(await anyState()).mode); await shot('mode-' + modes.at(-1)); }
  ok('Alt+S steps through the 4 fits', new Set(modes).size === 4, modes);
  await alt('s', 83); await sleep(400);
  await alt('b', 66); await sleep(2500); ok('Alt+B: one screen and it stays', (await size()) === ONE, await size());
  await alt('b', 66); ok('Alt+B again: both', await until(async () => (await size()) === WIDE, 4000), await size());
  await sleep(5000); ok('stays spread, no needless re-spread', (await size()) === WIDE && JSON.parse(await anyState()).again === 0, await anyState());
  await cdp('Input.dispatchMouseEvent', { type: 'mouseMoved', x: 900, y: 500 }, S); await sleep(400); await shot('pill');
  ok('video still playing smoothly', await ev(`(async()=>{const v=document.querySelector('video'),a=v.getVideoPlaybackQuality(),t=v.currentTime;await new Promise(r=>setTimeout(r,4000));const b=v.getVideoPlaybackQuality(),n=b.totalVideoFrames-a.totalVideoFrames,d=b.droppedVideoFrames-a.droppedVideoFrames;window.q=[n,d];return n>60&&d/n<.1})()`), await ev('window.q'));
  await esc(); await sleep(800);
  ok('nothing left behind after Esc', await ev(`!document.querySelector('canvas,[popover]')&&!document.querySelector('video').getAttribute('style')`), await ev(`document.querySelector('video').getAttribute('style')`));

  }
  // ---- options page: every choice reaches the page at once ----
  const OPT = `chrome-extension://${ext.id}/options.html`;
  const setOpt = async (js) => { await open(OPT, 800); await ev(js); await sleep(400); };
  const spread = async (u = '/player', at = [762, 426]) => {
    await open(u); await click(...at); const wide = await until(async () => (await size()) === WIDE, 6000); await until(anyState, 3000); await sleep(900);
    return { wide, st: JSON.parse((await anyState()) || '{}') };
  };
  await open(OPT, 1000);
  ok('options page: helper found', await until(async () => /Helper ready: 2 screens/.test(await ev(`document.getElementById('helper').textContent`)), 5000), await ev(`document.getElementById('helper').textContent`));
  await shot('options');
  await setOpt(`document.querySelector('input[name=mode][value=stretch]').click()`);
  let r = await spread(); ok('options: Stretch chosen there is used', r.wide && r.st.mode === 'stretch' && r.st.way === 'B', r.st); await esc(); await sleep(800);
  await setOpt(`(e=>{e.value='60';e.dispatchEvent(new Event('change',{bubbles:true}))})(document.getElementById('bezel'))`);
  r = await spread(); ok('options: bezel 60 px skips the frames (graphics-card picture)', r.wide && r.st.way === 'C' && r.st.gap === Math.round(60 / SCALE), r.st); await shot('bezel'); await esc(); await sleep(800);
  await setOpt(`document.querySelector('input[name=mode][value=smart]').click()`);
  r = await spread(); ok('options: Smart + bezel', r.wide && r.st.way === 'C' && r.st.gap === Math.round(60 / SCALE) && r.st.k > 1, r.st); await esc(); await sleep(800);
  await setOpt(`(e=>{e.value='localhost';e.dispatchEvent(new Event('change',{bubbles:true}))})(document.getElementById('never'))`);
  r = await spread(); ok('options: never-list site stays on one screen', !r.wide && (await size()) === ONE, await size()); await esc(); await sleep(800);
  await setOpt(`document.getElementById('reset').click()`);
  await setOpt(`document.getElementById('enabled').click()`);
  r = await spread(); ok('options: turned off = normal fullscreen', !r.wide, await size()); await esc(); await sleep(800);
  await setOpt(`document.getElementById('reset').click()`);
  ok('options: reset turns it on again', (await ev(`chrome.storage.local.get('screens').then(v=>v.screens.enabled)`)) === true);
  await open(`chrome-extension://${ext.id}/popup.html`, 1200);
  ok('popup: shows the screens', /2 screens ready/.test(await ev(`document.getElementById('bs-state').textContent`)), await ev(`document.getElementById('bs-state').textContent`));

  if (REAL) {
    for (const [name, url, sel] of [['youtube', 'https://www.youtube.com/watch?v=aqz-KE-bpKQ', '.ytp-fullscreen-button'], ['archive', 'https://archive.org/embed/BigBuckBunny_124', '.jw-icon-fullscreen,button[title*=ullscreen],.play-av-fullscreen'], ['vimeo', 'https://player.vimeo.com/video/1084537', 'button[aria-label*=ullscreen],button[data-fullscreen]']]) {
      if (ONLY && ONLY !== name) continue;
      await open(url, 7000); await ev(`window.P=[];addEventListener('pause',e=>P.push([Math.round(performance.now()),!!document.fullscreenElement,innerWidth]),true);0`).catch(() => 0); await sleep(3000);
      await cdp('Input.dispatchMouseEvent', { type: 'mouseMoved', x: 400, y: 300 }, S); await sleep(300);
      const p = await ev(`(()=>{const find=r=>{let e=r.querySelector(${JSON.stringify(sel)});if(e)return e;for(const x of r.querySelectorAll('*'))if(x.shadowRoot&&(e=find(x.shadowRoot)))return e};const e=find(document);if(!e)return null;const r=e.getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]})()`).catch(() => null);
      if (!p) { ok(name + ': found its fullscreen button', false, await ev('document.title')); await shot(name + '-nobutton'); continue; }
      await click(...p); const wide = await until(async () => (await size()) === WIDE, 25000); await until(anyState, 10000); await sleep(3000);
      const pl = await ev(`(v=>v&&[v.paused,v.currentTime,JSON.stringify(window.P)])(document.querySelector('video'))`);
      ok(`${name}: both screens`, wide, [await size(), await anyState()]); ok(`${name}: still playing`, pl && !pl[0], pl); await shot(name); await esc(); await sleep(1200);
      ok(`${name}: back`, (await size()) !== WIDE, await size());
    }
  }
} catch (e) { fails++; console.log('ERROR', e.stack); }
console.log(fails ? `${fails} FAILED` : 'ALL GREEN');
spawn('taskkill', ['/PID', String(chrome.pid), '/T', '/F']).on('exit', () => process.exit(fails ? 1 : 0));
