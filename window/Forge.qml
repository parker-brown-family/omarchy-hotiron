import QtQuick
import QtQuick.Shapes
import QtQuick.Effects
import QtQuick3D
import QtQuick3D.Helpers
import QtQuick3D.Particles3D

// The strike: what sending looks like. The window lies down as a pane of glass, an anvil drops on it, the iron is struck,
// the glass shatters into the wallpaper and welds back as the next page. Worked out in docs/plans/strike, where
// strike.html draws the first version of the same beats; every frame here is a function of t and the settings.
// Loaded only where Qt Quick 3D is installed: without it the window keeps its card (Main.qml).
Item {
  id: root
  property var win
  property Item stage                       // the window's own parts, drawn into the glass
  property var news: null                   // the answer to the send, once it has come
  property real t: 0
  property var tl: null
  property bool running: false
  property bool waiting: false              // sent, and no answer yet: the hammer waits over the iron
  property bool skipped: false
  readonly property var cfg: (win && win.model && win.model.strike) || ({})
  readonly property bool failed: !!tl && tl.cold
  property bool gone: false                 // the next page has been asked for
  signal away()                             // the glass is gone: open the next page under it
  signal done(var news)                     // over: anything but a delivery keeps its card
  signal tired()                            // no answer yet, and the window is given back without one
  readonly property real patience: 2        // how long the hammer waits for the answer, in the strike's own seconds
  property bool warming: false
  // "plastic": the same strike as a moulded toy, under hard lamps.
  readonly property bool plastic: cfg.look === "plastic"
  visible: running && !skipped || warming
  // The first frame of a scene compiles its shaders, which took half a second on the test screen. So it is drawn once,
  // small and just off the window's left edge, soon after the window opens, and the first send starts at once.
  // Off the edge it is still drawn; begin() puts it back. Small is no less than 256 by 160: the glow halves its buffers
  // six times, and at 64 by 40 the last came out 0 pixels high, which kills the window on OpenGL ES (NVIDIA on Wayland).
  // Counted from when the window hands itself over, which a busy machine can delay past the time below.
  Timer { interval: 1500; running: !!root.win && !!root.stage; onTriggered: if (!root.running) { root.tl = root.timeline("good", 0); root.build(); root.warming = true; root.draw(1.7); view3d.x = -view3d.width; cool.start() } }
  Timer { id: cool; interval: 400; onTriggered: { root.warming = false; if (!root.running) root.tl = null } }
  focus: running

  // The person sent: the window lies down and the anvil and the iron come at once, whatever the answer will be.
  function begin() {
    cool.stop(); warming = false; look()
    tl = timeline("waiting", 0); build()
    frozen.scheduleUpdate()
    news = null; gone = false; skipped = false; waiting = true; running = true; t = 0; started = Date.now()
    draw(0)                                 // the first frame drawn is the window, never the props where they were left
    forceActiveFocus()
  }
  // The answer decides the blows: a tap and the swing that breaks it for a delivery, one dull tap when the notes did not go,
  // none while they wait.
  // null: the window could not tell, so the window just stands back up.
  function answer(n) {
    if (!running) return
    news = n; waiting = false
    var p = pk(), rest = tl.hammer[1] + .04 * p, kind = !n ? "none" : n.state === "delivered" ? "good" : n.state === "waiting" || n.state === "unknown" ? "none" : "dud"
    tl = timeline(kind, Math.max(0, t - rest) / p); build(true)
    if (skipped) return finish()
  }
  // The answer is slow, or will never come: the anvil lifts and the window stands back up. What the send comes to is told later.
  function tire() { tired(); answer(null) }
  function skip() { if (!running) return; skipped = true; if (!waiting) finish() }
  // The notes never left: the anvil goes at once, and the window says why.
  function cancel() { if (!running) return; news = null; skipped = true; finish() }
  function finish() {
    var n = news
    if (tl && tl.good && !gone) { gone = true; away() }
    running = false; waiting = false; tl = null
    done(n)
  }
  // Time is the clock on the wall, read each frame: a slow machine drops frames, and the strike still takes as long as it says.
  // One frame moves it on by a tenth of a second at most, so a window that stands still for a moment (the first strike's
  // buffers, a page loading under it) picks up where it stopped, and the blows it would have jumped are still struck.
  readonly property real stride: 0.1
  property double started: 0
  FrameAnimation { running: root.running; onTriggered: { var now = Date.now(); root.t += Math.min(root.stride, Math.max(0, now - root.started) / 1000) * root.rate(root.t); root.started = now
      if (root.waiting) { if (root.t >= root.patience) root.tire() } else if (root.tl && root.t >= root.tl.end) root.finish() } }
  onTChanged: if (running && !skipped && tl) draw(t)
  Keys.onPressed: function(e) { e.accepted = true; if (!e.isAutoRepeat) skip() }
  MouseArea { anchors.fill: parent; enabled: root.running; onPressed: root.skip(); onWheel: {} }

  // ---- the theme ----
  function mixc(a, b, k) { return Qt.rgba(a.r + (b.r - a.r) * k, a.g + (b.g - a.g) * k, a.b + (b.b - a.b) * k, 1) }
  function fade(c, a) { return Qt.rgba(c.r, c.g, c.b, a) }
  readonly property color white: Qt.rgba(1, 1, 1, 1)
  readonly property color acc: failed ? win.bad : win.hot
  readonly property color hotc: mixc(acc, white, 0.42)
  readonly property color whitec: mixc(acc, white, 0.8)
  readonly property color steelc: { var c = mixc(win.bg, win.hot, 0.28); return Qt.hsla(c.hslHue < 0 ? 0 : c.hslHue, Math.min(c.hslSaturation, 0.35), 0.27, 1) }

  // The toy wears the opposite of the theme's colour, so it never looks like the cracks, which wear the colour itself.
  // Notes that didn't arrive drain it.
  function toy(turn, sat, light) { var h = win.hot.hslSaturation < .12 ? .47 : win.hot.hslHue; return Qt.hsla((h + turn) % 1, failed ? sat * .1 : sat, failed ? light * .7 : light, 1) }
  readonly property color toyc: toy(.517, .84, .45)
  readonly property color toyDark: toy(.156, .72, .4)

  // ---- the timeline, as strike.html builds it ----
  function pk() { return 1 / (cfg.pace || 1) }    // pace is speed: 2 plays twice as fast, so every time is halved
  readonly property bool glitchy: cfg.words !== false && cfg.style !== "glow"
  // ---- how the hammer is swung. Times are at pace 1. It hangs at the top for `hang` of the swing, then drops, gathering
  // speed as the power `pow`; it stops dead, since the hot iron takes the energy (`give`), stays on it (`stay`), and comes up slowly.
  readonly property var strokes: ({
    drop: { hang: .6, pow: 2.4, up: .66, top: .12, give: .08, stay: .12 },
    rhythm: { hang: .3, pow: 2.2, up: .68, top: .12, give: .07, stay: .06, gaps: [.95, .95, 1.55], swings: [.45, .45, .6], ups: [.36, .44, .7] },
    whip: { hang: .68, pow: 1.7, up: .36, top: .6, whip: 3, give: .06, stay: .1 },
    meteor: { hang: .66, pow: 2.6, up: .74, top: .12, give: .08, stay: .2, slow: .07, hot: true }
  })
  readonly property var stroke: strokes[cfg.stroke] || strokes.drop
  // how fast the strike's own time runs: one stroke all but stops it while the hammer sinks into the iron
  function rate(t) {
    if (!tl || !tl.good || !stroke.slow) return 1
    var a = tl.smash - stroke.give * pk() - .003, b = tl.smash - .004
    return t < a ? 1 : t < b ? stroke.slow : stroke.slow + (1 - stroke.slow) * seg(t, b, b + .03)
  }
  function timeline(kind, hold) {
    var c = cfg, p = pk(), good = kind === "good"
    var lands = [0.40, 0.56, 0.67, 0.75].slice(0, c.clunks || 4), last = lands[lands.length - 1]
    var iron = [last - .03, last + .25], hammer = [iron[1] - .22, iron[1] + .2]
    // With more than one blow the first is a tap: the hammer is let fall on the iron to find the place. The rest are swings,
    // each lifted out of the rebound of the one before. A lone blow for a delivery is a swing, lifted from where the hammer waits.
    var st = stroke, n = good ? (st.gaps ? st.gaps.length + 1 : c.strikes || 2) : kind === "dud" ? 1 : 0, sw = c.swing || 1, gap = Math.max(c.gap || 2, sw + .2), drop = .3, rise = .5
    var first = hammer[1] + .04 + hold + (good && n === 1 ? rise + sw : drop), strikes = [], swings = [], ups = []
    if (kind === "waiting") first = 1e6
    for (var i = 0; i < n; i++) { strikes.push(i ? strikes[i - 1] + (st.gaps ? st.gaps[i - 1] : gap) : first); swings.push(st.gaps && i ? st.swings[i - 1] : sw); ups.push(st.gaps && i ? st.ups[i - 1] : st.up) }
    var smash = n ? strikes[n - 1] + (good ? st.give : 0) : hammer[1] + .04 + hold, r = (c.rebuild || 1.35) / 1.35, back0 = smash + (c.gone || .47)
    var x = { tilt: [.03, .28], fall: .06, lands: lands, iron: iron, hammer: hammer, strikes: strikes, smash: smash, swing: sw, swings: swings, drop: drop, rise: rise,
      s1: n ? strikes[0] : 1e6, s2: n >= 2 ? strikes[n - 2] : n ? smash : 1e6, word: glitchy ? [smash + .3, smash + .3 + (c.hold || 2.25)] : [smash + .18, smash + .18 + Math.max(.3, (c.gone || .47) + .08)],
      back: [back0, back0 + .36 * r, .26 * r], weld: [back0 + .57 * r, back0 + .97 * r], untilt: [back0 + .73 * r, back0 + 1.15 * r], end: back0 + 1.35 * r,
      lift: 1e6, away: smash + .1 }
    if (good) x.end = Math.max(x.end, x.word[1] + .04)  // the word stays until it has been read, over the weld
    if (kind === "waiting") { x.untilt = [1e6, 1e6]; x.end = 1e6; x.lift = 1e6; x.smash = 1e6; x.away = 1e6; x.word = [1e6, 1e6]; x.back = [1e6, 1e6, 1]; x.weld = [1e6, 1e6] }
    else if (!good) { x.lift = smash + .28; x.untilt = [smash + .4, smash + .85]; x.end = smash + 1.0; x.word = [1e6, 1e6]; x.back = [1e6, 1e6, 1]; x.weld = [1e6, 1e6]; x.smash = 1e6; x.away = 1e6 }
    var sc = function(v) { return Array.isArray(v) ? v.map(sc) : v >= 1e6 ? v : v * p }
    for (var k in x) x[k] = sc(x[k])
    x.ups = ups; x.good = good; x.cold = kind === "dud"; x.kind = kind
    return x
  }

  // ---- small maths ----
  function clamp(x, a, b) { return Math.min(b === undefined ? 1 : b, Math.max(a === undefined ? 0 : a, x)) }
  function seg(t, a, b) { return b > a ? clamp((t - a) / (b - a)) : (t >= b ? 1 : 0) }
  function eOutC(u) { return 1 - Math.pow(1 - u, 3) }
  function eInC(u) { return u * u * u }
  function eInOutC(u) { return u < .5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2 }
  function eInOutS(u) { return u * u * (3 - 2 * u) }
  function eOutBack(u, s) { s = s === undefined ? 1.70158 : s; return 1 + (s + 1) * Math.pow(u - 1, 3) + s * Math.pow(u - 1, 2) }
  function imp(t, t0, k) { return t >= t0 ? Math.exp(-(t - t0) * k) : 0 }
  function hh(i, k) { var x = Math.sin(i * 127.1 + k * 311.7) * 43758.5453; return x - Math.floor(x) }
  function rng(seed) { return function() { seed |= 0; seed = seed + 0x6D2B79F5 | 0; var x = Math.imul(seed ^ seed >>> 15, 1 | seed); x = x + Math.imul(x ^ x >>> 7, 61 | x) ^ x; return ((x ^ x >>> 14) >>> 0) / 4294967296 } }

  // ---- the break pattern: rays and rings round where the anvil lands, the same seed as the workshop ----
  readonly property real pw: 3.2
  readonly property real ph: 2.0
  readonly property var cc: ({ x: 0.18, y: -0.12 })
  readonly property real yaw: -0.32 * side
  readonly property var glass: makeGlass()
  function makeGlass() {
    var rnd = rng(20261217), R = function(a, b) { return a + (b - a) * rnd() }
    var HX = pw / 2, HY = ph / 2, C = cc, NRAY = 13, RADII = [0, 0.24, 0.46, 0.72, 1.02, 1.42, 2.0, 4.2]
    var ang = [], a0 = R(0, 6.28), j, k
    for (j = 0; j < NRAY; j++) ang.push(a0 + (j + R(-.3, .3)) * 2 * Math.PI / NRAY)
    var P = RADII.map(function(r, k) { return ang.map(function(a) { var rr = (k > 0 && k < RADII.length - 1) ? r * R(.86, 1.14) : r; return { x: C.x + rr * Math.cos(a), y: C.y + rr * Math.sin(a) } }) })
    function lerp(a, b, s) { return { x: a.x + (b.x - a.x) * s, y: a.y + (b.y - a.y) * s } }
    function dist(a, b) { return Math.hypot(a.x - b.x, a.y - b.y) }
    function clip(poly) {
      var out = poly, planes = [[1, 0, HX], [-1, 0, HX], [0, 1, HY], [0, -1, HY]]
      for (var q = 0; q < 4; q++) { var nx = planes[q][0], ny = planes[q][1], d = planes[q][2], inp = out; out = []
        for (var i = 0; i < inp.length; i++) { var a = inp[i], b = inp[(i + 1) % inp.length], da = nx * a.x + ny * a.y - d, db = nx * b.x + ny * b.y - d
          if (da <= 0) out.push(a)
          if ((da <= 0) !== (db <= 0)) out.push(lerp(a, b, da / (da - db))) }
        if (!out.length) return out }
      return out
    }
    function onBorder(a, b) { return (Math.abs(Math.abs(a.x) - HX) < 1e-4 && Math.abs(a.x - b.x) < 1e-4) || (Math.abs(Math.abs(a.y) - HY) < 1e-4 && Math.abs(a.y - b.y) < 1e-4) }
    function area(p) { var s = 0; for (var i = 0; i < p.length; i++) { var a = p[i], b = p[(i + 1) % p.length]; s += a.x * b.y - b.x * a.y } return s / 2 }
    var cells = []
    for (k = 0; k < RADII.length - 1; k++) for (j = 0; j < NRAY; j++) {
      var j2 = (j + 1) % NRAY, polys
      if (k === 0) polys = [[P[0][j], P[1][j], P[1][j2]]]
      else { var q4 = [P[k][j], P[k][j2], P[k + 1][j2], P[k + 1][j]]
        if (k >= 3 && rnd() < 0.8) { var f1 = R(.35, .65), f2 = R(.3, .7), m1 = lerp(q4[0], q4[1], f1), m2 = lerp(q4[3], q4[2], f2); polys = [[q4[0], m1, m2, q4[3]], [m1, q4[1], q4[2], m2]] }
        else polys = [q4] }
      for (var pi = 0; pi < polys.length; pi++) { var poly = clip(polys[pi].map(function(v) { return { x: v.x, y: v.y } }))
        if (poly.length < 3) continue
        if (area(poly) < 0) poly.reverse()
        if (Math.abs(area(poly)) < 1e-4) continue
        cells.push({ poly: poly, k: k, j: j }) }
    }
    var shards = []
    for (var ci = 0; ci < cells.length; ci++) {
      var cell = cells[ci], p = cell.poly, n = p.length, c = { x: 0, y: 0 }
      p.forEach(function(v) { c.x += v.x / n; c.y += v.y / n })
      var rel = { x: c.x - C.x, y: c.y - C.y }, rho = Math.hypot(rel.x, rel.y), dir = rho > 1e-3 ? { x: rel.x / rho, y: rel.y / rho } : { x: 1, y: 0 }
      var sp = R(.5, 1.5) * (1.3 - Math.min(rho, 1.6) * .3)
      shards.push({ poly: p, c: c, k: cell.k, rho: rho, phi: Math.atan2(rel.y, rel.x), dir: dir,
        border: p.map(function(a, i) { return onBorder(a, p[(i + 1) % n]) }),
        gap: R(.008, .022), sink: R(-.012, .004), wob: [R(-.05, .05), R(-.05, .05), R(-.02, .02)],
        v: [dir.x * sp, dir.y * sp, R(.05, .6)], spin: [R(-9, 9), R(-9, 9), R(-4, 4)], delay: Math.min(rho, 2) * 0.025, chipStage: null, chipJit: R(0, .05) })
    }
    shards.forEach(function(s) { if (Math.abs(s.c.x - C.x) < 0.75 && Math.abs(s.c.y - C.y) < 0.2) return
      if (s.k === 2 && rnd() < 0.35) s.chipStage = "s1"; else if ((s.k === 3 || s.k === 2) && rnd() < 0.3) s.chipStage = "s2" })
    // the cracks, each running outward from the middle
    function clipSeg(a, b) {
      var t0 = 0, t1 = 1, dx = b.x - a.x, dy = b.y - a.y, tests = [[-dx, a.x + HX], [dx, HX - a.x], [-dy, a.y + HY], [dy, HY - a.y]]
      for (var i = 0; i < 4; i++) { var pp = tests[i][0], qq = tests[i][1]
        if (Math.abs(pp) < 1e-9) { if (qq < 0) return null; continue }
        var r = qq / pp; if (pp < 0) { if (r > t1) return null; if (r > t0) t0 = r } else { if (r < t0) return null; if (r < t1) t1 = r } }
      if (t1 - t0 < 1e-4) return null
      return [{ x: a.x + dx * t0, y: a.y + dy * t0 }, { x: a.x + dx * t1, y: a.y + dy * t1 }]
    }
    var cracks = [], early = {}
    for (j = 0; j < NRAY; j++) if (rnd() < .65) early[j] = true
    var landPick = function() { return "land" + (1 + Math.floor(rnd() * 3)) }
    for (j = 0; j < NRAY; j++) for (k = 0; k < RADII.length - 1; k++) { var s1 = clipSeg(P[k][j], P[k + 1][j]); if (!s1) continue
      cracks.push({ a: s1[0], b: s1[1], stage: k <= 1 ? (early[j] ? "land0" : landPick()) : k <= 3 ? "s1" : k <= 5 ? "s2" : "smash", jit: R(0, .02) }) }
    for (k = 1; k < RADII.length - 1; k++) for (j = 0; j < NRAY; j++) { var s2 = clipSeg(P[k][j], P[k][(j + 1) % NRAY]); if (!s2) continue
      cracks.push({ a: s2[0], b: s2[1], stage: k === 1 ? (rnd() < .5 ? "land0" : landPick()) : k === 2 ? "s1" : k === 3 ? (rnd() < .5 ? "s1" : "s2") : k <= 5 ? "s2" : "smash", jit: R(0, .02) }) }
    cells.forEach(function(cell) { if (cell.k < 3) return
      var p = cell.poly
      for (var i = 0; i < p.length; i++) { var a = p[i], b = p[(i + 1) % p.length]
        if (onBorder(a, b)) continue
        var known = cracks.some(function(e) { return (dist(e.a, a) < 1e-3 && dist(e.b, b) < 1e-3) || (dist(e.a, b) < 1e-3 && dist(e.b, a) < 1e-3) })
        var mid = { x: (a.x + b.x) / 2 - C.x, y: (a.y + b.y) / 2 - C.y }
        if (!known && Math.hypot(mid.x, mid.y) > RADII[cell.k] * 0.8 && Math.abs(dist(a, C) - dist(b, C)) > 0.1) cracks.push({ a: a, b: b, stage: cell.k <= 4 ? "s2" : "smash", jit: R(0, .02) }) } })
    cracks.forEach(function(e) { if (dist(e.a, C) > dist(e.b, C)) { var x = e.a; e.a = e.b; e.b = x } })
    return { shards: shards, cracks: cracks, rays: P, NRAY: NRAY, RADII: RADII }
  }
  function shardMesh(s, part) {
    var HX = pw / 2, HY = ph / 2, p = s.poly, n = p.length, c = s.c, TH = 0.024, out = []
    var U = function(v) { return Qt.vector2d((v.x + HX) / pw, (v.y + HY) / ph) }
    for (var i = 0; i < n; i++) { var a = p[i], b = p[(i + 1) % n], f = s.border[i] ? 0 : 1
      var top = [[c, 1], [a, 0], [b, 0]], wall = [[a, 0], [b, 0], [b, 1], [a, 0], [b, 1], [a, 1]]
      top.forEach(function(e) { out.push({ pos: Qt.vector3d(e[0].x - c.x, e[0].y - c.y, 0), uv: U(e[0]), e: Qt.vector2d(e[1], 0), f: f }) })
      wall.forEach(function(e) { out.push({ pos: Qt.vector3d(e[0].x - c.x, e[0].y - c.y, -e[1] * TH), uv: U(e[0]), e: Qt.vector2d(e[1], 1), f: f }) }) }
    return out.map(function(v) { return part === "pos" ? v.pos : part === "uv" ? v.uv : part === "e" ? v.e : Qt.vector4d(v.f, 0, 0, 1) })
  }

  // ---- the anvil: solid shapes cast by tools/cast-anvil.mjs, whole until the blow that breaks it, then in two halves ----
  readonly property var cut: [[0.02, 0.44], [-0.01, 0.37], [0.03, 0.30], [-0.02, 0.21], [0.025, 0.12], [-0.015, 0.05], [-0.03, 0]]   // where it was cut, so the glow runs along the break
  readonly property var seam: {
    var way = [[.02, .4685, -.119], [.02, .4685, .119], [.02, .4415, .120], [.02, .4425, .128], [.02, .4390, .1395], [.02, .4295, .1490]].concat(cut.slice(1).map(function(p) { return [p[0], p[1], .1512] })), w = .003, pos = [], idx = []
    way.forEach(function(p, i) { pos.push(Qt.vector3d(p[0] - w, p[1], p[2]), Qt.vector3d(p[0] + w, p[1], p[2])); if (i) { var b = i * 2; idx.push(b - 2, b, b - 1, b - 1, b, b + 1) } })
    return { pos: pos, idx: idx }
  }

  // ---- what each play works out: crack times, chips, homecomings, sparks ----
  property var bursts: []
  property int fired: 0
  function stageTime(st) { return st.indexOf("land") === 0 ? tl.lands[Math.min(+st.slice(4), tl.lands.length - 1)] : st === "s1" ? tl.s1 : st === "s2" ? tl.s2 : tl.smash }
  function build(again) {
    var rnd = rng(77), R = function(a, b) { return a + (b - a) * rnd() }, C = cc, p = pk()
    var speed = { land: 5, s: 8, smash: 16 }, evMin = {}
    glass.cracks.forEach(function(e) { var t0 = stageTime(e.stage), d = Math.hypot(e.a.x - C.x, e.a.y - C.y); evMin[t0] = Math.min(evMin[t0] === undefined ? 9 : evMin[t0], d) })
    var pos = [], uv0 = [], uv1 = [], col = [], idx = []
    glass.cracks.forEach(function(e, i) {
      var t0s = stageTime(e.stage), sp = e.stage.indexOf("land") === 0 ? speed.land : e.stage === "smash" ? speed.smash : speed.s
      var t0 = t0s + .015 * p + (Math.hypot(e.a.x - C.x, e.a.y - C.y) - evMin[t0s]) / sp * p + e.jit, du = Math.hypot(e.b.x - e.a.x, e.b.y - e.a.y) / sp * p
      if (!tl.good && e.stage !== "s1" && e.stage.indexOf("land") !== 0) t0 = 1e9
      ;[[-1, 0], [1, 0], [1, 1], [-1, 1]].forEach(function(q) { pos.push(Qt.vector3d(e.a.x, e.a.y, q[0])); uv1.push(Qt.vector2d(e.b.x, e.b.y)); col.push(Qt.vector4d(q[1], 0, 0, 1)); uv0.push(Qt.vector2d(Math.min(t0, 1e6), du)) })
      var b = i * 4; idx.push(b, b + 1, b + 2, b, b + 2, b + 3)
    })
    crackMesh.positions = pos; crackMesh.uv0s = uv0; crackMesh.uv1s = uv1; crackMesh.colors = col; crackMesh.indexes = idx
    glass.shards.forEach(function(s) {
      s.chip = !tl.good || tl.strikes.length < 2 ? undefined : s.chipStage === "s1" ? tl.s1 + s.chipJit : s.chipStage === "s2" ? tl.s2 + s.chipJit : undefined
      var ord = (((Math.PI / 2 - s.phi) % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI) / (2 * Math.PI)
      s.ts = tl.back[0] + (tl.back[1] - tl.back[0]) * ord + 0.03 * Math.min(s.rho, 2) * p; s.ta = s.ts + tl.back[2]
    })
    var cu = [(C.x + pw / 2) / pw, (C.y + ph / 2) / ph]
    waves = [Qt.vector4d(1130 / 1280, 1 - 40 / 800, 0, .55), Qt.vector4d(cu[0], cu[1], tl.lands[0], 1), Qt.vector4d(cu[0], cu[1], tl.s1, tl.good ? 1 : .6), Qt.vector4d(cu[0], cu[1], tl.strikes.length > 1 ? tl.s2 : 1e9, 1.4)]
    // the sparks: bursts fired as t passes them
    var k = cfg.sparks === undefined ? 1 : cfg.sparks, b = [], top = Qt.vector3d(side * blowX, 0, ironTop(tl.good ? bent : 0))
    tl.lands.forEach(function(tl, i) { b.push({ t: tl, n: [26, 12, 8, 6][i] * k, at: Qt.vector3d(0, 0, 0.02), kind: "dust" }) })
    tl.strikes.forEach(function(ts, i) { var last = i === tl.strikes.length - 1
      b.push({ t: ts, n: (!tl.good ? 30 : last ? 560 : i ? 320 + 60 * i : 140) * k, at: top, kind: !tl.good ? "dud" : last ? "smash" : "blow" }) })
    bursts = b; fired = 0; shed = 0
    if (again) while (fired < b.length && b[fired].t <= t) fired++
    else sparkSystem.reset()
  }
  property var waves: [Qt.vector4d(0, 0, 0, 0), Qt.vector4d(0, 0, 0, 0), Qt.vector4d(0, 0, 0, 0), Qt.vector4d(0, 0, 0, 0)]

  // ---- the beats as functions of t ----
  readonly property real tiltMax: (cfg.tilt === undefined ? 56 : cfg.tilt) * Math.PI / 180
  function tiltAt(t) {
    if (t >= tl.untilt[0]) return tiltMax * (1 - eOutBack(seg(t, tl.untilt[0], tl.untilt[1]), 1.1))
    return tiltMax * eOutBack(seg(t, tl.tilt[0], tl.tilt[1]), 0.9) + (tiltMax > 0 ? 0.035 * imp(t, tl.lands[0], 12) * Math.cos((t - tl.lands[0]) * 42) : 0)
  }
  function shakeAt(t) {
    var h = [[0, .007, 26, 260]], amps = [.075, .03, .018, .01], x = 0, y = 0, r = 0, z = 0, s = cfg.shake === undefined ? 1 : cfg.shake
    tl.lands.forEach(function(tl, i) { h.push([tl, amps[i], 9 + 2 * i, 58 + 4 * i]) })
    tl.strikes.forEach(function(ts, i) { var last = i === tl.strikes.length - 1
      h.push([ts, !tl.good ? .035 : last ? .12 : .05 + .02 * i / Math.max(1, tl.strikes.length - 2), last ? 6.5 : 10, 46 + 10 * i]) })
    h.push([tl.untilt[1] - .04, .014, 18, 70])
    h.forEach(function(q) { if (t < q[0]) return; var a = q[1] * s, e = Math.exp(-(t - q[0]) * q[2]) * a, ph = (t - q[0]) * q[3]
      x += e * Math.sin(ph + q[0] * 7); y += e * 1.2 * Math.sin(ph * 1.37 + q[0] * 3); r += e * .22 * Math.sin(ph * .8 + 1) })
    var hit = t - tl.smash - .05; if (tl.good && hit > 0) z = -.16 * Math.min(1, s) * eOutC(seg(hit, 0, .06)) * Math.exp(-hit * 5)   // one slight punch in, as it breaks
    return { x: x, y: y, z: z, r: r }
  }
  function anvilH(t) {
    var L = tl.lands
    if (t < tl.fall) return 99
    if (t < L[0]) { var u = (t - tl.fall) / (L[0] - tl.fall); return 3.4 * (1 - u * u) }
    for (var i = 0; i < L.length - 1; i++) if (t < L[i + 1]) { var s = (t - L[i]) / (L[i + 1] - L[i]); return 4 * [.07, .03, .012][i] * s * (1 - s) }
    return 0
  }
  // ---- the iron: its hot end rests on the anvil and waits, and the tongs hold its cold end up in the air, at the angle it
  // has in the logo. A tap leaves it straight; the full blow bends the hot end flat, only as fast as the hammer pushes it.
  // Both are worked out with the hammer on the right, and turned half round when it comes from the left, over the horn.
  readonly property int side: 1                               // -1: the hammer over the horn and the iron rising to the right, as the logo has it
  readonly property vector3d tip: Qt.vector3d(.26, 0, .562)   // where the hot end touches the anvil's face
  readonly property real ironL: .86
  readonly property real ironUp: 21 / deg                    // how steeply it rises to the tongs
  readonly property real ironT: .036                          // half its thickness, and half its width
  readonly property real ironW: .055
  readonly property real bent: 19 / deg                       // how far the last blow turns its end
  readonly property real blowX: .17                           // the middle of the hammer's face, over the iron's hot end
  // the middle of the bar, from the hot end back to the cold one
  function spine(b) {
    var N = 24, x = 0, z = ironT * Math.cos(ironUp - b), out = [{ x: 0, z: z, a: ironUp - b }]
    for (var i = 0; i < N; i++) { var a = ironUp - b * (1 - eInOutS(seg((i + .5) / N, .2, .42))); x -= Math.cos(a) * ironL / N; z += Math.sin(a) * ironL / N; out.push({ x: x, z: z, a: a }) }
    return out
  }
  // how high the iron stands under the hammer's face when its end is turned down by b
  function ironTop(b) { var top = -9; spine(b).forEach(function(q) { if (Math.abs(tip.x + q.x - blowX) < .1) top = Math.max(top, tip.z + q.z + ironT * Math.cos(q.a)) }); return top }
  // how far its end is turned once blow i has landed: nothing for a tap or on cold iron, all of it for the last
  function bentBy(i) { var n = tl.strikes.length; return i < 0 || !tl.good ? 0 : n === 1 ? bent : bent * i / (n - 1) }
  function bendAt(t, face) {
    var S = tl.strikes, i = S.length - 1
    while (i >= 0 && t < S[i]) i--
    var lo = bentBy(i - 1), hi = bentBy(i)
    if (hi <= lo || t >= S[i] + stroke.give * pk()) return hi
    if (face >= ironTop(lo) - 1e-6) return lo
    for (var k = 0; k < 12; k++) { var m = (lo + hi) / 2; if (ironTop(m) > face) lo = m; else hi = m }
    return hi
  }

  // ---- the hammer: where the hand is, and how far the head stands above it ----
  // The hand carries it down, with the handle all but level the whole way: only at the top of the lift is the head cocked
  // back. A smith never throws the hammer up off a blow, and hot iron gives nothing back: it is lifted, slowly.
  readonly property real reach: 1.15                          // from the hand to the head, and from there to its face
  readonly property real faceD: .191
  readonly property var low: ({ up: .2, a: .1 })
  function hammerAt(t) {
    var S = tl.strikes, n = S.length, p = pk(), i = n - 1, st = stroke, u, v
    var rest = function(i) { return ironTop(bentBy(i)) + faceD }                                  // the hand's height on the iron as blow i leaves it, the handle level
    var mix = function(h, a, g, b, k) { return { h: h + (g - h) * k, a: a + (b - a) * k } }
    if (!n) return { h: rest(-1) + low.up, a: low.a }
    while (i >= 0 && t < S[i]) i--
    var next = S[i + 1], to = rest(i)
    if (i < 0 && (n > 1 || !tl.good)) {                                                            // the tap: up a little, and a knock
      u = seg(t, next - tl.drop, next)
      return u < .55 ? mix(to + low.up, low.a, to + low.up + .09, low.a + .1, eInOutS(u / .55)) : mix(to + low.up + .09, low.a + .1, to, 0, Math.pow((u - .55) / .45, 2)) }
    var give = tl.good && i >= 0 ? st.give * p : 0
    if (i >= 0 && t < S[i] + give) return mix(rest(i - 1), 0, to, 0, eOutC(seg(t, S[i], S[i] + give)))   // into the iron
    if (next === undefined) { u = seg(t, S[i] + give + st.stay * p, S[i] + give + (st.stay + .9) * p); return mix(to, 0, to + .14, .1, eInOutS(u)) }
    var sw = tl.swings[i + 1], up = tl.ups[i + 1], fall = next - sw * (1 - st.hang), top = fall - .3 * st.hang * sw
    if (t >= top) { v = seg(t, fall, next); return { h: to + up * (1 - Math.pow(v, st.pow)), a: st.top * (1 - Math.pow(v, st.whip || 1.4)) } }
    if (i < 0) { u = seg(t, next - sw - tl.rise, top); v = mix(to + low.up, low.a, to + up, st.top, eInOutS(u)) }
    else { u = seg(t, S[i] + give + st.stay * p, top); v = mix(to, 0, to + up, st.top, eInOutS(Math.pow(u, 1.35))) }
    v.a += .2 * Math.pow(Math.sin(Math.PI * Math.pow(u, 1.2)), 2); return v                        // the wrist, as the hammer goes up
  }

  // The camera moves once each way: back a little as the window lies down, so a lifted hammer stays in the picture, and in
  // again as it stands up. Between the two it holds still: following the hammer made people seasick.
  function roomAt(t) { return clamp(tiltMax * 4) * eInOutS(seg(t, tl.tilt[0], tl.lands[0])) * (1 - eInOutS(seg(t, tl.untilt[0], tl.untilt[1]))) }
  readonly property real roomZ: .9
  readonly property real roomX: .24 * clamp((1.3 - width / Math.max(1, height)) / .6)   // a tall window is too narrow for the hammer beside the anvil, so it looks a little to the right
  // Higher the further the window leans, so the top of the swing and the foot of the anvil are both in the picture.
  readonly property real roomY: Math.min(.8, Math.max(0, .92 * tiltMax - .17))
  function shardPose(s, t) {
    var pos = [0, 0, 0], rot = [0, 0, 0], tau
    if (s.chip !== undefined && t >= s.chip) { tau = t - s.chip
      return { pos: [s.dir.x * .3 * tau, s.dir.y * .3 * tau, .35 * tau - 4.5 * tau * tau], rot: [s.spin[0] * .7 * tau, s.spin[1] * .7 * tau, s.spin[2] * .5 * tau] } }
    if (tl.strikes.length > 1 && t >= tl.s2) { var e = eOutC(seg(t, tl.s2, tl.s2 + .09)); pos = [s.dir.x * s.gap * e, s.dir.y * s.gap * e, s.sink * e]; rot = [s.wob[0] * e, s.wob[1] * e, s.wob[2] * e] }
    tau = t - tl.smash - s.delay
    if (tau > 0) { pos[0] += s.v[0] * tau; pos[1] += s.v[1] * tau + 1.6 * tau * tau; pos[2] += s.v[2] * tau - 3.6 * tau * tau; rot[0] += s.spin[0] * tau; rot[1] += s.spin[1] * tau; rot[2] += s.spin[2] * tau }
    return { pos: pos, rot: rot }
  }
  readonly property real deg: 180 / Math.PI
  function draw(t) {
    var i, ended = t >= tl.end, good = tl.good
    // the glass
    whole.visible = t <= 0 || ended
    for (i = 0; i < shardNodes.count; i++) {
      var m = shardNodes.objectAt(i), s = glass.shards[i]; if (!m) continue
      m.visible = !whole.visible
      if (!m.visible) continue
      var glow = 0, side = 0, q
      if (t >= s.ts) { q = shardPose(s, s.ts)
        var u1 = seg(t, s.ts, s.ta), e = eOutBack(u1, 1.4), er = eOutC(u1), swirl = .35 * Math.sin(Math.PI * u1) * (1 - u1)
        m.position = Qt.vector3d(s.c.x + q.pos[0] * (1 - e) - s.dir.y * swirl, s.c.y + q.pos[1] * (1 - e) + s.dir.x * swirl, q.pos[2] * (1 - e))
        m.eulerRotation = Qt.vector3d(q.rot[0] * (1 - er) * deg, q.rot[1] * (1 - er) * deg, q.rot[2] * (1 - er) * deg)
        glow = t < s.ta ? .8 : .8 + 1.2 * Math.exp(-(t - s.ta) * 9) - .8 * seg(t, s.ta, s.ta + .25)
        side = t < s.ta ? 1 : Math.exp(-(t - s.ta) * 10)
      } else { q = shardPose(s, t)
        m.position = Qt.vector3d(s.c.x + q.pos[0], s.c.y + q.pos[1], q.pos[2]); m.eulerRotation = Qt.vector3d(q.rot[0] * deg, q.rot[1] * deg, q.rot[2] * deg)
        var broke = s.chip !== undefined ? s.chip : tl.strikes.length > 1 ? tl.s2 : tl.smash
        if (t >= broke) { side = 1; glow = t >= tl.smash ? .7 + .9 * imp(t, tl.smash, 5) : .45 }
        m.visible = q.pos[2] > -6 }
      m.glow = Math.max(0, glow); m.side = side
    }
    glassMat.mix = good && t >= tl.back[0] - .05 ? 1 : 0
    var tilt = tiltAt(t)
    dim = 1 - .18 * (tiltMax > 0 ? tilt / tiltMax : 0)
    tiltNode.eulerRotation.x = -tilt * deg
    var sh = shakeAt(t), lean = tiltMax > 0 ? clamp(tilt / tiltMax, -.2, 1.2) * (tiltMax / (56 * Math.PI / 180)) : 0
    var far = roomAt(t); camera.position = Qt.vector3d(sh.x + side * roomX * far, sh.y - .12 * lean + roomY * far, camD + sh.z - .5 * lean + roomZ * far); camera.eulerRotation.z = sh.r * deg
    // the cracks
    crackMat.uBreak = !good ? 1 - seg(t, tl.lift, tl.lift + .35) : t < tl.smash ? 1 : 1 - seg(t, tl.smash, tl.smash + .05)
    crackMat.uWeld = good && t >= tl.back[0] ? 1 - seg(t, tl.end - .2, tl.end) : 0
    crackMat.uWeldR = good ? 2.6 * Math.pow(eInOutC(seg(t, tl.weld[0], tl.weld[1])), 0.85) : 0
    crackMat.uW = .022 + .012 * (tl.strikes.length > 1 ? imp(t, tl.s2, 4) : 0) + .02 * imp(t, tl.s1, 6)
    crackModel.visible = !ended && (t < tl.smash + .06 || t >= tl.back[0])
    // the anvil, falling into the wallpaper after the smash; in a dud everything lifts away again
    var lift = !good ? 4 * eInC(seg(t, tl.lift, tl.lift + .45)) : 0, h = anvilH(t) + lift, ft = t - tl.smash
    work.visible = t < tl.smash + 1.0
    anvil.visible = h < 50 && ft < 1.0
    var hh = Math.min(h, 50), up = tiltMax > 0.05 ? hh * Math.cos(tiltMax) / Math.sin(tiltMax) : 0
    var ax = -up * Math.sin(-yaw), ay = up * Math.cos(-yaw), az = hh
    var rx = 0, ry = 0, rz = 0
    if (t < tl.lands[0]) { rx = .18 * (1 - seg(t, tl.fall, tl.lands[0])); rz = .1 * (1 - seg(t, tl.fall, tl.lands[0])) }
    else if (t < tl.lands[tl.lands.length - 1] + .1) ry = .045 * Math.sin((t - tl.lands[0]) * 36) * Math.exp(-(t - tl.lands[0]) * 5)
    var split = tl.strikes.length > 1 && t >= tl.s2 ? eOutC(seg(t, tl.s2, tl.s2 + .08)) * .008 : 0
    leftHalf.position = Qt.vector3d(-split, 0, 0); rightHalf.position = Qt.vector3d(split, 0, 0); leftHalf.eulerRotation = Qt.vector3d(0, 0, 0); rightHalf.eulerRotation = Qt.vector3d(0, 0, 0)
    unbroken.visible = split === 0 && ft <= 0; leftHalf.visible = rightHalf.visible = !unbroken.visible
    if (ft > 0) { var fall = 6 * ft * ft + .4 * ft
      ax += -fall * Math.sin(-yaw); ay += fall * Math.cos(-yaw); az = -fall
      leftHalf.position = Qt.vector3d(-split - .35 * ft, 0, 0); rightHalf.position = Qt.vector3d(split + .35 * ft, 0, 0)
      leftHalf.eulerRotation = Qt.vector3d(0, .5 * ft * deg, .9 * ft * deg); rightHalf.eulerRotation = Qt.vector3d(0, 0, -1.1 * ft * deg) }
    anvil.position = Qt.vector3d(ax, ay, az); anvil.eulerRotation = Qt.vector3d(rx * deg, ry * deg, rz * deg)
    anvilCrack.opacity = t < tl.s1 ? 0 : clamp(.9 + .8 * imp(t, tl.s1, 6) + (tl.strikes.length > 1 ? .8 * imp(t, tl.s2, 6) : 0) - (ft > .4 ? (ft - .4) * 2 : 0) - (!good ? seg(t, tl.lift, tl.lift + .3) : 0))
    shadow.visible = h < 50 && ft < 0; shadow.opacity = clamp(1 - h / 2.2) * .9; shadow.scale = Qt.vector3d(.015 * (1 + Math.min(h, 3) * .4), .0066 * (1 + Math.min(h, 3) * .4), 1)
    // the hammer
    var p = pk(), leave = good ? tl.smash + .7 * p : tl.lift, hm = hammerAt(t)
    hammer.visible = t >= tl.hammer[0] && t < leave + .6 * p
    var hin = 1 - eOutC(seg(t, tl.hammer[0], tl.hammer[1])), hout = eInC(seg(t, leave, leave + .6 * p))
    hammer.position = Qt.vector3d(blowX + faceD * Math.sin(hm.a) + reach * Math.cos(hm.a) + 2.2 * hin + (good ? 1.2 : 5) * hout, -.3 * hin, hm.h + 1.2 * hin + (good ? 1.6 * hout : 0))
    hammer.eulerRotation = Qt.vector3d(0, 90 + hm.a * deg, 0)
    // the iron and the tongs. The tongs hold on as the anvil goes from under it, long enough to see the iron bent, then take it away
    var ironIn = seg(t, tl.iron[0], tl.iron[1]), off = good ? tl.smash + .3 * p : tl.lift, away2 = eInC(seg(t, off, off + .45 * p))   // to the side, like the hammer: lifted, it filled the picture
    iron.visible = t >= tl.iron[0] && t < off + .45 * p
    var settle = .025 * imp(t, tl.iron[1], 14) * Math.sin((t - tl.iron[1]) * 40), jolt = 0
    tl.strikes.forEach(function(ts, i) { if (t >= ts) jolt += .03 * imp(t, ts, 11) * Math.abs(Math.sin((t - ts) * 40)) })
    iron.position = Qt.vector3d(tip.x - 2.5 * (1 - eOutC(ironIn)) - (good ? 2.9 : 4) * away2, -.5 * (1 - eOutC(ironIn)) - .3 * away2, tip.z + 1.5 * (1 - eOutC(ironIn)) + Math.max(settle, 0) + (good ? 1.6 * away2 : 0))
    iron.eulerRotation = Qt.vector3d(0, (.5 * (1 - eOutC(ironIn)) - (good ? .6 * away2 : 0) + jolt) * deg, 0)
    bar.bend = bendAt(t, hm.h + reach * Math.sin(hm.a) - faceD * Math.cos(hm.a))
    var heat = tl.cold ? 0 : 1 + (good ? 0 : .25 * Math.sin(Math.max(0, t - tl.iron[1]) * 9)); tl.strikes.forEach(function(ts) { if (good) heat += 1.2 * imp(t, ts, 8) }); if (good && stroke.hot) heat += 2.5 * seg(t, tl.smash - stroke.give * p, tl.smash) * imp(t, tl.smash - 1, 0)  // waiting, it breathes
    ironLight.brightness = iron.visible ? 2.2 * heat : 0; heatGlow = heat
    // one stroke heats the hammer itself on the way up, and it comes down like a meteor, shedding fire
    var S = tl.strikes, last = S[S.length - 1], from = S.length > 1 ? S[S.length - 2] + .1 * p : last - tl.swing - tl.rise
    hammerHeat = good && stroke.hot ? Math.pow(seg(t, from, last - tl.swing * .4), 1.6) * (1 - seg(t, tl.smash + .1, tl.smash + .7)) : 0
    if (hammerHeat > .02 && t < last && t - shed > .008) { shed = t
      var hx = side * (blowX + (hm.a - .1) * .1), hz = hm.h + reach * Math.sin(hm.a), falling = t > last - tl.swing * (1 - stroke.hang)
      ember.burst(Math.round((falling ? 16 : 2.5) * hammerHeat * (cfg.sparks === undefined ? 1 : cfg.sparks)), 8, Qt.vector3d(hx, 0, hz - .1)) }
    // sparks fired as t passes their moment
    while (fired < bursts.length && bursts[fired].t <= t) { var b = bursts[fired++]; if (t - b.t < .15) fire(b) }
    // flash and words
    var seen = Math.max(.05, stroke.give * pk())   // the hammer is on the iron for three frames before the flash, or nobody sees it land
    var fa = 0, f = cfg.flash === undefined ? 1 : cfg.flash
    fa += .9 * imp(t, 0, 9) * .5
    tl.lands.forEach(function(tl, i) { fa += [.35, .18, .1, .06][i] * imp(t, tl, 14) })
    tl.strikes.forEach(function(ts, i) { var last = i === tl.strikes.length - 1; fa += (!good ? .25 : last ? .8 : .22) * imp(t, ts + seen, last ? 5 : 8) })
    flashA = clamp(fa * f); whiteA = good ? .3 * imp(t, tl.smash + seen, 14) * Math.min(1, f) : 0
    var w = cfg.words === false || glitchy ? 0 : seg(t, tl.word[0], tl.word[0] + .12) * (1 - seg(t, tl.word[1] - .14, tl.word[1]))
    word.opacity = w; word.scale = 1.18 - .18 * eOutC(seg(t, tl.word[0], tl.word[0] + .35))
    view3d.x = sh.x * 60; view3d.y = -sh.y * 60
    drawWord(t, good)
    if (good && !gone && !warming && t >= tl.away) { gone = true; away() }   // the warm-up's frame never moves the window on
  }
  // The bar's four sides, a ring of corners for each step of its spine. Its end is drawn out a little thinner as it bends.
  function barMesh(b) {
    var P = spine(b), n = P.length - 1, out = []
    ;[[1, -1, 1, 1], [1, 1, -1, 1], [-1, 1, -1, -1], [-1, -1, 1, -1]].forEach(function(f) {
      P.forEach(function(q, i) { var k = b / bent * (1 - seg(i / n, .1, .4)), T = ironT * (1 - .12 * k), W = ironW * (1 + .25 * k), c = Math.cos(q.a), s = Math.sin(q.a)
        out.push(Qt.vector3d(q.x + s * f[0] * T, f[1] * W, q.z + c * f[0] * T), Qt.vector3d(q.x + s * f[2] * T, f[3] * W, q.z + c * f[2] * T)) }) })
    ;[0, n].forEach(function(i) { [0, 2].forEach(function(f) { [0, 1].forEach(function(j) { out.push(out[(f * (n + 1) + i) * 2 + j]) }) }) })
    return out
  }
  readonly property var barColours: { var out = [], n = 24, add = function(l, s) { out.push(Qt.vector4d(l, s, 0, 1), Qt.vector4d(l, s, 0, 1)) }; [1, .7, .5, .74].forEach(function(l) { for (var i = 0; i <= n; i++) add(l, 1 - i / n) }); [0, 1].forEach(function(e) { add(.88, 1 - e); add(.88, 1 - e) }); return out }
  readonly property var barFaces: { var out = [], n = 24; for (var f = 0; f < 4; f++) for (var i = 0; i < n; i++) { var b = (f * (n + 1) + i) * 2; out.push(b, b + 1, b + 2, b + 1, b + 3, b + 2) } var c = 8 * (n + 1); [c, c + 4].forEach(function(b) { out.push(b, b + 1, b + 2, b, b + 2, b + 3) }); return out }
  property real dim: 1
  property real flashA: 0
  property real whiteA: 0
  property real heatGlow: 0
  property real hammerHeat: 0
  property real shed: 0                     // when the hammer last let go of an ember
  readonly property real camD: { var a = width / Math.max(1, height); return ((a >= 1.6 ? pw / a : ph) / 2) / Math.tan(34 * Math.PI / 360) }

  function fire(b) {
    var dust = b.kind === "dust", dud = b.kind === "dud", smash = b.kind === "smash"
    sparkEmitter.velocity.direction = Qt.vector3d(0, 0, dust ? .5 : smash ? 1.2 : 2.2)
    sparkEmitter.velocity.directionVariation = Qt.vector3d(dust ? 1.4 : smash ? 6 : 3.6, dust ? 1.4 : smash ? 6 : 3.6, dust ? .4 : smash ? 2 : 1.6)
    sparkEmitter.lifeSpan = dust || dud ? 380 : smash ? 900 : 700
    sparkParticle.color = dust || dud ? Qt.rgba(.8, .8, .8, 1) : hotc
    sparkEmitter.burst(Math.round(b.n), 30, b.at)
  }

  // ---- the frozen window, and the live one it comes back as ----
  ShaderEffectSource { id: frozen; sourceItem: root.stage; live: false; width: 1; height: 1 }
  ShaderEffectSource { id: alive; sourceItem: root.stage; live: root.running && !!root.tl && root.t >= Math.min(root.tl.back[0], root.tl.end) - 0.25; width: 1; height: 1 }  // only once the pieces come home

  // ---- the desktop under the window: what shows once the glass is broken ----
  // The wallpaper as Omarchy hangs it (cropped to cover the whole screen), moved so that the piece in this window is the piece
  // the window stands on. spot is where that is, asked for at each send, since the window may have moved since the last one.
  // Where nobody can say (not Hyprland), the window is taken for the screen. No picture: the theme's own colour.
  // It lies under the 3D view, not in it: in there the glow brightens it, and it would shake with the glass.
  property var spot: null
  function look() { win.query({ do: "under" }, function(r) { root.spot = r.under || null }) }
  Rectangle {
    id: desktop
    width: root.width; height: root.height; clip: true; color: win.bg; visible: root.running
    Image {
      x: root.spot ? -root.spot.x : 0; y: root.spot ? -root.spot.y : 0
      width: root.spot ? root.spot.width : parent.width; height: root.spot ? root.spot.height : parent.height
      source: win.model.ground ? "file://" + win.model.ground.split("/").map(encodeURIComponent).join("/") : ""
      fillMode: Image.PreserveAspectCrop; asynchronous: true; mipmap: true
    }
  }

  View3D {
    id: view3d
    width: root.warming ? 256 : parent.width; height: root.warming ? 160 : parent.height
    environment: ExtendedSceneEnvironment {
      backgroundMode: SceneEnvironment.Transparent                    // the desktop is behind it, out of reach of its lamps and its glow
      lightProbe: root.plastic ? lamps : null; probeExposure: 1.6
      tonemapMode: SceneEnvironment.TonemapModeNone
      antialiasingMode: SceneEnvironment.MSAA; antialiasingQuality: SceneEnvironment.High
      glowEnabled: view3d.width >= 128 && view3d.height >= 128; glowStrength: 1.1; glowIntensity: 0.9; glowBloom: 0.4; glowHDRMinimumValue: 1.0  // smaller, the glow's last buffer has no height
      glowLevel: ExtendedSceneEnvironment.GlowLevel.One | ExtendedSceneEnvironment.GlowLevel.Two | ExtendedSceneEnvironment.GlowLevel.Three
    }
    Texture { id: lamps; source: root.plastic ? "forge/lamps.png" : "" }
    // Steel is metal, and metal shows only what is round it: the lamps in room.hdr stand where its faces and edges look.
    component Steel: CustomMaterial { property color tint; property real rough; property real heat: 0; property color uAcc: root.acc; property color uWhite: root.whitec; property TextureInput room: TextureInput { texture: roomTexture }
      shadingMode: CustomMaterial.Shaded; vertexShader: "forge/steel.vert"; fragmentShader: "forge/steel.frag" }
    Texture { id: roomTexture; source: root.plastic ? "" : "forge/room.hdr"; tilingModeVertical: Texture.ClampToEdge }
    Steel { id: steel; tint: root.mixc(Qt.color("#b2b7bf"), root.acc, .12); rough: .30 }
    Steel { id: steelHot; tint: steel.tint; rough: .30; heat: root.hammerHeat }
    Steel { id: steelDark; tint: root.mixc(Qt.color("#8a8f98"), root.acc, .12); rough: .4 }
    Steel { id: steelBright; tint: root.mixc(Qt.color("#f2f3f5"), root.acc, .08); rough: .16 }
    component Toy: PrincipledMaterial { metalness: 0; clearcoatAmount: 1; clearcoatRoughnessAmount: .04 }
    Toy { id: moulding; baseColor: root.toyc; roughness: .22; clearcoatRoughnessAmount: .03 }
    Toy { id: toyShaft; baseColor: root.toyDark; roughness: .25 }
    Toy { id: cream; baseColor: "#c9b28c"; roughness: .3 }
    PrincipledMaterial { id: shaft; baseColor: root.mixc(win.paneFill, root.acc, .35); roughness: .65 }
    PerspectiveCamera { id: camera; fieldOfView: 34; clipNear: 0.05; clipFar: 60; position: Qt.vector3d(0, 0, root.camD) }
    DirectionalLight { eulerRotation: Qt.vector3d(-40, -25, 0); brightness: root.plastic ? 1.5 : 1.7; color: root.plastic ? "#fff1d8" : "white"; ambientColor: root.plastic ? Qt.rgba(.05, .04, .10, 1) : Qt.rgba(0.32, 0.33, 0.36, 1) }  // with a sky's worth of fill, as the workshop had
    DirectionalLight { eulerRotation: Qt.vector3d(-30, 160, 0); brightness: root.plastic ? 1.1 : 1.8; color: root.plastic ? "#6a5cff" : root.acc }
    Node {
      id: tiltNode; y: -0.6
      Node {
        y: 0.6
        Model { id: whole
          geometry: ProceduralMesh {
            positions: [Qt.vector3d(-1.6, -1, 0), Qt.vector3d(1.6, -1, 0), Qt.vector3d(1.6, 1, 0), Qt.vector3d(-1.6, 1, 0)]
            uv0s: [Qt.vector2d(0, 0), Qt.vector2d(1, 0), Qt.vector2d(1, 1), Qt.vector2d(0, 1)]
            indexes: [0, 1, 2, 0, 2, 3] }
          materials: CustomMaterial { shadingMode: CustomMaterial.Unshaded; cullMode: Material.NoCulling
            property real uDim: root.dim
            property TextureInput map: TextureInput { texture: Texture { sourceItem: root.tl && root.tl.good && root.t > 0 ? alive : frozen } }
            vertexShader: "forge/flat.vert"; fragmentShader: "forge/flat.frag" } }
        QtObject { id: glassMat; property real mix: 0 }
        Repeater3D {
          id: shardNodes
          model: root.glass.shards.length
          Model {
            id: piece
            property real glow: 0
            property real side: 0
            readonly property var s: root.glass.shards[index]
            geometry: ProceduralMesh { positions: root.shardMesh(s, "pos"); uv0s: root.shardMesh(s, "uv"); uv1s: root.shardMesh(s, "e"); colors: root.shardMesh(s, "f") }
            materials: CustomMaterial { shadingMode: CustomMaterial.Unshaded; cullMode: Material.NoCulling
              property TextureInput mapA: TextureInput { texture: Texture { sourceItem: frozen } }
              property TextureInput mapB: TextureInput { texture: Texture { sourceItem: alive } }
              property real uMix: glassMat.mix
              property real uTime: root.t
              property real uGlow: piece.glow
              property real uSide: piece.side
              property real uDim: root.dim
              property vector4d uWave0: root.waves[0]
              property vector4d uWave1: root.waves[1]
              property vector4d uWave2: root.waves[2]
              property vector4d uWave3: root.waves[3]
              property color uAcc: root.acc
              property color uHot: root.hotc
              vertexShader: "forge/shard.vert"; fragmentShader: "forge/shard.frag" }
          }
        }
        Model { id: crackModel
          geometry: ProceduralMesh { id: crackMesh }
          materials: CustomMaterial { id: crackMat; shadingMode: CustomMaterial.Unshaded; cullMode: Material.NoCulling
            sourceBlend: CustomMaterial.One; destinationBlend: CustomMaterial.One; depthDrawMode: Material.NeverDepthDraw
            property real uTime: root.t
            property real uBreak: 1
            property real uWeld: 0
            property real uWeldR: 0
            property real uW: 0.03
            property vector3d uC: Qt.vector3d(root.cc.x, root.cc.y, 0)
            property vector3d uBack: root.tl ? Qt.vector3d(root.tl.back[0], root.tl.back[1] - root.tl.back[0], root.tl.back[2]) : Qt.vector3d(0, 0, 0)
            property color uAcc: root.acc
            property color uHot: root.hotc
            property color uWhite: root.whitec
            vertexShader: "forge/crack.vert"; fragmentShader: "forge/crack.frag" } }
        // the anvil, the iron, the tongs and the hammer: z is up out of the glass
        Node {
          id: work; position: Qt.vector3d(root.cc.x, root.cc.y, 0); eulerRotation.z: root.yaw * root.deg
          Model { id: shadow; source: "#Rectangle"; z: 0.003
            materials: DefaultMaterial { lighting: DefaultMaterial.NoLighting; diffuseColor: "black"; opacity: 0.6; diffuseMap: Texture { sourceItem: blot } } }
          Node {
            id: anvil
            Node { eulerRotation.x: 90; scale: Qt.vector3d(1.2, 1.2, 1.2)
              Model { id: unbroken; source: "forge/anvil.mesh"; materials: root.plastic ? [moulding, cream] : [steel, steelBright] }
              Model { id: leftHalf; source: "forge/anvil-left.mesh"; materials: root.plastic ? [moulding, cream] : [steel, steelBright] }
              Model { id: rightHalf; source: "forge/anvil-right.mesh"; materials: root.plastic ? [moulding, cream] : [steel, steelBright] }
              Model { id: anvilCrack; geometry: ProceduralMesh { positions: root.seam.pos; indexes: root.seam.idx }
                materials: PrincipledMaterial { lighting: PrincipledMaterial.NoLighting; cullMode: Material.NoCulling; baseColor: root.hotc; emissiveFactor: Qt.vector3d(3, 3, 3) } } }
          }
          Node { eulerRotation.z: root.side < 0 ? 180 : 0
          Node {
            id: iron
            Model { id: bar
              property real bend: 0
              geometry: ProceduralMesh { positions: root.barMesh(bar.bend); colors: root.barColours; indexes: root.barFaces }
              materials: CustomMaterial { shadingMode: CustomMaterial.Unshaded; cullMode: Material.NoCulling
                property real uHeat: root.heatGlow
                property color uAcc: root.acc
                property color uHot: root.whitec
                property color uSteel: root.mixc(Qt.color("#a4a9b0"), root.acc, .12)
                vertexShader: "forge/iron.vert"; fragmentShader: "forge/iron.frag" } }
            PointLight { id: ironLight; x: root.blowX - root.tip.x; z: 0.3; color: root.acc; brightness: 0; constantFade: 1; linearFade: 1.2; quadraticFade: 0.6 }
            // the tongs, off to the side and up in the air: the jaws lie along the iron's cold end, the reins come from the smith's other hand
            Node { readonly property var cold: root.spine(bar.bend)[24]; x: cold.x; z: cold.z
              Node { eulerRotation.y: root.ironUp * root.deg
                Model { source: "#Cube"; position: Qt.vector3d(.05, 0, .047); scale: Qt.vector3d(.0021, .0006, .00024); materials: root.plastic ? toyShaft : steelDark }
                Model { source: "#Cube"; position: Qt.vector3d(.05, 0, -.047); scale: Qt.vector3d(.0021, .0006, .00024); materials: root.plastic ? toyShaft : steelDark } }
              Repeater3D { model: [.03, -.03]
                Model { readonly property vector3d way: Qt.vector3d(-.88, -.34 * root.side, .33 + modelData)
                  source: "#Cylinder"; position: Qt.vector3d(-.05 + way.x * .62, way.y * .62, .02 + modelData + way.z * .62)
                  rotation: Quaternion.fromAxisAndAngle(Qt.vector3d(way.z, 0, -way.x), Math.acos(way.y / way.length()) * root.deg); scale: Qt.vector3d(.00034, .0125, .00034); materials: root.plastic ? toyShaft : steelDark } } }
          }
          Node {
            id: hammer
            Model { source: "#Cylinder"; z: -0.45; eulerRotation.x: 90; scale: root.plastic ? Qt.vector3d(.0007, .014, .0007) : Qt.vector3d(.0005, .014, .0005); materials: root.plastic ? toyShaft : shaft }
            Model { source: "forge/hammer.mesh"; z: -1.15; materials: root.plastic ? cream : steelHot }
            PointLight { z: -1.15; x: .3; color: root.acc; brightness: 3 * root.hammerHeat; constantFade: 1; linearFade: 1.2; quadraticFade: .6 }
          }
          }
          ParticleSystem3D {
            id: sparkSystem; running: false; time: Math.round(root.t * 1000)   // on the strike's own clock, so the sparks hang when it slows
            SpriteParticle3D { id: sparkParticle; maxAmount: 3000; color: root.hotc; colorVariation: Qt.vector4d(.15, .15, .15, 0)
              sprite: Texture { sourceItem: dot }
              particleScale: 0.022; billboard: true; blendMode: SpriteParticle3D.Screen; fadeOutDuration: 250; fadeInDuration: 0 }
            ParticleEmitter3D { id: sparkEmitter; particle: sparkParticle; emitRate: 0; lifeSpan: 700; lifeSpanVariation: 300; particleScaleVariation: 0.5
              velocity: VectorDirection3D { direction: Qt.vector3d(0, 0, 2); directionVariation: Qt.vector3d(3, 3, 1.5) } }
            ParticleEmitter3D { id: ember; particle: sparkParticle; emitRate: 0; lifeSpan: 420; lifeSpanVariation: 260; particleScaleVariation: 0.6
              velocity: VectorDirection3D { direction: Qt.vector3d(0, 0, .5); directionVariation: Qt.vector3d(.45, .45, .5) } }
            Gravity3D { direction: Qt.vector3d(0, 0, -1); magnitude: 7 }
          }
        }
      }
    }
  }
  Shape { id: dot; width: 32; height: 32; visible: false; layer.enabled: true
    ShapePath { strokeWidth: 0; fillGradient: RadialGradient { centerX: 16; centerY: 16; centerRadius: 16; focalX: 16; focalY: 16
        GradientStop { position: 0; color: "white" } GradientStop { position: .25; color: Qt.rgba(1, 1, 1, .6) } GradientStop { position: 1; color: "transparent" } }
      PathRectangle { width: 32; height: 32 } } }
  Rectangle { id: blot; width: 64; height: 64; radius: 32; color: "black"; visible: false; layer.enabled: true; opacity: .8 }

  // the flash of each blow, and the white-out of the smash
  Shape {
    anchors.fill: parent; opacity: root.flashA; visible: root.running && opacity > 0.003
    ShapePath { strokeWidth: 0; fillGradient: RadialGradient { centerX: root.width * .55; centerY: root.height * .48; centerRadius: Math.max(root.width, root.height) * .75; focalX: centerX; focalY: centerY
        GradientStop { position: 0; color: root.whitec } GradientStop { position: .14; color: root.fade(root.hotc, .85) } GradientStop { position: .38; color: root.fade(root.acc, .45) } GradientStop { position: .72; color: root.fade(root.acc, 0) } }
      PathRectangle { width: root.width; height: root.height } }
  }
  Rectangle { anchors.fill: parent; color: root.whitec; opacity: root.whiteA * .9; visible: opacity > 0.003 }
  // the words in the void
  Column {
    id: word
    anchors.horizontalCenter: parent.horizontalCenter; y: parent.height * .41; spacing: 12; opacity: 0; visible: opacity > 0.003
    Text { anchors.horizontalCenter: parent.horizontalCenter; text: "STRUCK"; color: root.whitec; font { family: win.family; pixelSize: root.height * .062; bold: true; letterSpacing: root.height * .02 }
      layer.enabled: true; layer.effect: MultiEffect { shadowEnabled: true; shadowColor: root.acc; shadowBlur: 1; shadowHorizontalOffset: 0; shadowVerticalOffset: 0 } }
    Text { anchors.horizontalCenter: parent.horizontalCenter; text: root.news ? win.notes(root.news.n) + " handed to " + root.news.who : ""; color: win.ink; textFormat: Text.PlainText
      font { family: win.family; pixelSize: root.height * .023 } }
  }

  // ---- the word, torn: strike.html's glitch(), and the bar that says who has the notes ----
  readonly property real wS: Math.min(height * .17, width / 4.6)       // the word's size
  readonly property real wY: height * .43                              // its middle
  readonly property real barF: Math.max(16, height * .046)              // the bar's letters
  function drawWord(t, good) {
    var u = t - tl.word[0], left = tl.word[1] - t, on = glitchy && good && u >= 0 && left >= 0
    torn.visible = pool.visible = notesBar.visible = on
    if (!on) return
    var enter = eOutC(seg(u, 0, .16)), out = eInC(1 - seg(left, 0, .22)), spike = (u > .62 && u < .72) || (u > 1.24 && u < 1.3) ? .55 : 0
    var amp = (1 - enter) * 1.2 + spike + out * .8
    tear.amp = amp; tear.tick = Math.floor(u * 24); tear.split = wS * (.025 + .12 * amp) / tear.width
    tear.sheen = seg(u, .45, .5) * (1 - seg(u, .95, 1)) * .8; tear.sheenAt = (u - .45) / .5 * 1.3 - .15
    tornScale.xScale = (2.4 - 1.4 * enter) * (1 + .5 * out); tornScale.yScale = (.12 + .88 * enter) * (1 - .97 * out)
    torn.opacity = seg(u, 0, .05) * (1 - seg(out, .8, 1)); pool.opacity = enter * (1 - out)
    if (warming) { torn.opacity = .002; pool.visible = notesBar.visible = false; return }   // drawn once out of sight, so its shader is ready
    var pop = eOutBack(seg(u, .3, .48), 2.6), kick = imp(u, .48, 18) * barF * .25
    notesBar.opacity = seg(u, .3, .5) * seg(left, .12, .3); notesBar.scale = Math.max(0, pop)
    notesBar.x = (width - notesBar.width) / 2 + kick * (hh(Math.floor(u * 40), 6) - .5) * 2
    barGhost.opacity = .35 * (1 - seg(u, .5, .8))
  }
  // a dark pool behind the word, so it reads over anything
  Shape {
    id: pool; visible: false; width: root.wS * 7.2; height: width; x: (root.width - width) / 2; y: root.wY - height / 2   // a circle, squashed to an oval
    transform: Scale { origin.x: pool.width / 2; origin.y: pool.height / 2; yScale: 2.8 / 7.2 }
    ShapePath { strokeWidth: 0; fillGradient: RadialGradient { centerX: pool.width / 2; centerY: pool.height / 2; centerRadius: pool.width / 2; focalX: centerX; focalY: centerY
        GradientStop { position: 0; color: Qt.rgba(0, 0, 0, .8) } GradientStop { position: .6; color: Qt.rgba(0, 0, 0, .5) } GradientStop { position: 1; color: Qt.rgba(0, 0, 0, 0) } }
      PathRectangle { width: pool.width; height: pool.width } }
  }
  Item {
    id: plain; width: root.wS * 4.2; height: root.wS * 1.5
    Text { anchors.centerIn: parent; text: "STRUCK"; color: "white"; font { family: root.win && root.win.black ? root.win.black : "sans-serif"; weight: Font.Black; pixelSize: root.wS; letterSpacing: root.wS * .03 } }
  }
  ShaderEffectSource { id: plainTex; sourceItem: plain; hideSource: true; width: 1; height: 1; visible: false }
  Item {
    id: torn; visible: false; width: plain.width; height: plain.height; x: (root.width - width) / 2; y: root.wY - height / 2
    transform: Scale { id: tornScale; origin.x: torn.width / 2; origin.y: torn.height / 2 }
    layer.enabled: true; layer.effect: MultiEffect { shadowEnabled: true; shadowColor: root.acc; shadowBlur: .6; shadowHorizontalOffset: 0; shadowVerticalOffset: 0 }
    ShaderEffect {
      id: tear; anchors.fill: parent
      property variant src: plainTex
      property real amp: 0
      property real tick: 0
      property real split: 0
      property real slide: root.wS * .5 / width
      property real skew: .16 * height / width
      property real sheen: 0
      property real sheenAt: 0
      property real across: width * width / (width * width + height * height)
      property real lines: height / (root.wS * .045)
      property color acc: root.acc
      property color bad: win ? win.bad : "red"
      property color white: "white"
      fragmentShader: "forge/glitch.frag.qsb"
    }
  }
  // who has the notes: a solid bar in the theme's colour that pops in after the word and shudders once
  Item {
    id: notesBar; visible: false; width: barText.implicitWidth + root.barF * 1.5; height: root.barF * 1.7
    y: root.wY + root.wS * .7 + root.barF * 1.5 - height / 2; rotation: -1.4
    Rectangle { anchors.fill: parent; radius: root.barF * .3; color: root.acc; border { color: root.whitec; width: root.barF * .1 }
      layer.enabled: true; layer.effect: MultiEffect { shadowEnabled: true; shadowColor: root.acc; shadowBlur: 1; shadowHorizontalOffset: 0; shadowVerticalOffset: 0 } }
    Item { id: barGhost; anchors.fill: parent
      Text { anchors.centerIn: parent; anchors.horizontalCenterOffset: -root.barF * .12; text: barText.text; color: win ? win.bad : "red"; font: barText.font; textFormat: Text.PlainText }
      Text { anchors.centerIn: parent; anchors.horizontalCenterOffset: root.barF * .12; text: barText.text; color: "white"; font: barText.font; textFormat: Text.PlainText } }
    Text { id: barText; anchors.centerIn: parent; text: root.news && win ? win.notes(root.news.n) + " handed to " + root.news.who : ""; color: win ? win.bg : "black"; textFormat: Text.PlainText
      font { family: root.win && root.win.black ? root.win.black : "sans-serif"; weight: Font.Black; pixelSize: root.barF; letterSpacing: root.barF * .04 } }
  }
}
