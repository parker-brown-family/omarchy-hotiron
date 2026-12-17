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
  const at = all.indexOf(held), here = at >= 0 && inView(held.getBoundingClientRect());
  const next = here ? all[(at + by + all.length) % all.length] : onScreen(all) || all[0];
  hold(next);
  const r = next.getBoundingClientRect();
  if (r.top < 60 || r.bottom > innerHeight - 60)
    scrollTo({ top: scrollY + r.top - (r.height > innerHeight * .7 ? 70 : (innerHeight - r.height) / 2), behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' });
}
function write() {
  if (!held || !held.isConnected || !inView(held.getBoundingClientRect())) hold(onScreen(parts()));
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

addEventListener('keydown', e => {
  if (!e.isTrusted || e.altKey || e.metaKey) return;
  const el = e.composedPath()[0];
  if (pasting.size && writing() && e.key === 'Enter' && e.ctrlKey) { e.preventDefault(); e.stopImmediatePropagation(); return; }  // its picture isn't in yet
  if (typing(el) || writing() || document.fullscreenElement) return;
  const take = () => { e.preventDefault(); e.stopImmediatePropagation(); };
  if (e.key === 'Tab' && !e.ctrlKey) { take(); step(e.shiftKey ? -1 : 1); }
  else if (e.key === 'Enter' && e.ctrlKey && !e.shiftKey) { take(); if (!e.repeat) write(); }
  else if (e.ctrlKey || e.repeat) return;
  else if (e.key === '/') { take(); tell('find'); }
  else if (e.key === '?') { take(); tell('keys'); }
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
for (const what of ['pointerdown', 'keydown']) addEventListener(what, e => { if (e.isTrusted && !e.repeat) tell('touch'); }, { capture: true, passive: true });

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

let layer = null;
const up = then => document.readyState === 'loading' ? addEventListener('DOMContentLoaded', then) : then();
globalThis.hotiron = {
  pull: () => layer ? JSON.stringify(layer.state()) : '', finish, pasted, playing, report,
  rest: () => { report(); document.querySelectorAll('video,audio').forEach(m => m.pause()); },
};

if (ART.kind === 'plain' || ART.kind === 'markdown') {
  up(() => { layer = notesLayer(); });
}
up(() => requestAnimationFrame(() => tell('up')));

function notesLayer() {
  const PARTS = [['h1,h2,h3,h4,h5,h6', 'h'], ['figure', 'fig'], ['table', 'table'], ['pre', 'code'], ['blockquote', 'quote'],
    ['li', 'li'], ['dt,dd', 'term'], ['video', 'video'], ['audio', 'audio'], ['img,canvas,svg', 'img'], ['iframe', 'frame'], ['p', 'p'], ['section,article,aside', 'part']];
  const ALL = PARTS.map(p => p[0]).join(',');
  const DRAFT = 'hotiron-draft:';
  const notes = (() => { try { return JSON.parse(document.getElementById('report-notes').textContent || '{}'); } catch { return {}; } })();
  const named = new Map(), taken = new Set();
  const tidy = s => (s || '').replace(/\s+/g, ' ').trim();
  const cut = (s, n) => s.length > n ? s.slice(0, n - 1) + '…' : s;
  const slug = s => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').split('-').slice(0, 4).join('-').slice(0, 44) || 'x';

  function name(el) {
    if (named.has(el)) return named.get(el);
    const pre = PARTS.find(p => el.matches(p[0]))[1];
    const words = tidy(/^(h|li|term|p|quote|code|table)$/.test(pre) ? el.innerText : (el.querySelector('figcaption,h1,h2,h3,h4,title') || {}).textContent
      || el.getAttribute('aria-label') || el.alt || (el.currentSrc || el.src || '').split('/').pop() || el.innerText);
    let nid = el.id && !taken.has(el.id) ? el.id : '';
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
    state: () => ({ notes, concurs: {}, label: ART.name, anchors: [...named.values()].map(({ nid, title, line }) => ({ nid, title, ...(line ? { line } : {}) })) }),
  };
}
