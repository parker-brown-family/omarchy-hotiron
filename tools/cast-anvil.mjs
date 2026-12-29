/* The strike's anvil and hammer head, cast as solid shapes, and the room their steel reflects.

     node tools/cast-anvil.mjs window/forge          (with "room" after it, only the room)

   Each body is a distance function melted into one closed surface, so there is no joint to gape: the anvil it replaces
   was an outline with a loose cone for a horn. The two halves are the same body cut along `cut`, for when the hammer
   breaks it. Needs balsam, from qt6-quick3d, and
   assimp, which balsam reads shapes with; Hotiron itself needs neither. Refuses to write a shape that isn't closed. */
import { execFileSync } from "node:child_process"
import { copyFileSync, mkdtempSync, readdirSync, rmSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { join } from "node:path"

const out = process.argv[2], H = 0.0085
const arc = (a, c, b, n = 22) => Array.from({ length: n }, (_, i) => { const u = (i + 1) / n, v = 1 - u; return [0, 1].map(k => v * v * a[k] + 2 * v * u * c[k] + u * u * b[k]) })
const outline = [[-.34, .44], [-.34, .28], ...arc([-.34, .28], [-.16, .24], [-.14, .11]), ...arc([-.14, .11], [-.17, .07], [-.30, .06]), [-.32, 0],
  [.32, 0], [.30, .06], ...arc([.30, .06], [.15, .08], [.13, .20]), [.14, .29], ...arc([.14, .29], [.20, .345], [.42, .35]), [.44, .44]]
const cut = [[.02, .44], [-.01, .37], [.03, .30], [-.02, .21], [.025, .12], [-.015, .05], [-.03, 0]]   // Forge.qml draws its glow along this

// ---- distances ----
function poly(P, x, y) {
  let d = 1e9, s = 1
  for (let i = 0, j = P.length - 1; i < P.length; j = i++) {
    const ex = P[j][0] - P[i][0], ey = P[j][1] - P[i][1], wx = x - P[i][0], wy = y - P[i][1], l = ex * ex + ey * ey
    const t = l ? Math.max(0, Math.min(1, (wx * ex + wy * ey) / l)) : 0, bx = wx - ex * t, by = wy - ey * t
    d = Math.min(d, bx * bx + by * by)
    const a = y >= P[i][1], b = y < P[j][1], c = ex * wy > ey * wx
    if (a && b && c || !a && !b && !c) s = -s
  }
  return s * Math.sqrt(d)
}
// the outline moved in by r, so blowing it back out by r rounds every corner
function inset(P, r) {
  const N = P.map((p, i) => { const n = P[(i + 1) % P.length], x = n[0] - p[0], y = n[1] - p[1], l = Math.hypot(x, y); return [-y / l, x / l] })
  return P.map((p, i) => { const a = N[(i + P.length - 1) % P.length], b = N[i], k = r / Math.max(1 + a[0] * b[0] + a[1] * b[1], .25); return [p[0] + (a[0] + b[0]) * k, p[1] + (a[1] + b[1]) * k] })
}
const smin = (a, b, k) => { const h = Math.max(k - Math.abs(a - b), 0) / k; return Math.min(a, b) - h * h * h * k / 6 }, smax = (a, b, k) => -smin(-a, -b, k)
const round = (r, ...d) => Math.min(Math.max(...d) + r, 0) + Math.hypot(...d.map(v => Math.max(v + r, 0))) - r
const box = (x, y, z, c, h, r) => round(r, Math.abs(x - c[0]) - h[0], Math.abs(y - c[1]) - h[1], Math.abs(z - c[2]) - h[2])
const inner = inset(outline, .024)
const block = (x, y, z) => { const a = poly(inner, x, y), b = Math.abs(z) - .15 + .024; return Math.min(Math.max(a, b), 0) + Math.hypot(Math.max(a, 0), Math.max(b, 0)) - .024 }
function horn(x, y, z) {
  const g = (x, y, z) => { const t = Math.max(0, (-.30 - x) / .47), p = 1 - t * t, c = .4395 - .0775 * Math.sqrt(Math.max(p, 0)); return ((y - c) / .0775) ** 2 + (z / .11) ** 2 - p }
  const e = .002, l = Math.hypot(g(x + e, y, z) - g(x - e, y, z), g(x, y + e, z) - g(x, y - e, z), g(x, y, z + e) - g(x, y, z - e)) / 2 / e
  return Math.max(g(x, y, z) / Math.max(l, 20), x + .2)
}
// how far left of the break a point is
function left(x, y) {
  if (y >= cut[0][1]) return x - cut[0][0]
  const found = cut.findIndex(p => p[1] <= y), i = found < 0 ? cut.length - 1 : found, a = cut[i - 1], b = cut[i], k = (b[0] - a[0]) / (b[1] - a[1])
  return (x - a[0] - (y - a[1]) * k) / Math.hypot(1, k)
}
const body = (x, y, z) => smin(block(x, y, z), horn(x, y, z), .035), face = (x, y, z) => box(x, y, z, [.05, .445, 0], [.345, .022, .118], .016)
const half = (f, side) => (x, y, z) => smax(f(x, y, z), side * left(x, y), .004)
const head = (x, y, z) => smin(box(x, y, z, [-.03, 0, 0], [.155, .078, .078], .026), smin(round(.012, Math.abs(x - .165) - .026, Math.hypot(y, z) - .086), round(.004, Math.abs(x - .12) - .05, Math.hypot(y, z) - .066), .02), .02)

// ---- a closed surface where a distance is nothing ----
function mesh(f, lo, hi) {
  const [nx, ny, nz] = lo.map((l, i) => Math.ceil((hi[i] - l) / H) + 1), V = new Float32Array(nx * ny * nz), at = (i, j, k) => i + nx * (j + ny * k)
  for (let k = 0; k < nz; k++) for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) V[at(i, j, k)] = f(lo[0] + i * H, lo[1] + j * H, lo[2] + k * H)
  const id = new Int32Array(V.length).fill(-1), pos = [], nor = [], idx = [], edges = [[0, 1], [2, 3], [4, 5], [6, 7], [0, 2], [1, 3], [4, 6], [5, 7], [0, 4], [1, 5], [2, 6], [3, 7]]
  const grad = (p, e) => { const g = [0, 1, 2].map(a => { const u = [...p], v = [...p]; u[a] += e; v[a] -= e; return f(...u) - f(...v) }), l = Math.hypot(...g) || 1; return [g.map(v => v / l), l / 2 / e] }
  for (let k = 0; k < nz - 1; k++) for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) {
    const c = Array.from({ length: 8 }, (_, m) => V[at(i + (m & 1), j + (m >> 1 & 1), k + (m >> 2))]), neg = c.filter(v => v < 0).length
    if (!neg || neg === 8) continue
    const s = [0, 0, 0]; let m = 0
    for (const [a, b] of edges) if (c[a] < 0 !== c[b] < 0) { const t = c[a] / (c[a] - c[b]); for (let q = 0; q < 3; q++) s[q] += (a >> q & 1) + t * ((b >> q & 1) - (a >> q & 1)); m++ }
    let p = [i, j, k].map((v, q) => lo[q] + (v + s[q] / m) * H)
    for (let r = 0; r < 3; r++) { const [n, l] = grad(p, .0008), d = Math.max(-H / 2, Math.min(H / 2, f(...p) / Math.max(l, .3))); p = p.map((v, q) => v - n[q] * d) }
    id[at(i, j, k)] = pos.length; pos.push(p); nor.push(grad(p, .0012)[0])
  }
  const step = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
  for (let k = 1; k < nz - 1; k++) for (let j = 1; j < ny - 1; j++) for (let i = 1; i < nx - 1; i++) for (let a = 0; a < 3; a++) {
    const o = V[at(i, j, k)] < 0, d = step[a], b = step[(a + 1) % 3], c = step[(a + 2) % 3]
    if (V[at(i + d[0], j + d[1], k + d[2])] < 0 === o) continue
    const v = (p, q) => id[at(i - p * b[0] - q * c[0], j - p * b[1] - q * c[1], k - p * b[2] - q * c[2])], A = v(0, 0), B = v(1, 0), C = v(1, 1), D = v(0, 1)
    idx.push(...o ? [[A, B, C], [A, C, D]] : [[A, C, B], [A, D, C]])
  }
  const seen = new Map()
  for (const t of idx) t.forEach((a, i) => { const b = t[(i + 1) % 3], key = Math.min(a, b) * 1e6 + Math.max(a, b); seen.set(key, (seen.get(key) || 0) + 1) })
  if ([...seen.values()].some(n => n % 2)) throw new Error("not closed")
  return { pos, nor, idx }
}

const tmp = mkdtempSync(join(tmpdir(), "anvil-"))
process.on("exit", () => rmSync(tmp, { recursive: true, force: true }))
const A = [[-.80, -.02, -.17], [.47, .49, .17]]
function cast(name, parts, [lo, hi]) {
  const chunks = [], views = [], accessors = [], prims = []; let at = 0, n = 0
  const add = (data, target, extra) => { const b = Buffer.from(data.buffer); views.push({ buffer: 0, byteOffset: at, byteLength: b.length, target }); accessors.push({ bufferView: views.length - 1, ...extra }); chunks.push(b); at += b.length; return accessors.length - 1 }
  for (const f of parts) {
    const m = mesh(f, lo, hi), count = m.pos.length, ends = w => [0, 1, 2].map(k => m.pos.reduce((a, p) => w(a, p[k]), m.pos[0][k]))
    prims.push({ attributes: { POSITION: add(new Float32Array(m.pos.flat()), 34962, { componentType: 5126, count, type: "VEC3", min: ends(Math.min), max: ends(Math.max) }),
      NORMAL: add(new Float32Array(m.nor.flat()), 34962, { componentType: 5126, count, type: "VEC3" }) },
      indices: add(new Uint32Array(m.idx.flat()), 34963, { componentType: 5125, count: m.idx.length * 3, type: "SCALAR" }), material: prims.length })
    n += m.idx.length
  }
  const src = join(tmp, name + ".gltf"), dir = join(tmp, name)
  writeFileSync(src, JSON.stringify({ asset: { version: "2.0" }, scene: 0, scenes: [{ nodes: [0] }], nodes: [{ mesh: 0, name }], meshes: [{ name, primitives: prims }], accessors, bufferViews: views,
    materials: parts.map((_, i) => ({ name: "part" + i, pbrMetallicRoughness: { baseColorFactor: [i, .5, .5, 1] } })), buffers: [{ byteLength: at, uri: "data:application/octet-stream;base64," + Buffer.concat(chunks).toString("base64") }] }))
  execFileSync("/usr/lib/qt6/bin/balsam", ["-o", dir, src], { stdio: ["ignore", "ignore", "inherit"], env: { ...process.env, QT_QPA_PLATFORM: "offscreen" } })
  const made = readdirSync(join(dir, "meshes"))
  if (made.length !== 1) throw new Error(`${name}: ${made.length} meshes`)
  copyFileSync(join(dir, "meshes", made[0]), join(out, name + ".mesh")); console.log(name, n, "triangles")
}

// ---- the room: dark but for its lamps, set where the anvil's top, its near side and the edge between them look ----
// It is written as brushed steel would show it, each point the light from all round it, so the window has nothing to work out.
function room() {
  const W = 128, R = 64, SPREAD = 7.5 * Math.PI / 180, ss = (a, b, x) => { x = Math.max(0, Math.min(1, (x - a) / (b - a))); return x * x * (3 - 2 * x) }
  const lamps = [   // across, down, half its width and height, softness, colour
    [.33, .15, .10, .09, .09, [.62, .62, .61]],     // the top
    [.90, .80, .13, .09, .09, [.24, .25, .28]],     // the near side
    [.90, .42, .11, .045, .03, [2.6, 2.6, 2.6]],    // the edge between them, and the length of the horn
    [.90, .22, .10, .03, .03, [.5, .5, .5]], [.60, .30, .04, .12, .03, [.9, .88, .84]], [.14, .35, .04, .12, .03, [.8, .82, .86]]]
  const all = []
  for (let j = 0; j < R; j++) for (let i = 0; i < W; i++) {
    const u = (i + .5) / W, v = (j + .5) / R, up = Math.PI * (.5 - v), way = 2 * Math.PI * u; let c = [.07, .073, .08].map((k, n) => k + (1 - v) * [.05, .053, .06][n])
    for (const [x, y, w, h, s, g] of lamps) {
      let d = Math.abs(u - x); d = Math.min(d, 1 - d)
      const l = (1 - ss(w - s, w + s, d)) * (1 - ss(h - s, h + s, Math.abs(v - y))); c = c.map((k, n) => k + l * g[n])
    }
    all.push({ c, at: [Math.cos(up) * Math.cos(way), Math.sin(up), Math.cos(up) * Math.sin(way)], area: Math.cos(up) })
  }
  const b = Buffer.alloc(W * R * 4), near = Math.cos(3 * SPREAD)
  all.forEach((p, o) => {
    let c = [0, 0, 0], sum = 0
    for (const q of all) {
      const dot = p.at[0] * q.at[0] + p.at[1] * q.at[1] + p.at[2] * q.at[2]
      if (dot > near) { const w = q.area * Math.exp(-((Math.acos(Math.min(1, dot)) / SPREAD) ** 2)); sum += w; for (let n = 0; n < 3; n++) c[n] += w * q.c[n] }
    }
    c = c.map(k => k / sum); const e = Math.ceil(Math.log2(Math.max(...c)) + 1e-9)
    c.forEach((k, n) => b[o * 4 + n] = Math.min(255, k * 256 / 2 ** e)); b[o * 4 + 3] = e + 128
  })
  writeFileSync(join(out, "room.hdr"), Buffer.concat([Buffer.from(`#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y ${R} +X ${W}\n`), b]))
}

if (process.argv[3] !== "room") {
  cast("anvil", [body, face], A); cast("anvil-left", [half(body, 1), half(face, 1)], A); cast("anvil-right", [half(body, -1), half(face, -1)], A)
  cast("hammer", [head], [[-.21, -.11, -.11], [.22, .11, .11]])
}
room()
