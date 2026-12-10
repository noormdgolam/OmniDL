'use strict';
const SCREENS = { enabled: true, span: 'all', mode: 'smart', maxCut: 20, centre: 8, bezel: 0, pan: 0, bars: true,
  subSize: 40, subPos: 8, bar: true, barHide: 2.5, fitKey: 'Alt+S', screenKey: 'Alt+B', never: [] };
const GRABBER = { button: true, port: 48911 };
const $ = id => document.getElementById(id);
let screens, grabber, toast;

function clamp(v, lo, hi, def) { v = Number(v); return Number.isFinite(v) ? Math.min(hi, Math.max(lo, v)) : def; }

function show() {
  for (const k of ['enabled', 'bars', 'bar']) $(k).checked = !!screens[k];
  for (const k of ['maxCut', 'centre', 'pan', 'bezel', 'subSize', 'subPos', 'barHide']) $(k).value = screens[k];
  for (const k of ['fitKey', 'screenKey']) $(k).value = screens[k] || '';
  $('never').value = (screens.never || []).join('\n');
  for (const r of document.querySelectorAll('input[name=span], input[name=mode]')) r.checked = screens[r.name] === r.value;
  $('button').checked = grabber.button !== false;
  $('port').value = grabber.port;
  for (const v of document.querySelectorAll('.val')) {
    const n = Number(screens[v.dataset.for]);
    v.textContent = (v.dataset.for === 'pan' ? (n === 0 ? 'middle' : n < 0 ? `top ${-n}` : `bottom ${n}`) : n) + v.dataset.unit;
  }
}

function read() {
  screens = {
    ...screens,
    enabled: $('enabled').checked, bars: $('bars').checked, bar: $('bar').checked,
    span: document.querySelector('input[name=span]:checked')?.value || 'all',
    mode: document.querySelector('input[name=mode]:checked')?.value || 'smart',
    maxCut: clamp($('maxCut').value, 0, 40, 20), centre: clamp($('centre').value, 0, 30, 8), pan: clamp($('pan').value, -100, 100, 0),
    bezel: Math.round(clamp($('bezel').value, 0, 400, 0)), subSize: clamp($('subSize').value, 12, 120, 40), subPos: clamp($('subPos').value, 0, 60, 8),
    barHide: clamp($('barHide').value, 1, 30, 2.5),
    never: $('never').value.split(/[\s,]+/).map(s => s.trim().toLowerCase().replace(/^https?:\/\//, '').replace(/\/.*$/, '')).filter(Boolean),
  };
  grabber = { button: $('button').checked, port: Math.round(clamp($('port').value, 1, 65535, 48911)) };
}

async function save() {
  read();
  await chrome.storage.local.set({ screens, grabber });
  show();
  $('saved').classList.add('show');
  clearTimeout(toast);
  toast = setTimeout(() => $('saved').classList.remove('show'), 900);
}

function helper() {
  const el = $('helper');
  el.textContent = 'Checking the helper…'; el.className = 'status';
  chrome.runtime.sendMessage({ t: 'ping' }, r => {
    if (chrome.runtime.lastError || !r || !r.ok) {
      el.textContent = 'Helper not set up'; el.className = 'status bad';
      $('helperHelp').innerHTML = 'Start the OmniDL app once (it sets the helper up by itself, no admin needed), or run <code>python -m core.both_screens</code> in the OmniDL folder. Then press Test.';
      return;
    }
    el.textContent = `Helper ready: ${r.screens} screen${r.screens === 1 ? '' : 's'}, ${r.w} × ${r.h}`; el.className = 'status ok';
    $('helperHelp').textContent = r.screens < 2 ? 'Only one screen is connected now, so fullscreen stays normal.' : '';
  });
}

// Key boxes: click, then press the combination.
for (const id of ['fitKey', 'screenKey']) {
  const box = $(id);
  box.addEventListener('click', () => { box.classList.add('rec'); box.value = 'press keys…'; });
  box.addEventListener('blur', () => { box.classList.remove('rec'); box.value = screens[id] || ''; });
  box.addEventListener('keydown', e => {
    if (!box.classList.contains('rec')) return;
    e.preventDefault();
    if (e.key === 'Escape') return box.blur();
    if (['Control', 'Alt', 'Shift', 'Meta'].includes(e.key)) return;
    const key = /^Key[A-Z]$/.test(e.code) ? e.code.slice(3) : /^Digit\d$/.test(e.code) ? e.code.slice(5) : e.key.length === 1 ? e.key.toUpperCase() : e.key;
    const mods = [e.ctrlKey && 'Ctrl', e.altKey && 'Alt', e.shiftKey && 'Shift', e.metaKey && 'Meta'].filter(Boolean);
    if (!mods.length) { box.value = 'add Alt, Ctrl or Shift'; return; }   // a plain letter would fire while typing on the page
    screens[id] = [...mods, key].join('+');
    box.classList.remove('rec');
    chrome.storage.local.set({ screens }).then(show);
    box.blur();
  });
}

document.addEventListener('change', e => { if (!e.target.classList.contains('key')) save(); });
document.addEventListener('input', e => { if (e.target.type === 'range') save(); });
$('ping').addEventListener('click', helper);
$('reset').addEventListener('click', async () => { await chrome.storage.local.set({ screens: { ...SCREENS }, grabber: { ...GRABBER } }); screens = { ...SCREENS }; grabber = { ...GRABBER }; show(); });

chrome.storage.local.get({ screens: {}, grabber: {} }).then(v => {
  screens = { ...SCREENS, ...v.screens };
  grabber = { ...GRABBER, ...v.grabber };
  show();
  helper();
});
