// What Artifactory adds to a page, in a script world the page itself can't reach.
// Every page: Enter sends, links out are handed to the window.
// Plain and Markdown pages: the notes layer, drawn over the page and never in it.
// ART = { nonce, kind, name, theme } is set just above this file.
'use strict';
const tell = (what, more) => console.debug(ART.nonce + JSON.stringify({ what, ...more }));
const typing = el => !!el && (el.isContentEditable || /^(TEXTAREA|SELECT)$/.test(el.tagName) ||
  (el.tagName === 'INPUT' && !/^(button|checkbox|radio|submit|reset|range|color|file)$/i.test(el.type)));
// Controls of the notes kit keep the focus after a click; Enter still means send there.
const KIT = !/^(brief|kit)$/.test(ART.kind) ? '' : '.note-btn,.concur-zone,.option,.notebar,#notebar,nav.sections,dialog';

addEventListener('keydown', e => {
  if (!e.isTrusted || e.repeat || e.ctrlKey || e.altKey || e.metaKey || e.shiftKey) return;
  const el = e.composedPath()[0];
  if (typing(el) || document.querySelector('dialog[open]') || document.fullscreenElement) return;
  if (layer && layer.busy()) return;
  if (e.key === 'Enter') {
    // Whatever holds the focus keeps its Enter, an editor sealed inside a custom element too.
    const own = document.activeElement;
    if (own && own !== document.body && own !== document.documentElement && !(KIT && own.closest(KIT))) return;
    e.preventDefault(); e.stopImmediatePropagation();
    tell('send');
  } else if (e.key === 'Escape') setTimeout(() => { if (!e.defaultPrevented) tell('escape'); });
}, true);

// Leaving the page takes a press of the person's, not only a script's.
for (const what of ['pointerdown', 'keydown']) addEventListener(what, e => { if (e.isTrusted && !e.repeat) tell('touch'); }, { capture: true, passive: true });

// A saved brief stops file: links itself, because a served page can't follow them. Here they work.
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
globalThis.artifactory = { pull: () => layer ? JSON.stringify(layer.state()) : '' };

if (ART.kind === 'plain' || ART.kind === 'markdown') {
  up(() => { layer = notesLayer(); });
}
up(() => requestAnimationFrame(() => tell('up')));

function notesLayer() {
  const PARTS = [['h1,h2,h3,h4,h5,h6', 'h'], ['figure', 'fig'], ['table', 'table'], ['pre', 'code'], ['blockquote', 'quote'],
    ['li', 'li'], ['dt,dd', 'term'], ['video', 'video'], ['audio', 'audio'], ['img,canvas,svg', 'img'], ['iframe', 'frame'], ['p', 'p'], ['section,article,aside', 'part']];
  const ALL = PARTS.map(p => p[0]).join(',');
  const DRAFT = 'artifactory-draft:';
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

  const host = document.createElement('artifactory-notes');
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
  let over = null, quote = '', card = null;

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
  function shut() { if (card) { card.remove(); card = null; hover.hidden = true; over = null; quote = ''; getSelection().removeAllRanges(); paint(); } }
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
    state: () => ({ notes, concurs: {}, label: ART.name, anchors: [...named.values()].map(({ nid, title, line }) => ({ nid, title, ...(line ? { line } : {}) })) }),
  };
}
