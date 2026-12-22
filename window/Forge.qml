import QtQuick
import QtQuick.Shapes
import QtQuick.Effects
import QtQuick3D
import QtQuick3D.Helpers
import QtQuick3D.Particles3D

// The strike: what sending looks like. The window lies down as a pane of glass, an anvil drops on it, the iron is struck,
// the glass shatters into the wallpaper and welds back as the next page. Worked out in docs/plans/strike, where
// strike.html draws the same beats from the same numbers; every frame here is a function of t and the settings.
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
  // "plastic": the same strike as a moulded toy on a dark stage, under hard lamps, with planets that are plainly models.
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
    cool.stop(); warming = false
    tl = timeline("waiting", 0); build()
    frozen.scheduleUpdate()
    news = null; gone = false; skipped = false; waiting = true; running = true; t = 0; started = Date.now()
    draw(0)                                 // the first frame drawn is the window, never the props where they were left
    forceActiveFocus()
  }
  // The answer decides the blows: three for a delivery, one dull one when the notes did not go, none while they wait.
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
  FrameAnimation { running: root.running; onTriggered: { var now = Date.now(); root.t += Math.min(root.stride, Math.max(0, now - root.started) / 1000); root.started = now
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
  function timeline(kind, hold) {
    var c = cfg, p = pk(), good = kind === "good"
    var lands = [0.40, 0.56, 0.67, 0.75].slice(0, c.clunks || 4), last = lands[lands.length - 1]
    var iron = [last - .03, last + .25], hammer = [iron[1] - .10, iron[1] + .06]
    var n = good ? (c.strikes || 3) : kind === "dud" ? 1 : 0, gap = Math.max(c.gap || .36, (c.swing || .16) + .2)
    var first = hammer[1] + .04 + hold + (c.swing || .16), strikes = []
    if (kind === "waiting") first = 1e6
    for (var i = 0; i < n; i++) strikes.push(first + i * gap)
    var smash = n ? strikes[n - 1] : hammer[1] + .04 + hold, r = (c.rebuild || 1.35) / 1.35, back0 = smash + (c.gone || .47)
    var x = { tilt: [.03, .28], fall: .06, lands: lands, iron: iron, hammer: hammer, strikes: strikes, smash: smash, swing: c.swing || .16,
      s1: n ? strikes[0] : 1e6, s2: n >= 2 ? strikes[n - 2] : n ? smash : 1e6, word: glitchy ? [smash + .04, smash + .04 + (c.hold || 2.25)] : [smash + .18, smash + .18 + Math.max(.3, (c.gone || .47) + .08)],
      back: [back0, back0 + .36 * r, .26 * r], weld: [back0 + .57 * r, back0 + .97 * r], untilt: [back0 + .73 * r, back0 + 1.15 * r], end: back0 + 1.35 * r,
      lift: 1e6, away: smash + .1 }
    if (good) x.end = Math.max(x.end, x.word[1] + .04)  // the word stays until it has been read, over the weld
    if (kind === "waiting") { x.untilt = [1e6, 1e6]; x.end = 1e6; x.lift = 1e6; x.smash = 1e6; x.away = 1e6; x.word = [1e6, 1e6]; x.back = [1e6, 1e6, 1]; x.weld = [1e6, 1e6] }
    else if (!good) { x.lift = smash + .28; x.untilt = [smash + .4, smash + .85]; x.end = smash + 1.0; x.word = [1e6, 1e6]; x.back = [1e6, 1e6, 1]; x.weld = [1e6, 1e6]; x.smash = 1e6; x.away = 1e6 }
    var sc = function(v) { return Array.isArray(v) ? v.map(sc) : v >= 1e6 ? v : v * p }
    for (var k in x) x[k] = sc(x[k])
    x.good = good; x.cold = kind === "dud"; x.kind = kind
    return x
  }

  // ---- small maths ----
  function clamp(x, a, b) { return Math.min(b === undefined ? 1 : b, Math.max(a === undefined ? 0 : a, x)) }
  function seg(t, a, b) { return b > a ? clamp((t - a) / (b - a)) : (t >= b ? 1 : 0) }
  function eOutC(u) { return 1 - Math.pow(1 - u, 3) }
  function eInC(u) { return u * u * u }
  function eInOutC(u) { return u < .5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2 }
  function eOutBack(u, s) { s = s === undefined ? 1.70158 : s; return 1 + (s + 1) * Math.pow(u - 1, 3) + s * Math.pow(u - 1, 2) }
  function imp(t, t0, k) { return t >= t0 ? Math.exp(-(t - t0) * k) : 0 }
  function hh(i, k) { var x = Math.sin(i * 127.1 + k * 311.7) * 43758.5453; return x - Math.floor(x) }
  function rng(seed) { return function() { seed |= 0; seed = seed + 0x6D2B79F5 | 0; var x = Math.imul(seed ^ seed >>> 15, 1 | seed); x = x + Math.imul(x ^ x >>> 7, 61 | x) ^ x; return ((x ^ x >>> 14) >>> 0) / 4294967296 } }

  // ---- the break pattern: rays and rings round where the anvil lands, the same seed as the workshop ----
  readonly property real pw: 3.2
  readonly property real ph: 2.0
  readonly property var cc: ({ x: 0.18, y: -0.12 })
  readonly property real yaw: -0.32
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

  // ---- the anvil: the workshop's outline in two halves split along a jagged cut, extruded and lit flat ----
  function quadPts(p0, c, p1) { var o = []; for (var i = 1; i <= 6; i++) { var u = i / 6, v = 1 - u; o.push([v * v * p0[0] + 2 * v * u * c[0] + u * u * p1[0], v * v * p0[1] + 2 * v * u * c[1] + u * u * p1[1]]) } return o }
  readonly property var cut: [[0.02, 0.44], [-0.01, 0.37], [0.03, 0.30], [-0.02, 0.21], [0.025, 0.12], [-0.015, 0.05], [-0.03, 0]]
  readonly property var rightPts: [[-0.03, 0], [0.32, 0], [0.30, 0.06]].concat(quadPts([0.30, 0.06], [0.15, 0.08], [0.13, 0.20]), [[0.14, 0.29]], quadPts([0.14, 0.29], [0.20, 0.345], [0.42, 0.35]), [[0.44, 0.44], [0.02, 0.44]], cut.slice(1, -1))
  readonly property var leftPts: [[0.02, 0.44], [-0.34, 0.44], [-0.34, 0.28]].concat(quadPts([-0.34, 0.28], [-0.16, 0.24], [-0.14, 0.11]), quadPts([-0.14, 0.11], [-0.17, 0.07], [-0.30, 0.06]), [[-0.32, 0], [-0.03, 0]], cut.slice(1, -1).reverse())
  function extrude(pts, capsOnly) {
    var D = 0.12, pos = [], nor = [], idx = [], n = pts.length, i, area = 0
    for (i = 0; i < n; i++) area += pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1]
    if (area < 0) pts = pts.slice().reverse()
    // the two faces, by clipping ears off the outline
    var rest = pts.map(function(p, i) { return i }), tris = [], guard = 0
    function inside(p, a, b, c) { var d = function(u, v, w) { return (u[0] - w[0]) * (v[1] - w[1]) - (v[0] - w[0]) * (u[1] - w[1]) }; var d1 = d(p, a, b), d2 = d(p, b, c), d3 = d(p, c, a); return !((d1 < 0 || d2 < 0 || d3 < 0) && (d1 > 0 || d2 > 0 || d3 > 0)) }
    while (rest.length > 3 && guard++ < 500) for (i = 0; i < rest.length; i++) {
      var a = pts[rest[(i + rest.length - 1) % rest.length]], b = pts[rest[i]], c = pts[rest[(i + 1) % rest.length]]
      if ((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) <= 0) continue
      var ear = true; for (var j = 0; j < rest.length && ear; j++) { var q = pts[rest[j]]; if (q !== a && q !== b && q !== c && inside(q, a, b, c)) ear = false }
      if (!ear) continue
      tris.push([rest[(i + rest.length - 1) % rest.length], rest[i], rest[(i + 1) % rest.length]]); rest.splice(i, 1); break }
    if (rest.length === 3) tris.push(rest.slice())
    ;[D, -D].forEach(function(z) { tris.forEach(function(t) { var o = z > 0 ? t : [t[0], t[2], t[1]]
      o.forEach(function(k) { idx.push(pos.length); pos.push(Qt.vector3d(pts[k][0], pts[k][1], z)); nor.push(Qt.vector3d(0, 0, z > 0 ? 1 : -1)) }) }) })
    if (!capsOnly) for (i = 0; i < n; i++) { var p0 = pts[i], p1 = pts[(i + 1) % n], nx = p1[1] - p0[1], ny = -(p1[0] - p0[0]), l = Math.hypot(nx, ny) || 1, N = Qt.vector3d(nx / l, ny / l, 0), b0 = pos.length
      pos.push(Qt.vector3d(p0[0], p0[1], D), Qt.vector3d(p1[0], p1[1], D), Qt.vector3d(p1[0], p1[1], -D), Qt.vector3d(p0[0], p0[1], -D)); nor.push(N, N, N, N)
      idx.push(b0, b0 + 2, b0 + 1, b0, b0 + 3, b0 + 2) }
    return { pos: pos, nor: nor, idx: idx }
  }
  // moulded: corners eased, and the edge between face and side rolled over, so a lamp runs along it
  function eased(pts, r) {
    var o = [], n = pts.length
    for (var i = 0; i < n; i++) { var a = pts[(i + n - 1) % n], b = pts[i], c = pts[(i + 1) % n]
      var la = Math.hypot(a[0] - b[0], a[1] - b[1]), lc = Math.hypot(c[0] - b[0], c[1] - b[1]), ra = Math.min(r, la * .4), rc = Math.min(r, lc * .4)
      var p0 = [b[0] + (a[0] - b[0]) * ra / la, b[1] + (a[1] - b[1]) * ra / la], p1 = [b[0] + (c[0] - b[0]) * rc / lc, b[1] + (c[1] - b[1]) * rc / lc]
      o.push(p0); o = o.concat(quadPts(p0, b, p1)) }
    return o
  }
  function moulded(pts, D, r) {
    var area = 0, i, k, n = pts.length
    for (i = 0; i < n; i++) area += pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1]
    if (area < 0) pts = pts.slice().reverse()
    pts = eased(pts, r * 1.4); n = pts.length
    var N = pts.map(function(b, i) { var a = pts[(i + n - 1) % n], c = pts[(i + 1) % n], x = c[1] - a[1], y = a[0] - c[0], l = Math.hypot(x, y) || 1; return [x / l, y / l] })
    var pos = [], nor = [], idx = [], K = 6, rings = []
    for (k = 0; k <= K; k++) { var th = Math.PI / 2 * (1 - k / K); rings.push([r * (1 - Math.cos(th)), D - r + r * Math.sin(th), Math.cos(th), Math.sin(th)]) }
    for (k = K; k >= 0; k--) rings.push([rings[k][0], -rings[k][1], rings[k][2], -rings[k][3]])
    rings.forEach(function(q) { for (i = 0; i < n; i++) { pos.push(Qt.vector3d(pts[i][0] - N[i][0] * q[0], pts[i][1] - N[i][1] * q[0], q[1])); nor.push(Qt.vector3d(N[i][0] * q[2], N[i][1] * q[2], q[3])) } })
    for (k = 0; k < rings.length - 1; k++) for (i = 0; i < n; i++) { var a = k * n + i, b = k * n + (i + 1) % n, c = a + n, d = b + n; idx.push(a, c, b, b, c, d) }
    var cap = extrude(pts.map(function(p, i) { return [p[0] - N[i][0] * r, p[1] - N[i][1] * r] }), true), b0 = pos.length
    cap.pos.forEach(function(p) { pos.push(Qt.vector3d(p.x, p.y, p.z > 0 ? D : -D)) }); cap.nor.forEach(function(v) { nor.push(v) }); cap.idx.forEach(function(v) { idx.push(v + b0) })
    return { pos: pos, nor: nor, idx: idx }
  }
  function block(w, h) { return [[-w, -h], [w, -h], [w, h], [-w, h]] }
  readonly property var leftMesh: plastic ? moulded(leftPts, .15, .024) : extrude(leftPts)
  readonly property var rightMesh: plastic ? moulded(rightPts, .15, .024) : extrude(rightPts)
  readonly property var plateMesh: plastic ? moulded(block(.345, .118), .022, .018) : null
  readonly property var headMesh: plastic ? moulded(block(.19, .085), .085, .03) : null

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
    var k = cfg.sparks === undefined ? 1 : cfg.sparks, b = [], top = Qt.vector3d(0.12, 0, 0.6)
    tl.lands.forEach(function(tl, i) { b.push({ t: tl, n: [26, 12, 8, 6][i] * k, at: Qt.vector3d(0, 0, 0.02), kind: "dust" }) })
    tl.strikes.forEach(function(ts, i) { var last = i === tl.strikes.length - 1
      b.push({ t: ts, n: (!tl.good ? 30 : last ? 560 : 320 + 60 * i) * k, at: top, kind: !tl.good ? "dud" : last ? "smash" : "blow" }) })
    bursts = b; fired = 0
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
      x += e * Math.sin(ph + q[0] * 7); y += e * 1.2 * Math.sin(ph * 1.37 + q[0] * 3); r += e * .22 * Math.sin(ph * .8 + 1); z -= a * 1.4 * Math.exp(-(t - q[0]) * 22) })
    return { x: x, y: y, z: z, r: r }
  }
  function anvilH(t) {
    var L = tl.lands
    if (t < tl.fall) return 99
    if (t < L[0]) { var u = (t - tl.fall) / (L[0] - tl.fall); return 3.4 * (1 - u * u) }
    for (var i = 0; i < L.length - 1; i++) if (t < L[i + 1]) { var s = (t - L[i]) / (L[i + 1] - L[i]); return 4 * [.07, .03, .012][i] * s * (1 - s) }
    return 0
  }
  readonly property real aStrike: -0.9
  readonly property real aRaised: -2.85
  function hammerA(t) {
    var S = tl.strikes, sw = tl.swing, last = S.length - 1
    for (var i = 0; i <= last; i++) { var ts = S[i], fin = i === last && tl.good
      if (t >= ts - sw && t < ts) return aRaised + (aStrike - aRaised) * eInC(seg(t, ts - sw, ts))
      if (t >= ts && t < ts + .07) return aStrike - .32 * eOutC(seg(t, ts, ts + .07))
      if (!fin && t >= ts + .07 && t < ts + .2) return (aStrike - .32) + (aRaised - aStrike + .32) * eInOutC(seg(t, ts + .07, ts + .2))
      if (fin && t >= ts + .07) return aStrike - .32 - 1.2 * eInC(seg(t, ts + .07, ts + .35)) }
    return aRaised
  }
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
    camera.position = Qt.vector3d(sh.x, sh.y - .12 * lean, camD + sh.z - .5 * lean); camera.eulerRotation.z = sh.r * deg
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
    if (ft > 0) { var fall = 6 * ft * ft + .4 * ft
      ax += -fall * Math.sin(-yaw); ay += fall * Math.cos(-yaw); az = -fall
      leftHalf.position = Qt.vector3d(-split - .35 * ft, 0, 0); rightHalf.position = Qt.vector3d(split + .35 * ft, 0, 0)
      leftHalf.eulerRotation = Qt.vector3d(0, .5 * ft * deg, .9 * ft * deg); rightHalf.eulerRotation = Qt.vector3d(0, 0, -1.1 * ft * deg) }
    anvil.position = Qt.vector3d(ax, ay, az); anvil.eulerRotation = Qt.vector3d(rx * deg, ry * deg, rz * deg)
    anvilCrack.opacity = t < tl.s1 ? 0 : clamp(.9 + .8 * imp(t, tl.s1, 6) + (tl.strikes.length > 1 ? .8 * imp(t, tl.s2, 6) : 0) - (ft > .4 ? (ft - .4) * 2 : 0) - (!good ? seg(t, tl.lift, tl.lift + .3) : 0))
    shadow.visible = h < 50 && ft < 0; shadow.opacity = clamp(1 - h / 2.2) * .9; shadow.scale = Qt.vector3d(.015 * (1 + Math.min(h, 3) * .4), .0066 * (1 + Math.min(h, 3) * .4), 1)
    // the iron and the tongs
    var ironIn = seg(t, tl.iron[0], tl.iron[1]), away2 = eInC(seg(t, tl.smash + .02, tl.smash + .3))
    iron.visible = t >= tl.iron[0] && t < tl.smash + .5
    var settle = .025 * imp(t, tl.iron[1], 14) * Math.sin((t - tl.iron[1]) * 40), jolt = 0
    tl.strikes.forEach(function(ts) { jolt += .02 * imp(t, ts, 25) })
    iron.position = Qt.vector3d(0.12 - 2.5 * (1 - eOutC(ironIn)) - 2.9 * away2, -.5 * (1 - eOutC(ironIn)) - .3 * away2, 0.57 + 1.5 * (1 - eOutC(ironIn)) + Math.max(settle, 0) - jolt + 2.4 * away2 + lift)
    iron.eulerRotation = Qt.vector3d(0, (.5 * (1 - eOutC(ironIn)) - .6 * away2) * deg, 0)
    var blows = good ? tl.strikes.length - 1 : 0, flat = 1
    for (i = 0; i < blows; i++) flat -= .26 / Math.max(1, blows) * seg(t, tl.strikes[i], tl.strikes[i] + .03)
    bar.scale = Qt.vector3d(.0046 * (1 + (1 - flat) * .5), .0006 * (1 + (1 - flat) * .3), .0006 * flat)
    var heat = tl.cold ? 0 : 1 + (good ? 0 : .25 * Math.sin(Math.max(0, t - tl.iron[1]) * 9)); tl.strikes.forEach(function(ts) { if (good) heat += 1.2 * imp(t, ts, 8) })  // waiting, it breathes
    ironLight.brightness = iron.visible ? 2.2 * heat : 0; heatGlow = heat
    // the hammer
    hammer.visible = t >= tl.hammer[0] && t < Math.min(tl.smash + .4, !good ? tl.lift + .6 : 1e9)
    var hin = 1 - eOutC(seg(t, tl.hammer[0], tl.hammer[1])), hout = eInC(seg(t, tl.smash + .1, tl.smash + .38))
    hammer.position = Qt.vector3d(pivot.x + 2.2 * hin + 1.2 * hout, pivot.y - .3 * hin, pivot.z + 1.2 * hin + 1.6 * hout + lift)
    hammer.eulerRotation = Qt.vector3d(0, -hammerA(t) * deg, 0)
    // sparks fired as t passes their moment
    while (fired < bursts.length && bursts[fired].t <= t) { var b = bursts[fired++]; if (t - b.t < .15) fire(b) }
    // flash and words
    var fa = 0, f = cfg.flash === undefined ? 1 : cfg.flash
    fa += .9 * imp(t, 0, 9) * .5
    tl.lands.forEach(function(tl, i) { fa += [.35, .18, .1, .06][i] * imp(t, tl, 14) })
    tl.strikes.forEach(function(ts, i) { fa += (!good ? .25 : i === tl.strikes.length - 1 ? 1.1 : .7) * imp(t, ts, i === tl.strikes.length - 1 ? 3.5 : 8) })
    flashA = clamp(fa * f); whiteA = good && t >= tl.smash ? Math.exp(-(t - tl.smash) * 14) * Math.min(1, f) : 0
    var w = cfg.words === false || glitchy ? 0 : seg(t, tl.word[0], tl.word[0] + .12) * (1 - seg(t, tl.word[1] - .14, tl.word[1]))
    word.opacity = w; word.scale = 1.18 - .18 * eOutC(seg(t, tl.word[0], tl.word[0] + .35))
    view3d.x = sh.x * 60; view3d.y = -sh.y * 60
    drawWord(t, good)
    if (good && !gone && !warming && t >= tl.away) { gone = true; away() }   // the warm-up's frame never moves the window on
  }
  property real dim: 1
  property real flashA: 0
  property real whiteA: 0
  property real heatGlow: 0
  readonly property vector3d pivot: { var a = -aStrike, x = 0.2 * Math.cos(a) + (-1.15) * Math.sin(a), z = -0.2 * Math.sin(a) + (-1.15) * Math.cos(a); return Qt.vector3d(0.12 - x, 0, 0.6 - z) }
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

  View3D {
    id: view3d
    width: root.warming ? 256 : parent.width; height: root.warming ? 160 : parent.height
    environment: ExtendedSceneEnvironment {
      backgroundMode: SceneEnvironment.Color; clearColor: root.plastic ? "#05040c" : win.bg
      lightProbe: root.plastic ? lamps : null; probeExposure: 1.6
      tonemapMode: SceneEnvironment.TonemapModeNone
      antialiasingMode: SceneEnvironment.MSAA; antialiasingQuality: SceneEnvironment.High
      glowEnabled: view3d.width >= 128 && view3d.height >= 128; glowStrength: 1.1; glowIntensity: 0.9; glowBloom: 0.4; glowHDRMinimumValue: 1.0  // smaller, the glow's last buffer has no height
      glowLevel: ExtendedSceneEnvironment.GlowLevel.One | ExtendedSceneEnvironment.GlowLevel.Two | ExtendedSceneEnvironment.GlowLevel.Three
    }
    Texture { id: lamps; source: root.plastic ? "forge/lamps.png" : "" }
    PrincipledMaterial { id: steel; baseColor: root.plastic ? root.toyc : root.steelc; metalness: root.plastic ? 0 : 0.15; roughness: root.plastic ? .22 : 0.42; clearcoatAmount: root.plastic ? 1 : 0; clearcoatRoughnessAmount: .03 }  // no world for metal to reflect here, so mostly not metal
    PrincipledMaterial { id: steelDark; baseColor: root.plastic ? root.toyDark : Qt.darker(root.steelc, 1.5); metalness: root.plastic ? 0 : 0.15; roughness: root.plastic ? .25 : 0.5; clearcoatAmount: root.plastic ? 1 : 0; clearcoatRoughnessAmount: .04 }
    PrincipledMaterial { id: facing; baseColor: root.mixc(root.steelc, root.whitec, .35); metalness: .3; roughness: .25 }
    PrincipledMaterial { id: shaft; baseColor: root.mixc(win.paneFill, root.acc, .35); roughness: .65 }
    PrincipledMaterial { id: cream; baseColor: "#c9b28c"; roughness: .3; clearcoatAmount: 1; clearcoatRoughnessAmount: .04 }
    PerspectiveCamera { id: camera; fieldOfView: 34; clipNear: 0.05; clipFar: 60; position: Qt.vector3d(0, 0, root.camD) }
    DirectionalLight { eulerRotation: Qt.vector3d(-40, -25, 0); brightness: root.plastic ? 1.5 : 1.7; color: root.plastic ? "#fff1d8" : "white"; ambientColor: root.plastic ? Qt.rgba(.05, .04, .10, 1) : Qt.rgba(0.32, 0.33, 0.36, 1) }  // with a sky's worth of fill, as the workshop had
    DirectionalLight { eulerRotation: Qt.vector3d(-30, 160, 0); brightness: root.plastic ? 1.1 : 1.8; color: root.plastic ? "#6a5cff" : root.acc }
    // the wallpaper behind the glass
    Model {
      visible: root.plastic || !!win.model.ground
      source: "#Rectangle"; z: -7
      readonly property real vh: 2 * (root.camD + 7) * Math.tan(34 * Math.PI / 360) * 1.3
      readonly property real vw: vh * root.width / Math.max(1, root.height)
      scale: vw / vh > 1.6 ? Qt.vector3d(vw / 100, vw / 1.6 / 100, 1) : Qt.vector3d(vh * 1.6 / 100, vh / 100, 1)
      materials: PrincipledMaterial { lighting: PrincipledMaterial.NoLighting; baseColorMap: Texture { source: root.plastic ? "forge/night.png" : win.model.ground ? "file://" + win.model.ground : "" } }
    }
    // the stage behind the glass: a chequered floor, and planets hung on it
    Node {
      visible: root.plastic
      Model { source: "#Rectangle"; position: Qt.vector3d(0, -1.45, -4.2); eulerRotation.x: -90; scale: Qt.vector3d(.18, .056, 1)
        materials: PrincipledMaterial { lighting: PrincipledMaterial.NoLighting; baseColorMap: Texture { source: root.plastic ? "forge/floor.png" : ""; scaleU: 9; scaleV: 2.8; generateMipmaps: true; mipFilter: Texture.Linear; tilingModeHorizontal: Texture.Repeat; tilingModeVertical: Texture.Repeat } } }
      Model { source: "#Sphere"; position: Qt.vector3d(-2.75, 1.72, -5); scale: Qt.vector3d(.0125, .0125, .0125); materials: PrincipledMaterial { baseColor: "#c4552a"; roughness: .3; clearcoatAmount: 1; clearcoatRoughnessAmount: .08; baseColorMap: Texture { source: root.plastic ? "forge/planet.png" : "" } } }
      Model { source: "#Sphere"; position: Qt.vector3d(2.35, 2.0, -5.6); scale: Qt.vector3d(.0065, .0065, .0065); materials: cream }
      Model { source: "#Cylinder"; position: Qt.vector3d(2.35, 2.0, -5.6); eulerRotation: Qt.vector3d(14, 0, 18); scale: Qt.vector3d(.0125, .00008, .0125); materials: PrincipledMaterial { baseColor: "#4a78d8"; roughness: .25; clearcoatAmount: 1 } }
      Model { source: "#Sphere"; position: Qt.vector3d(.75, 2.35, -6.2); scale: Qt.vector3d(.0026, .0026, .0026); materials: steelDark }
    }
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
              Node { id: leftHalf
                Model { materials: steel
                  geometry: ProceduralMesh { positions: root.leftMesh.pos; normals: root.leftMesh.nor; indexes: root.leftMesh.idx } }
                Model { visible: root.plastic; source: "#Sphere"; position: Qt.vector3d(-0.33, 0.362, 0); scale: Qt.vector3d(.0088, .00155, .0022); materials: steel }
                Model { visible: !root.plastic; source: "#Cone"; position: Qt.vector3d(-0.54, 0.36, 0); eulerRotation.z: 90; scale: Qt.vector3d(.0017, .004, .0021); materials: steel } }
              Node { id: rightHalf
                Model { materials: steel
                  geometry: ProceduralMesh { positions: root.rightMesh.pos; normals: root.rightMesh.nor; indexes: root.rightMesh.idx } }
                Model { visible: !root.plastic; source: "#Cube"; position: Qt.vector3d(0.07, 0.446, 0); scale: Qt.vector3d(.0074, .00012, .0023); materials: facing }
                Model { visible: root.plastic; position: Qt.vector3d(0.05, 0.445, 0); eulerRotation.x: 90; materials: cream; geometry: ProceduralMesh { positions: root.plateMesh ? root.plateMesh.pos : []; normals: root.plateMesh ? root.plateMesh.nor : []; indexes: root.plateMesh ? root.plateMesh.idx : [] } } } }
            Model { id: anvilCrack; source: "#Cube"; position: Qt.vector3d(0.0, 0.146, 0.3); scale: Qt.vector3d(.00025, .00005, .0049)
              materials: PrincipledMaterial { lighting: PrincipledMaterial.NoLighting; baseColor: root.hotc; emissiveFactor: Qt.vector3d(3, 3, 3); emissiveMap: null } }
          }
          Node {
            id: iron
            Model { id: bar; source: "#Cube"; materials: PrincipledMaterial { lighting: PrincipledMaterial.NoLighting
              baseColor: root.failed ? root.mixc(root.steelc, root.acc, .25) : root.mixc(root.acc, root.white, .35)
              emissiveFactor: root.failed ? Qt.vector3d(0, 0, 0) : Qt.vector3d(1.6 * root.heatGlow, 1.6 * root.heatGlow, 1.6 * root.heatGlow) } }
            PointLight { id: ironLight; z: 0.1; color: root.acc; brightness: 0; constantFade: 1; linearFade: 1.2; quadraticFade: 0.6 }
            // the tongs
            Node { x: -0.18
              Model { source: "#Cylinder"; position: Qt.vector3d(-0.535, -0.267, 0.401 + 0.045); rotation: Quaternion.fromAxisAndAngle(Qt.vector3d(0.6, 0, 0.8), 111.8); scale: Qt.vector3d(.00032, .0125, .00032); materials: steelDark }
              Model { source: "#Cylinder"; position: Qt.vector3d(-0.535, -0.267, 0.401 - 0.045); rotation: Quaternion.fromAxisAndAngle(Qt.vector3d(0.6, 0, 0.8), 111.8); scale: Qt.vector3d(.00032, .0125, .00032); materials: steelDark }
              Model { source: "#Cube"; position: Qt.vector3d(-0.02, 0, 0.043); scale: Qt.vector3d(.002, .0005, .00022); materials: steelDark }
              Model { source: "#Cube"; position: Qt.vector3d(-0.02, 0, -0.043); scale: Qt.vector3d(.002, .0005, .00022); materials: steelDark } }
          }
          Node {
            id: hammer
            Model { source: "#Cylinder"; z: -0.45; eulerRotation.x: 90; scale: root.plastic ? Qt.vector3d(.0007, .014, .0007) : Qt.vector3d(.0005, .014, .0005); materials: root.plastic ? steelDark : shaft }
            Model { visible: !root.plastic; source: "#Cube"; z: -1.15; scale: Qt.vector3d(.0034, .0012, .0012); materials: steel }
            Model { visible: root.plastic; z: -1.15; materials: cream; geometry: ProceduralMesh { positions: root.headMesh ? root.headMesh.pos : []; normals: root.headMesh ? root.headMesh.nor : []; indexes: root.headMesh ? root.headMesh.idx : [] } }
            Model { visible: !root.plastic; source: "#Cylinder"; position: Qt.vector3d(0.18, 0, -1.15); eulerRotation.z: 90; scale: Qt.vector3d(.0014, .0004, .0014); materials: facing }
          }
          ParticleSystem3D {
            id: sparkSystem
            SpriteParticle3D { id: sparkParticle; maxAmount: 3000; color: root.hotc; colorVariation: Qt.vector4d(.15, .15, .15, 0)
              sprite: Texture { sourceItem: dot }
              particleScale: 0.022; billboard: true; blendMode: SpriteParticle3D.Screen; fadeOutDuration: 250; fadeInDuration: 0 }
            ParticleEmitter3D { id: sparkEmitter; particle: sparkParticle; emitRate: 0; lifeSpan: 700; lifeSpanVariation: 300; particleScaleVariation: 0.5
              velocity: VectorDirection3D { direction: Qt.vector3d(0, 0, 2); directionVariation: Qt.vector3d(3, 3, 1.5) } }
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
