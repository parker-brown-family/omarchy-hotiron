// What Hotiron adds to a page, in a script world the page itself can't reach.
// Every page: keys that move through its passages, pictures pasted into notes, links out handed to the window.
// Plain and Markdown pages: the notes layer, drawn over the page and never in it.
// ART = { nonce, kind, name, theme } is set just above this file.
'use strict';
const tell = (what, more) => console.debug(ART.nonce + JSON.stringify({ what, ...more }));
const typing = el => !!el && (el.isContentEditable || /^(TEXTAREA|SELECT)$/.test(el.tagName) ||
  (el.tagName === 'INPUT' && !/^(button|checkbox|radio|submit|reset|range|color|file)$/i.test(el.type)));
// Controls of the notes kit keep the focus after a click; Enter still goes to the passage there.
const KIT = !/^(brief|kit)$/.test(ART.kind) ? '' : '.note-btn,.concur-zone,.option,.notebar,#notebar,nav.sections,dialog';

const dialog = () => document.querySelector('dialog[open]');
const writing = () => !!dialog() || !!(layer && layer.busy());

// ---- the passage the keyboard is on ----
// A ring drawn by an animation: it leaves nothing in the page, so a page that saves itself saves none of it.
let held = null, ring = null;
function hold(el) {
  if (ring) ring.cancel();
  held = el; ring = null;
  if (!el) return;
  const look = { outline: `3px solid ${ART.theme.accent}`, outlineOffset: '5px', boxShadow: `0 0 34px 2px ${ART.theme.accent}66` };
  ring = el.animate([look, look], { duration: 1e9 });
}
// Still what you are looking at: most of it shows, or it fills most of the screen. One that only peeks in after a scroll isn't.
const inSight = r => { const seen = Math.min(innerHeight, r.bottom) - Math.max(0, r.top); return seen > r.height * .6 || seen > innerHeight * .5; };
const inView = r => r.bottom > 40 && r.top < innerHeight - 40;
const parts = () => (layer ? layer.parts() : [...document.querySelectorAll('.notable')].filter(el => noteButton(el)))
  .filter(el => { const r = el.getBoundingClientRect(); return r.width > 8 && r.height > 8; });
const noteButton = el => [...el.querySelectorAll('.note-btn')].find(b => b.closest('.notable') === el);
// What you are looking at: the smallest passage across the reading line, or the nearest to it.
function onScreen(all) {
  const y = innerHeight * .36, box = all.map(el => [el, el.getBoundingClientRect()]).filter(([, r]) => inView(r));
  const across = box.filter(([, r]) => r.top <= y && r.bottom >= y).sort((a, b) => a[1].width * a[1].height - b[1].width * b[1].height);
  const far = r => Math.min(Math.abs(r.top - y), Math.abs(r.bottom - y));
  return (across[0] || box.sort((a, b) => far(a[1]) - far(b[1]))[0] || [])[0] || null;
}
function step(by) {
  const all = parts();
  if (!all.length) return;
  const at = all.indexOf(held), here = at >= 0 && inSight(held.getBoundingClientRect());
  const next = here ? all[(at + by + all.length) % all.length] : onScreen(all) || all[0];
  hold(next);
  const r = next.getBoundingClientRect();
  if (r.top < 60 || r.bottom > innerHeight - 60)
    scrollTo({ top: scrollY + r.top - (r.height > innerHeight * .7 ? 70 : (innerHeight - r.height) / 2), behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' });
}
function write() {
  if (!held || !held.isConnected || !inSight(held.getBoundingClientRect())) hold(onScreen(parts()));
  if (!held) return;
  if (layer) layer.open(held); else noteButton(held).click();
}
// What the person was still writing goes in as a note before anything is sent.
// False while a picture is still on its way into the note.
function finish() {
  if (pasting.size) return false;
  if (layer) { layer.finish(); return true; }
  const box = dialog() && dialog().querySelector('textarea');
  if (box && box.value.trim()) box.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', ctrlKey: true, bubbles: true, cancelable: true }));
  if (dialog()) dialog().close();
  return true;
}

// ---- a picture grown over the page ----
// The keyboard stays in the page while a picture fills the window, so a step of the gallery onto a film is a press made
// here, and a page may fill the screen only at a press made in it. Every key is the picture's: the page under it hears
// none. The window's own shortcuts (Ctrl, Alt, F11) still reach the window.
addEventListener('keydown', e => {
  if (!away || !e.isTrusted || e.ctrlKey || e.altKey || e.metaKey || e.key === 'F11') return;
  e.preventDefault(); e.stopImmediatePropagation(); filmed.add(e.code);
  if (e.repeat) return;
  if (e.key === ',' || e.key === '.') gallery(e.key === '.' ? 1 : -1);
  else if (['Escape', 'Enter', ' ', 'z', 'Z'].includes(e.key)) tell('shut');
}, true);

// ---- a film's own keys, as YouTube has them ----
// They go to the film on the whole screen, the film that holds the focus, or the passage the keyboard is on when that is
// one film. Anywhere else the keys stay Hotiron's.
function film() {
  const full = document.fullscreenElement;
  if (full) return full.tagName === 'VIDEO' ? full : full.querySelector('video');
  const own = document.activeElement;
  if (own && own.tagName === 'VIDEO') return own;
  const all = held ? (held.tagName === 'VIDEO' ? [held] : held.querySelectorAll('video')) : [];
  return all.length === 1 ? all[0] : null;
}
const RATES = [.25, .5, .75, 1, 1.25, 1.5, 1.75, 2];
function filmKey(e, v) {
  const k = e.key, say = said => tell('film', { said }), long = v.duration, known = isFinite(long);
  const go = (t, said) => { v.currentTime = Math.max(0, known ? Math.min(t, long) : t); say(said); };
  const near = !!document.fullscreenElement || document.activeElement === v;  // ↑ ↓ scroll the page unless the film is right there
  if (k === ' ' || k === 'k' || k === 'K') { if (!e.repeat) { if (v.paused || v.ended) v.play().catch(() => {}); else v.pause(); } }
  else if (k === 'ArrowLeft' || k === 'j' || k === 'J') { const d = k === 'ArrowLeft' ? 5 : 10; go(v.currentTime - d, '−' + d + ' s'); }
  else if (k === 'ArrowRight' || k === 'l' || k === 'L') { const d = k === 'ArrowRight' ? 5 : 10; go(v.currentTime + d, '+' + d + ' s'); }
  else if (k === '[' || k === ']') { v.pause(); go(v.currentTime + (k === ']' ? 1 : -1) / 30, k === ']' ? 'Next frame' : 'Frame before'); }
  else if (k === '<' || k === '>') {
    const r = v.playbackRate, up = k === '>';
    v.playbackRate = up ? RATES.find(x => x > r + .001) || RATES[RATES.length - 1] : RATES.slice().reverse().find(x => x < r - .001) || RATES[0];
    say(v.playbackRate + '×');
  }
  else if (k === 'm' || k === 'M') { v.muted = !v.muted; say(v.muted ? 'Sound off' : 'Sound on'); }
  else if ((k === 'ArrowUp' || k === 'ArrowDown') && near) {
    v.muted = false; v.volume = Math.round(Math.min(1, Math.max(0, v.volume + (k === 'ArrowUp' ? .05 : -.05))) * 100) / 100;
    say('Volume ' + Math.round(v.volume * 100) + '%');
  }
  else if (k === 'f' || k === 'F') { if (!e.repeat) (document.fullscreenElement ? document.exitFullscreen() : v.requestFullscreen()).catch(() => {}); }
  else if (/^[0-9]$/.test(k)) { if (known) go(long * k / 10, k * 10 + '%'); }
  else if (k === 'Home') go(0, 'Start');
  else if (k === 'End') { if (known) go(long, 'End'); }
  else return false;
  return true;
}
// A key the film took is the film's from down to up, so a button inside its controls never sees the rest of the press.
const filmed = new Set();
addEventListener('keydown', e => {
  if (!e.isTrusted || e.ctrlKey || e.altKey || e.metaKey) return;
  const v = film();
  if (!v || (!document.fullscreenElement && (typing(e.composedPath()[0]) || writing()))) return;
  if (!filmKey(e, v)) return;
  e.preventDefault(); e.stopImmediatePropagation(); filmed.add(e.code);
}, true);
// , and . are the gallery's wherever the focus is, unless you are typing.
addEventListener('keydown', e => {
  if (!e.isTrusted || e.ctrlKey || e.altKey || e.metaKey || (e.key !== ',' && e.key !== '.')) return;
  if (!document.fullscreenElement && (typing(e.composedPath()[0]) || writing())) return;
  if (!e.repeat && !gallery(e.key === '.' ? 1 : -1)) return;
  e.preventDefault(); e.stopImmediatePropagation(); filmed.add(e.code);
}, true);
for (const what of ['keypress', 'keyup']) addEventListener(what, e => {
  if (!filmed.has(e.code)) return;
  e.preventDefault(); e.stopImmediatePropagation();
  if (what === 'keyup') filmed.delete(e.code);
}, true);

// Left and right go to the page before or after this one on the cards, unless something in the page uses them: a
// control, a film or a scroller that holds the focus, or a page wider than the window.
function besidePages() {
  const own = document.activeElement;
  if (own && own !== document.body && own !== document.documentElement && !(KIT && own.closest(KIT) && !own.closest('dialog'))) return false;
  return document.documentElement.scrollWidth <= innerWidth + 1;
}
addEventListener('keydown', e => {
  if (!e.isTrusted || e.altKey || e.metaKey) return;
  const el = e.composedPath()[0];
  if (pasting.size && writing() && e.key === 'Enter' && e.ctrlKey) { e.preventDefault(); e.stopImmediatePropagation(); return; }  // its picture isn't in yet
  if (typing(el) || writing() || document.fullscreenElement) return;
  const take = () => { e.preventDefault(); e.stopImmediatePropagation(); };
  if (e.key === 'Tab' && !e.ctrlKey) { take(); step(e.shiftKey ? -1 : 1); }
  else if (e.key === 'Enter' && e.ctrlKey && !e.shiftKey) { take(); if (!e.repeat) write(); }
  else if (e.ctrlKey || e.repeat) return;
  else if ((e.key === 'ArrowLeft' || e.key === 'ArrowRight') && !e.shiftKey && besidePages()) { take(); tell(e.key === 'ArrowLeft' ? 'before' : 'after'); }
  else if (e.key === '/') { take(); tell('find'); }
  else if (e.key === '?') { take(); tell('keys'); }
  else if (e.key === 'z' || e.key === 'Z') {
    const all = [...(held || document).querySelectorAll('img,svg,canvas')].concat(held && held.matches('img,svg,canvas') ? held : []).filter(el => mediaAt(el) === el && !el.closest(LINKED) && spotOf(el).seen);
    const size = el => { const r = el.getBoundingClientRect(); return Math.max(0, Math.min(innerHeight, r.bottom) - Math.max(0, r.top)) * r.width; };
    if (all.length) { take(); zoom(all.sort((a, b) => size(b) - size(a))[0]); }
  }
  else if (e.key === 'Enter' && held && !e.shiftKey) {
    // A link, a button or a film that holds the focus keeps its Enter.
    const own = document.activeElement;
    if (own && own !== document.body && own !== document.documentElement && !(KIT && own.closest(KIT))) return;
    take(); write();
  } else if (e.key === 'Escape') {
    if (held) { take(); hold(null); } else setTimeout(() => { if (!e.defaultPrevented) tell('escape'); });
  }
}, true);
addEventListener('pointerdown', e => { if (e.button === 0 && held && !held.contains(e.target)) hold(null); }, { capture: true, passive: true });
// The mouse's own back and forward buttons go between pages, as in a browser.
for (const what of ['mousedown', 'mouseup', 'auxclick']) addEventListener(what, e => {
  if (!e.isTrusted || (e.button !== 3 && e.button !== 4)) return;
  e.preventDefault(); e.stopImmediatePropagation();
  if (what === 'mouseup') tell(e.button === 3 ? 'back' : 'forward');
}, true);

// ---- a picture pasted into a note ----
const pasting = new Map();
function paste(e, box) {
  const item = [...(e.clipboardData ? e.clipboardData.items : [])].find(i => /^image\/(png|jpeg)$/.test(i.type));
  if (!e.isTrusted || !item) return;
  e.preventDefault(); e.stopImmediatePropagation();
  const read = new FileReader(), key = Math.random().toString(36).slice(2);
  pasting.set(key, box);
  read.onload = () => {
    const all = read.result.slice(read.result.indexOf(',') + 1), size = 400000, of = Math.ceil(all.length / size);
    for (let n = 0; n < of; n++) tell('picture', { key, n, of, part: all.slice(n * size, (n + 1) * size) });
  };
  read.onerror = () => pasting.delete(key);
  read.readAsDataURL(item.getAsFile());
}
function pasted(key, path) {
  const box = pasting.get(key); pasting.delete(key);
  if (!box || !path || !box.isConnected) return;
  const lead = box.selectionStart && !/\s$/.test(box.value.slice(0, box.selectionStart)) ? ' ' : '';
  box.setRangeText(`${lead}[picture ${path}] `, box.selectionStart, box.selectionEnd, 'end');
  box.dispatchEvent(new Event('input', { bubbles: true }));
  box.focus();
}
addEventListener('click', e => { if (pasting.size && writing() && e.isTrusted) { e.preventDefault(); e.stopImmediatePropagation(); } }, true);
addEventListener('paste', e => { const el = e.composedPath()[0]; if (el.tagName === 'TEXTAREA') paste(e, el); }, true);

// ---- a picture, a film or a sound, taken out of the page ----
// Pressed, the window looks up its file. Pulled, the window starts a drag that carries the file to any other program.
// Clicked, a picture grows to fill the window. The page is told nothing, and nothing is left in it.
const own = new WeakMap();                   // the cursor the page itself gives a picture
const ROOM = 24;                             // paper left around a drawing
const LINKED = 'a[href],button,[role=button],label,summary,input,select,dialog';
let pulled = null, chip = null, away = null, serial = 0;
const isDrawing = el => el instanceof SVGSVGElement;
function sizable(el) { const r = el.getBoundingClientRect(); return r.width >= 64 && r.height >= (el instanceof HTMLAudioElement ? 20 : 48); }
function mediaAt(el) {
  if (!(el instanceof Element) || writing() || document.fullscreenElement) return null;
  const top = el instanceof HTMLImageElement || el instanceof HTMLMediaElement || el instanceof HTMLCanvasElement ? el : outer(el.closest('svg'));
  return top && sizable(top) && !top.closest('.notebar,nav,dialog') && !(isDrawing(top) && top.closest(LINKED)) ? top : null;
}
function outer(svg) { for (let up; svg && (up = svg.parentElement && svg.parentElement.closest('svg'));) svg = up; return svg; }
// A link to a paper carries the paper, a small picture of it inside the link or not. The window looks up which file, as for a picture.
const PAPER = /\.(pdf|docx?|xlsx?|pptx?|od[tsp]|epub)$/i;
function paperAt(el) {
  const a = el instanceof Element && !writing() && el.closest('a[href]');
  if (!a || typeof a.href !== 'string') return null;
  try { const u = new URL(a.href); return PAPER.test(u.pathname) && (u.protocol === 'file:' || u.host === location.host) ? a : null; } catch (e) { return null; }
}
// The film's own controls keep their presses.
const onControls = (el, e) => el instanceof HTMLAudioElement || (el instanceof HTMLVideoElement && el.controls && e.clientY > el.getBoundingClientRect().bottom - 84);

function send(key, type, base64) {
  const size = 400000, of = Math.ceil(base64.length / size);
  for (let n = 0; n < of; n++) tell('bytes', { key, n, of, type, part: base64.slice(n * size, (n + 1) * size) });
}
const base64 = blob => new Promise((yes, no) => { const r = new FileReader(); r.onload = () => yes(r.result.slice(r.result.indexOf(',') + 1)); r.onerror = no; r.readAsDataURL(blob); });
const PAINT = ['fill', 'fill-opacity', 'fill-rule', 'stroke', 'stroke-width', 'stroke-opacity', 'stroke-dasharray', 'stroke-dashoffset', 'stroke-linecap', 'stroke-linejoin', 'opacity', 'color', 'font-family', 'font-size', 'font-weight',
  'font-style', 'font-variant', 'letter-spacing', 'word-spacing', 'text-anchor', 'text-transform', 'text-decoration', 'dominant-baseline', 'display', 'visibility', 'transform', 'transform-origin', 'transform-box', 'paint-order', 'filter',
  'stop-color', 'stop-opacity', 'clip-path', 'mask', 'marker-start', 'marker-mid', 'marker-end', 'mix-blend-mode', 'white-space'];
function ground(el) {
  for (; el; el = el.parentElement) {
    const c = getComputedStyle(el).backgroundColor, m = c.match(/[\d.]+/g) || [];
    if (!/^(transparent|rgba\(0, 0, 0, 0\))$/.test(c) && (m.length < 4 || +m[3] > 0.9)) return c;
  }
  return ART.kind === 'markdown' ? ART.theme.background : '#ffffff';
}
// A drawing is lines in the page, not a file. Copied with the colours and letters it has here, and drawn large.
async function drawing(svg) {
  const r = svg.getBoundingClientRect(), copy = svg.cloneNode(true), from = [svg, ...svg.querySelectorAll('*')], to = [copy, ...copy.querySelectorAll('*')];
  from.forEach((el, i) => {
    const s = getComputedStyle(el), words = el.closest('foreignObject') ? [...s] : PAINT;
    to[i].setAttribute('style', words.map(p => `${p}:${s.getPropertyValue(p)}`).join(';'));
  });
  const scale = Math.min(4, Math.max(2, 2400 / r.width), 8000 / Math.max(r.width, r.height)), pad = ROOM;
  if (!copy.getAttribute('viewBox')) copy.setAttribute('viewBox', `0 0 ${r.width} ${r.height}`);
  copy.setAttribute('width', r.width * scale); copy.setAttribute('height', r.height * scale); copy.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
  copy.style.transform = 'none'; copy.style.opacity = 1;
  const img = new Image(); img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(new XMLSerializer().serializeToString(copy));
  await img.decode();
  const c = document.createElement('canvas'); c.width = (r.width + pad * 2) * scale; c.height = (r.height + pad * 2) * scale;
  const x = c.getContext('2d'); x.fillStyle = ground(svg); x.fillRect(0, 0, c.width, c.height); x.drawImage(img, pad * scale, pad * scale);
  return c;
}
const png = canvas => new Promise(yes => canvas.toBlob(yes, 'image/png'));
async function grab(el) {
  const key = 'm' + ++serial, at = el.currentSrc || el.src || (el.querySelector && (el.querySelector('source') || {}).src) || '';
  tell('grab', { key });
  try {
    if (el instanceof HTMLAnchorElement) tell('file', { key, url: el.href });
    else if (isDrawing(el)) send(key, 'image/png', await base64(await png(await drawing(el))));
    else if (el instanceof HTMLCanvasElement) send(key, 'image/png', await base64(await png(el)));
    else if (/^data:/.test(at)) { const m = at.match(/^data:([^;,]*)((?:;[^,]*)?),([^]*)$/); send(key, m[1], /;base64/.test(m[2]) ? m[3] : btoa(unescape(encodeURIComponent(decodeURIComponent(m[3]))))); }
    else if (/^blob:/.test(at)) { const b = await (await fetch(at)).blob(); send(key, b.type, await base64(b)); }
    else tell('file', { key, url: at });
  } catch (e) { tell('lost', { key }); }
  return key;
}
function press(el, e, now) { pulled = { el, x: e.clientX, y: e.clientY, gone: !!now, key: null }; const mine = pulled; grab(el).then(() => 0); mine.key = 'm' + serial; if (now) tell('drag', { key: mine.key }); }

addEventListener('pointerdown', e => {
  if (!e.isTrusted || e.button !== 0) return;
  pulled = null;
  const paper = paperAt(e.composedPath()[0]);
  if (paper) return press(paper, e);
  const el = mediaAt(e.composedPath()[0]);
  if (el && !isDrawing(el) && !(el instanceof HTMLCanvasElement) && !onControls(el, e)) press(el, e);
}, { capture: true, passive: true });
addEventListener('pointermove', e => {
  if (pulled && !pulled.gone && e.isTrusted && e.buttons & 1 && Math.hypot(e.clientX - pulled.x, e.clientY - pulled.y) > 6) { pulled.gone = true; tell('drag', { key: pulled.key }); }
}, { capture: true, passive: true });
addEventListener('dragstart', e => { if (pulled && e.isTrusted) { e.preventDefault(); if (!pulled.gone) { pulled.gone = true; tell('drag', { key: pulled.key }); } } }, true);
for (const what of ['pointerup', 'pointercancel']) addEventListener(what, e => { if (e.isTrusted) tell('dropped'); }, { capture: true, passive: true });

// Where the picture itself is drawn: inside its border, and inside its box when it is fitted there.
function spotOf(el) {
  const r = el.getBoundingClientRect(), s = getComputedStyle(el), n = k => parseFloat(s[k]) || 0;
  let x = r.left + n('borderLeftWidth') + n('paddingLeft'), y = r.top + n('borderTopWidth') + n('paddingTop');
  let w = r.right - n('borderRightWidth') - n('paddingRight') - x, h = r.bottom - n('borderBottomWidth') - n('paddingBottom') - y;
  const nw = el.naturalWidth || w, nh = el.naturalHeight || h;
  if (/contain|scale-down/.test(s.objectFit)) { const k = Math.min(w / nw, h / nh); x += (w - nw * k) / 2; y += (h - nh * k) / 2; w = nw * k; h = nh * k; }
  if (isDrawing(el)) { x -= ROOM; y -= ROOM; w += ROOM * 2; h += ROOM * 2; }
  return { x, y, w, h, seen: r.bottom > 0 && r.top < innerHeight };
}
function zoom(el) {
  if (el instanceof HTMLMediaElement) return;
  unzoom(); pulled = null;
  const look = { el, hide: null };
  away = look;
  grab(el); tell('zoom', { key: 'm' + serial, ...spotOf(el) });
}
const lift = () => { if (away && !away.hide) away.hide = away.el.animate([{ opacity: 0 }, { opacity: 0 }], { duration: 1e9 }); };  // it is in the window's hands now
const back = () => away && away.el.isConnected ? JSON.stringify(spotOf(away.el)) : '';
function unzoom() { if (away && away.hide) away.hide.cancel(); away = null; }

// ---- the gallery: , and . walk every picture and film on the page, in page order, round and round ----
// The list is made here, where the page can't reach, and each one is opened as a click opens it: the window looks up
// its file, and the page hears no path. A picture grows out of the page; a film fills the screen.
let shownLast = null;
const shelf = () => [...document.querySelectorAll('img,svg,canvas,video')].filter(el => !(isDrawing(el) && outer(el) !== el) && sizable(el) &&
  !el.closest('.notebar,nav,dialog') && !(isDrawing(el) && el.closest(LINKED)));
function gallery(by) {
  const all = shelf(), full = document.fullscreenElement;
  if (!all.length) return false;
  const now = away && away.el.isConnected ? away.el : full ? (full.tagName === 'VIDEO' ? full : full.querySelector('video')) : held && held === shownLast ? held : null;
  const at = all.indexOf(now), el = all[at < 0 ? (by > 0 ? 0 : all.length - 1) : (at + by + all.length) % all.length];
  const said = `${all.indexOf(el) + 1} / ${all.length}`, film = el instanceof HTMLVideoElement;
  if (now instanceof HTMLMediaElement && now !== el) now.pause();
  shownLast = el;
  if (film) {
    unzoom(); tell('shown', { said, film });
    if (full === el) return true;
    // A page may fill the screen only at a press made in it. From the cards, where the keys are the window's, the film
    // is brought into view with the keyboard on it instead, and F fills the screen.
    el.requestFullscreen().catch(() => { el.scrollIntoView({ block: 'center', behavior: 'instant' }); hold(el); tell('shown', { said: said + '  ·  F fills the screen', film }); });
    return true;
  }
  tell('shown', { said });
  const open = () => { el.scrollIntoView({ block: 'center', behavior: 'instant' }); hold(null); zoom(el); };
  if (full) { addEventListener('fullscreenchange', () => requestAnimationFrame(() => requestAnimationFrame(open)), { once: true }); document.exitFullscreen().catch(open); }
  else open();
  return true;
}
addEventListener('click', e => {
  const el = mediaAt(e.target);
  if (!e.isTrusted || e.button !== 0 || e.defaultPrevented || !el || !(el instanceof HTMLImageElement || isDrawing(el)) || el.closest(LINKED) || (pulled && pulled.gone)) return;
  if (!/^(auto|default|text|)$/.test(own.get(el) ?? getComputedStyle(el).cursor) || String(getSelection()) || (isDrawing(el) && !/^(auto|default|text|zoom-in)$/.test(getComputedStyle(e.target).cursor))) return;  // the page does something of its own with it
  zoom(el);
});
// A film pressed on its picture plays, and plays aloud. Pages often mute their films, and the sound button is small.
// Pressed while it already plays aloud, the press is the film's own, to pause it. Its control bar keeps its presses.
addEventListener('click', e => {
  const v = e.composedPath()[0];
  if (!e.isTrusted || e.button !== 0 || !(v instanceof HTMLVideoElement) || onControls(v, e) || (pulled && pulled.gone)) return;
  if (!v.paused && !v.ended && !v.muted && v.volume) return;
  setTimeout(() => { v.muted = false; if (!v.volume) v.volume = 1; if (v.paused || v.ended) v.play().catch(() => {}); });  // after the page's own handlers and the film's
}, true);

// The two small buttons on whatever the pointer is over: everything can be dragged by one, a drawing grows by the other.
for (const what of ['pointerover', 'pointermove']) addEventListener(what, e => {
  if (e.buttons || (what === 'pointermove' && chip) || (chip && e.composedPath().includes(chip.host))) return;
  const el = mediaAt(e.composedPath()[0]);
  if (chip && chip.el === el) return;
  if (chip) { chip.host.remove(); if (chip.look) chip.look.cancel(); chip = null; }
  if (!el) return;
  const t = ART.theme, host = document.createElement('hotiron-media'), root = host.attachShadow({ mode: 'closed' }), r = el.getBoundingClientRect(), sound = el instanceof HTMLAudioElement;
  host.style.cssText = `position:fixed;z-index:2147483646;left:${Math.max(4, r.left + (sound ? -4 : 8))}px;top:${Math.max(4, sound ? r.top - 30 : r.top + 8)}px`;
  root.innerHTML = `<style>div{display:flex;gap:5px}button{all:unset;box-sizing:border-box;width:28px;height:28px;border-radius:7px;display:grid;place-items:center;background:${t.background}e6;color:${t.foreground};border:1px solid ${t.accent}88;box-shadow:0 3px 12px #0008}
    button:hover{color:${t.accent};border-color:${t.accent}}.pull{cursor:grab}.grow{cursor:zoom-in}svg{width:15px;height:15px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}</style>
    <div><button class="pull" title="Drag it out, into any program"><svg viewBox="0 0 16 16"><path d="M8 2v9M4.5 7.5 8 11l3.5-3.5M2.5 13.5h11"/></svg></button>${el instanceof HTMLMediaElement ? '' : '<button class="grow" title="Fill the window (Z)"><svg viewBox="0 0 16 16"><path d="M9.5 2.5h4v4M13.5 2.5 9 7M6.5 13.5h-4v-4M2.5 13.5 7 9"/></svg></button>'}</div>`;
  root.querySelector('.pull').onpointerdown = d => { if (d.isTrusted && d.button === 0) { d.preventDefault(); d.stopPropagation(); press(el, d); } };
  const grow = root.querySelector('.grow'); if (grow) grow.onclick = c => { if (c.isTrusted) { c.stopPropagation(); zoom(el); } };
  own.set(el, own.get(el) ?? getComputedStyle(el).cursor);
  const free = (el instanceof HTMLImageElement || isDrawing(el)) && !el.closest(LINKED) && /^(auto|default|text|)$/.test(own.get(el));
  document.documentElement.append(host);
  chip = { el, host, look: free ? el.animate([{ cursor: 'zoom-in' }, { cursor: 'zoom-in' }], { duration: 1e9 }) : null };
}, { capture: true, passive: true });
function bare() { if (chip) { chip.host.remove(); if (chip.look) chip.look.cancel(); chip = null; } }
addEventListener('scroll', bare, { capture: true, passive: true });
addEventListener('pointerout', e => { if (!e.relatedTarget) bare(); }, { capture: true, passive: true });

// ---- where the time goes ----
// Seconds, only while the window is in front and somebody is there: a minute and a half without a touch stops the clock.
let lately = performance.now(), spent = {}, ticks = 0;
for (const what of ['pointermove', 'pointerdown', 'keydown', 'wheel', 'scroll']) addEventListener(what, () => { lately = performance.now(); }, { capture: true, passive: true });
const playing = () => [...document.querySelectorAll('video,audio')].some(m => !m.paused && !m.ended);
const add = (part, what, title, words) => { const p = spent[part] = spent[part] || { title, words, seen: 0, wrote: 0 }; p[what]++; };
function report() { if (Object.keys(spent).length) { tell('attend', { parts: spent }); spent = {}; } }
setInterval(() => {
  if (document.visibilityState === 'visible' && document.hasFocus() && (performance.now() - lately < 90000 || playing())) {
    add('', 'seen', document.title, 0);
    const on = layer ? layer.noting() : dialog() && ((document.getElementById('note-anchor') || {}).textContent || '').trim().replace(/^#/, '');
    if (on) add(on, 'wrote', layer ? layer.title(on) : (document.getElementById('note-title') || {}).textContent || '', 0);
    else if (layer) for (const p of layer.onScreen()) add(p.nid, 'seen', p.title, p.words);
  }
  if (++ticks % 20 === 0) report();
}, 1000);
document.addEventListener('visibilitychange', report);

// Leaving the page takes a press of the person's, not only a script's.
for (const what of ['pointerdown', 'keydown']) addEventListener(what, e => {
  if (!e.isTrusted || e.repeat) return;
  const a = e.composedPath().find(n => n.localName === 'a' || n.localName === 'area'), to = a && a.href ? String(a.href.baseVal || a.href) : '';
  tell('touch', { link: /^(https?|mailto):/i.test(to) && to.length < 8000 ? to : '' });  // the link as it stood when it was pressed, before the page's own scripts hear of it
}, { capture: true, passive: true });

// A saved brief stops file: links itself, because a served page can't follow them. Here they work.
// A brief made before its Sections panel could open upwards: opened low in the window it ran off the bottom, and one
// dragged while folded forgot its height. Mend both, with the title bar kept under the pointer. Newer panels say 2.
addEventListener('click', e => {
  const nav = e.target.closest && e.target.closest('.rail-fold') && e.target.closest('nav.sections[data-rail-float="1"]'), bar = nav && nav.querySelector('.rail-grip');
  if (!bar) return;
  const was = bar.getBoundingClientRect();
  setTimeout(() => {
    const shut = nav.classList.contains('rail-folded'), list = nav.querySelector('.rail-list');
    if (!shut && list && list.scrollHeight > list.clientHeight && nav.offsetHeight < 200) nav.style.height = '35vh';
    const r = nav.getBoundingClientRect();
    if (shut && nav.style.flexDirection) { nav.style.flexDirection = ''; nav.style.top = was.top + 'px'; }
    else if (!shut && r.bottom > innerHeight - 8 && was.top > innerHeight - was.bottom) {
      nav.style.flexDirection = 'column-reverse';
      nav.style.top = Math.max(8, was.bottom + 1 - r.height) + 'px';
    }
  });
}, true);
addEventListener('click', e => {
  if (!e.isTrusted || e.button) return;
  const a = e.composedPath().find(n => n.tagName === 'A' && n.hasAttribute('href'));
  if (!a) return;
  const raw = a.getAttribute('href');
  if (raw.startsWith('file:')) {
    e.preventDefault(); e.stopImmediatePropagation();
    tell('link', { url: a.href });
  }
}, true);

// ---- a passage brought forward is never left waiting on the page's clock ----
// The note box opens and closes with animations, and the passage goes home only when they end. A page that is
// slow to draw (a blur over all of it, a filter running on a picked card) can hold that clock still for minutes,
// and then the passage stays forward with its box clipped away. Each of those moves ends on the wall clock instead.
// And a finished animation that nothing holds can be cleared from memory while what it did stays: the page then can't
// find it to cancel, and every note box after it opens clipped to nothing until the page is loaded again. So each is
// held here while a passage is forward, and a box found clipped with nothing left to blame is shown.
const begun = new WeakMap(), moves = new Set();
let keeping = false, clipped = 0;
function keep() {
  keeping = !!document.querySelector('[data-fwd-el]');
  if (!keeping) return moves.clear();
  for (const el of document.querySelectorAll('[data-fwd-el], #d-note')) for (const a of el.getAnimations()) moves.add(a);
  requestAnimationFrame(keep);
}
setInterval(() => {
  if (!document.querySelector('[data-fwd-el]')) return;
  if (!keeping) keep();
  const box = document.querySelector('.fwd-stage > #d-note');
  clipped = box && !box.getAnimations().length && getComputedStyle(box).clipPath !== 'none' ? clipped + 1 : 0;
  if (clipped > 1) for (const p of ['clip-path', 'transform']) box.style.setProperty(p, 'none', 'important');  // two looks: a closing takes less
  const now = performance.now();
  for (const el of document.querySelectorAll('[data-fwd-el], #d-note')) for (const a of el.getAnimations()) {
    const t = a.effect && a.effect.getTiming(), lasts = t ? (+t.delay || 0) + (+t.duration || 0) : 0;
    if (a.animationName || a.transitionProperty || a.playState !== 'running' || !(lasts > 0 && lasts < 5000)) continue;  // a film's own time, the ring, a page's CSS
    if (!begun.has(a)) begun.set(a, now);
    else if (now - begun.get(a) > lasts + 400) a.finish();
  }
}, 200);

let layer = null;
// The window asks once a second for one frame, and hears how many have been drawn: a page that stopped drawing is woken (Reader.qml).
let beats = 0;
const up = then => document.readyState === 'loading' ? addEventListener('DOMContentLoaded', then) : then();
globalThis.hotiron = {
  pull: () => layer ? JSON.stringify(layer.state()) : '', hand: hand(), finish, writing, pasted, lift, back, unzoom, playing, report, gallery,
  beat: () => { requestAnimationFrame(() => { beats++; }); return beats; },
  rest: () => { report(); document.querySelectorAll('video,audio').forEach(m => m.pause()); },
};

if (ART.kind === 'plain' || ART.kind === 'markdown') {
  up(() => { layer = notesLayer(); });
}
up(() => requestAnimationFrame(() => tell('up')));

// What the window asks for when a hand is pointing. The page can't call this, and is never told where a hand is:
// it sees itself scroll, and a note being opened, as it does with a mouse.
function hand() {
  const boxOf = d => d && d.querySelector('textarea');
  // Briefs and older pages bring their own notes. The same three moves, worked through the page's own buttons.
  const kit = {
    part: el => { const n = el && el.closest('.notable'); return n && noteButton(n) ? n : null; },
    name: el => ({ nid: el.dataset.nid, title: el.dataset.ntitle || el.innerText.trim().slice(0, 72) }),
    open: el => { noteButton(el).click(); return !!boxOf(dialog()); },
    box: () => boxOf(dialog()),
    keep: () => { const d = dialog(); boxOf(d).dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', ctrlKey: true, bubbles: true, cancelable: true })); d.close(); },
    shut: () => dialog().close(),
  };
  const notes = () => layer ? layer.hand : KIT ? kit : null;
  const known = new Map();   // what has been lit, by name
  const shown = el => { const r = el.getBoundingClientRect(), a = notes().name(el); known.set(a.nid, el); return { id: a.nid, title: a.title, x: r.x, y: r.y, w: r.width, h: r.height }; };
  let far = null, sought = 0;
  let last = null, held = null, want = 0, gone = 0, glide = 0;
  // The passage under a point, or the nearest one just beside it: between two paragraphs there is always one meant.
  const near = (x, y) => {
    for (const dy of [0, 14, -14, 34, -34, 60, -60, 110, -110, 170, -170]) for (const dx of [0, innerWidth / 2 - x, -60, 60]) {
      const el = notes().part(document.elementFromPoint(x + dx, y + dy));
      if (el) return el;
    }
    // Far from everything, as under a short page: the nearest one in sight, worked out four times a second.
    if (performance.now() - sought > 250) {
      sought = performance.now();
      const off = r => Math.hypot(Math.max(r.left - x, 0, x - r.right), Math.max(r.top - y, 0, y - r.bottom) * 2);
      far = parts().map(el => [el, el.getBoundingClientRect()]).filter(([, r]) => inView(r)).map(([el, r]) => [el, off(r)]).sort((a, b) => a[1] - b[1]).map(([el]) => el)[0] || null;
    }
    return far;
  };
  const scroller = el => {
    for (; el && el !== document.body && el !== document.documentElement; el = el.parentElement)
      if (el.scrollHeight > el.clientHeight + 4 && /auto|scroll/.test(getComputedStyle(el).overflowY)) return el;
    return document.scrollingElement || document.documentElement;
  };
  const by = px => held.scrollBy({ top: px, behavior: 'instant' });
  const stop = () => { cancelAnimationFrame(glide); glide = 0; };
  return {
    /** The passage there. A little past its edge still counts as on it, so the light doesn't flicker between two. */
    at(x, y) {
      if (!notes()) return null;
      const here = notes().part(document.elementFromPoint(x, y));
      if (here && last && last !== here && last.contains(here)) { last = here; return shown(here); }
      if (last && last.isConnected) { const r = last.getBoundingClientRect(); if (r.height < innerHeight / 2 && x > r.x - 40 && x < r.right + 40 && y > r.y - 9 && y < r.bottom + 9) return shown(last); }
      last = near(x, y);
      return last && shown(last);
    },
    where() {
      if (!last || !last.isConnected) return null;
      const b = layer && layer.hand.box(), r = b && b.closest('.card').getBoundingClientRect();
      return { ...shown(last), box: r ? { x: r.x, y: r.y, w: r.width, h: r.height } : null };
    },
    choose(id) { const el = known.get(id); if (el && el.isConnected) last = el; return !!last && last === el; },
    open() { return !!last && last.isConnected && notes().open(last); },
    // ---- pulling the page ----
    grab(x, y) { stop(); held = scroller(document.elementFromPoint(x, y)); want = gone = 0; },
    pull(px) {
      want += px;
      // Thirty looks a second, sixty or more pictures: each step is spread over the pictures until the next look.
      const step = () => { const d = want - gone; glide = 0; if (Math.abs(d) < .3) return; const n = Math.abs(d) < 1.5 ? d : d * .45; by(-n); gone += n; glide = requestAnimationFrame(step); };
      if (!glide) step();
    },
    let(v) {
      stop(); if (want !== gone) by(gone - want);
      let t = performance.now();
      const step = now => { const dt = Math.min(50, now - t); t = now; v *= Math.exp(-dt / 420); if (Math.abs(v) < 30) { glide = 0; return; } by(-v * dt / 1000); glide = requestAnimationFrame(step); };
      if (v) glide = requestAnimationFrame(step);
    },
    /** The hand wakes: the page stands still, and the passage the keys were on lets go, so one is lit and not two. */
    wake() { stop(); hold(null); },
    // ---- the note that is open ----
    busy: () => !!(notes() && notes().box()),
    say(words) {
      const b = notes() && notes().box(); if (!b) return false;
      b.value = [b.value.trim(), words].filter(Boolean).join(' '); b.dispatchEvent(new Event('input', { bubbles: true })); b.focus({ preventScroll: true });
      return true;
    },
    keep() { const b = notes() && notes().box(); if (!b || !b.value.trim() || pasting.size) return false; notes().keep(); return true; },  // a picture still coming in waits for it
    drop() { const b = notes() && notes().box(); if (!b) return; b.value = ''; b.dispatchEvent(new Event('input', { bubbles: true })); notes().shut(); },
  };
}

function notesLayer() {
  const PARTS = [['h1,h2,h3,h4,h5,h6', 'h'], ['figure', 'fig'], ['table', 'table'], ['pre', 'code'], ['blockquote', 'quote'],
    ['li', 'li'], ['dt,dd', 'term'], ['video', 'video'], ['audio', 'audio'], ['img,canvas,svg', 'img'], ['iframe', 'frame'], ['p', 'p'], ['section,article,aside', 'part']];
  const ALL = PARTS.map(p => p[0]).join(',');
  const DRAFT = 'hotiron-draft:';
  const PLAIN_ID = /^[^\s\p{C}[\]]{1,120}$/u;
  const notes = structuredClone(ART.notes || {});  // as the file holds them: what the page shows in its own block may not be yours
  const named = new Map(), taken = new Set();
  const tidy = s => (s || '').replace(/\s+/g, ' ').trim();
  const cut = (s, n) => s.length > n ? s.slice(0, n - 1) + '…' : s;
  const slug = s => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').split('-').slice(0, 4).join('-').slice(0, 44) || 'x';

  function name(el) {
    if (named.has(el)) return named.get(el);
    const pre = PARTS.find(p => el.matches(p[0]))[1];
    const words = tidy(/^(h|li|term|p|quote|code|table)$/.test(pre) ? el.innerText : (el.querySelector('figcaption,h1,h2,h3,h4,title') || {}).textContent
      || el.getAttribute('aria-label') || el.alt || (el.currentSrc || el.src || '').split('/').pop() || el.innerText);
    // An id is the page's own words, and it names the passage in what your agent reads: one line of ordinary characters, or
    // the passage is named here. One that already carries a note of yours keeps it.
    let nid = el.id && !taken.has(el.id) && (PLAIN_ID.test(el.id) || Object.hasOwn(notes, el.id)) ? el.id : '';
    for (let n = 1, base = pre + '-' + slug(words); !nid || taken.has(nid); n++) nid = n === 1 ? base : base + '-' + n;
    taken.add(nid);
    const at = el.closest('[data-line]');
    const a = { nid, title: cut(words, 72) || pre, el, ...(at ? { line: +at.dataset.line } : {}) };
    named.set(el, a);
    return a;
  }
  const real = el => { const r = el.getBoundingClientRect(); return r.width > 8 && r.height > 8; };
  // Named in the page's order, so a repeated passage keeps its number from one visit to the next.
  document.querySelectorAll(ALL).forEach(el => { if (!el.closest('svg') || el.tagName === 'svg') name(el); });
  function partAt(node) {
    let el = node && node.nodeType === 1 ? node : node && node.parentElement;
    el = el && el.closest(ALL);
    // A picture inside a figure, a paragraph inside a list item: the note goes on the whole.
    for (let up; el && (up = el.parentElement && el.parentElement.closest('figure,li,blockquote,table,pre,svg')) && up !== el;) el = up;
    return el && el !== host && real(el) ? el : null;
  }

  const host = document.createElement('hotiron-notes');
  host.style.cssText = 'all:initial;position:absolute;top:0;left:0;width:0;height:0;z-index:2147483647';
  const root = host.attachShadow({ mode: 'closed' });
  const t = ART.theme;
  root.innerHTML = `<style>
    :host{--bg:${t.lighter_background || t.background};--fg:${t.foreground};--ac:${t.accent};--dim:color-mix(in srgb,var(--fg) 72%,var(--bg))}
    *{box-sizing:border-box;font:500 13px/1.45 system-ui,sans-serif}
    .tab{position:absolute;display:flex;align-items:center;justify-content:center;min-width:26px;height:26px;padding:0 7px;border:0;border-radius:13px;
      background:var(--ac);color:${t.background};font-weight:700;cursor:pointer;box-shadow:0 2px 8px #0006}
    [hidden]{display:none!important}.tab:hover{filter:brightness(1.12)}
    .bar{position:absolute;width:3px;border-radius:2px;background:var(--ac);pointer-events:none}
    .card{position:absolute;width:min(420px,calc(100vw - 24px));padding:14px;border-radius:10px;background:var(--bg);color:var(--fg);
      border:1px solid color-mix(in srgb,var(--ac) 55%,transparent);box-shadow:0 12px 40px #000a}
    .on{color:var(--dim);margin:0 0 8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    textarea{width:100%;min-height:84px;resize:vertical;padding:9px;border-radius:7px;border:1px solid var(--dim);background:${t.background};color:var(--fg);font-size:15px;outline:0}
    textarea:focus{border-color:var(--ac)}
    ul{list-style:none;margin:0 0 10px;padding:0;max-height:200px;overflow:auto}li{padding:7px 0;border-bottom:1px solid color-mix(in srgb,var(--dim) 40%,transparent);display:flex;gap:8px;white-space:pre-wrap;overflow-wrap:anywhere}
    li span{flex:1}li button{border:0;background:none;color:var(--dim);cursor:pointer}li button:hover{color:${t.red}}
    .row{display:flex;justify-content:space-between;align-items:center;margin-top:9px;color:var(--dim)}
    .go{border:0;border-radius:7px;padding:7px 14px;background:var(--ac);color:${t.background};font-weight:700;cursor:pointer}
  </style><div id="marks"></div><button class="tab" id="hover" hidden title="Add a note">+</button>`;
  document.documentElement.append(host);
  const marks = root.getElementById('marks'), hover = root.getElementById('hover');
  let over = null, quote = '', card = null, noting = '', commit = null;

  const spot = el => { const r = el.getBoundingClientRect(); return { x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height }; };
  const tabAt = p => `left:${Math.max(scrollX + 2, p.x - 34)}px;top:${p.y - 2}px`;

  function paint() {
    marks.replaceChildren();
    for (const a of named.values()) {
      const n = (notes[a.nid] || []).length;
      if (!n || !a.el.isConnected || !real(a.el)) continue;
      const p = spot(a.el), bar = document.createElement('div'), tab = document.createElement('button');
      bar.className = 'bar'; bar.style.cssText = `left:${Math.max(scrollX, p.x - 6)}px;top:${p.y}px;height:${p.h}px`;
      tab.className = 'tab has'; tab.style.cssText = tabAt(p); tab.textContent = n; tab.title = n + (n === 1 ? ' note' : ' notes');
      tab.onclick = () => open(a, '');
      marks.append(bar, tab);
    }
  }
  let due = 0;
  const repaint = () => { if (!due) due = requestAnimationFrame(() => { due = 0; paint(); if (over && !hover.hidden) hover.style.cssText = tabAt(spot(over)); }); };
  addEventListener('resize', repaint); addEventListener('load', repaint, true);
  document.addEventListener('scroll', e => { if (e.target !== document) repaint(); }, true);
  new ResizeObserver(repaint).observe(document.documentElement);

  addEventListener('pointermove', e => {
    if (card || e.buttons || e.composedPath().includes(host)) return;
    const el = partAt(e.target);
    // Crossing the gap to the button must not take the button away.
    if (!el || el === over) return;
    over = el; hover.hidden = !!(notes[name(el).nid] || []).length; hover.style.cssText = tabAt(spot(el));
  }, { passive: true });
  document.addEventListener('pointerup', e => {
    if (card || e.composedPath().includes(host)) return;
    setTimeout(() => {
      const s = getSelection(), words = tidy(String(s));
      const el = words.length > 1 && s.rangeCount ? partAt(s.getRangeAt(0).startContainer) : null;
      quote = el ? words : '';
      if (!el) return;
      const r = s.getRangeAt(0).getBoundingClientRect();
      over = el; hover.hidden = false; hover.style.cssText = `left:${r.right + scrollX + 6}px;top:${r.top + scrollY - 4}px`;
    });
  });
  hover.onpointerdown = e => e.preventDefault();  // keep the selection
  hover.onclick = () => { if (over) open(name(over), quote); };

  const draft = (nid, text) => { try { text === undefined ? 0 : text ? localStorage.setItem(DRAFT + nid, text) : localStorage.removeItem(DRAFT + nid); return localStorage.getItem(DRAFT + nid) || ''; } catch { return ''; } };
  function shut() { if (card) { card.remove(); card = null; noting = ''; commit = null; hover.hidden = true; over = null; quote = ''; getSelection().removeAllRanges(); paint(); } }
  function open(a, said) {
    if (card) card.remove();
    card = document.createElement('div'); card.className = 'card'; hover.hidden = true;
    const p = spot(a.el), h = 190 + (notes[a.nid] || []).length * 34;
    const below = p.y + Math.min(p.h, innerHeight * .5) + 8;
    const y = below + h > scrollY + innerHeight ? Math.max(scrollY + 12, scrollY + innerHeight - h - 24) : below;
    card.style.cssText = `left:${Math.min(Math.max(scrollX + 12, p.x), scrollX + innerWidth - 440)}px;top:${y}px`;
    const on = document.createElement('p'); on.className = 'on'; on.textContent = said ? '“' + said + '”' : a.title;
    const list = document.createElement('ul'), box = document.createElement('textarea'), row = document.createElement('div'), go = document.createElement('button'), hint = document.createElement('span');
    const fill = () => { list.replaceChildren(...(notes[a.nid] || []).map(n => {
      const li = document.createElement('li'), s = document.createElement('span'), x = document.createElement('button');
      s.textContent = n.text; x.textContent = 'remove';
      x.onclick = () => { notes[a.nid] = notes[a.nid].filter(m => m !== n); if (!notes[a.nid].length) delete notes[a.nid]; fill(); paint(); tell('pull'); };
      li.append(s, x); return li; })); list.hidden = !list.children.length; };
    fill();
    box.placeholder = 'Your note'; box.value = draft(a.nid);
    box.oninput = () => draft(a.nid, box.value);
    const add = () => {
      const text = box.value.trim(); if (!text) return;
      (notes[a.nid] = notes[a.nid] || []).push({ text: said ? `“${cut(said, 300)}”: ${text}` : text, title: a.title, ts: new Date().toISOString().slice(0, 16).replace('T', ' ') });
      draft(a.nid, ''); shut(); tell('pull');
    };
    card.addEventListener('paste', e => paste(e, box), true);
    noting = a.nid; commit = add;
    card.addEventListener('keydown', e => {
      e.stopPropagation();
      if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); add(); }
      if (e.key === 'Escape') { e.preventDefault(); shut(); }
    });
    row.className = 'row'; go.className = 'go'; go.textContent = 'Add note'; hint.textContent = 'Ctrl+Enter adds · Esc closes'; go.onclick = add;
    row.append(hint, go); card.append(on, list, box, row); root.append(card); box.focus({ preventScroll: true });
  }
  document.addEventListener('pointerdown', e => { if (card && !e.composedPath().includes(host) && !draftOpen()) shut(); }, true);
  const draftOpen = () => card && card.querySelector('textarea').value.trim();
  paint();

  return {
    busy: () => !!card,
    open: el => open(name(el), ''),
    finish: () => { if (card) { commit(); shut(); } },
    noting: () => noting,
    title: nid => ([...named.values()].find(a => a.nid === nid) || {}).title || '',
    parts: () => [...named.keys()].filter(el => el.isConnected && partAt(el) === el && !/^(SECTION|ARTICLE|ASIDE)$/.test(el.tagName)),
    onScreen: () => [...named].filter(([el]) => el.isConnected && partAt(el) === el).map(([el, a]) => [a, el.getBoundingClientRect(), el])
      .filter(([, r]) => r.bottom > 0 && r.top < innerHeight && r.height < innerHeight * 2).map(([a, , el]) => { a.words ??= tidy(el.textContent).split(' ').filter(Boolean).length; return a; }),
    hand: { part: partAt, name, open: el => { open(name(el), ''); return true; }, box: () => card && card.querySelector('textarea'), keep: () => commit(), shut },
    state: () => ({ notes, concurs: {}, label: ART.name, anchors: [...named.values()].map(({ nid, title, line }) => ({ nid, title, ...(line ? { line } : {}) })) }),
  };
}
