// What a hand means, tried on points the recogniser really gave (points.json), moved, shaken and blended here.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { Signs, read } from '../../web/hands/signs.js'
const P = JSON.parse(readFileSync(new URL('./points.json', import.meta.url)))
let seed = 1
const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647 - .5
const A = 4 / 3

/** Points for a pose with its palm at x,y as the reader sees it (0 to 1, mirrored), shaken by `noise` of the picture. */
function hand({ pose = 'open', to = pose, t = 0, x = .5, y = .5, size = 1, noise = .0015 }) {
  return P[pose].map(([px, py], i) => { const q = P[to][i], mx = px + (q[0] - px) * t, my = py + (q[1] - py) * t
    return { x: 1 - x + (mx - .5) * size + rnd() * noise, y: y + (my - .5) * size + rnd() * noise } })
}
/** Plays steps of [ms, change] at `fps` and returns everything that happened, with the last look. */
function play(steps, { fps = 30, s = new Signs(), from = {} } = {}) {
  const did = []; let was = { gone: true, ...from }, t = s.t ?? 1000, look
  for (const [ms, change] of steps) {
    const n = Math.max(1, Math.round(ms * fps / 1000)), now = { x: .5, y: .5, pose: 'open', ...was, ...change }
    if (change.pose === undefined && change.gone === undefined) now.gone = was.gone
    if (change.pose) now.gone = false
    for (let i = 1; i <= n; i++) {
      t += 1000 / fps; const k = i / n, mix = key => (was[key] ?? now[key]) + (now[key] - (was[key] ?? now[key])) * k
      look = s.see(now.gone ? null : hand({ pose: was.gone ? now.pose : was.pose || now.pose, to: now.pose, t: was.gone ? 0 : k, x: mix('x'), y: mix('y'), size: now.size || 1, noise: now.noise }), t)
      for (const d of look.did) did.push({ ...d, t })
    }
    was = now
  }
  return { did, look, s, names: did.map(d => d.do), end: was }
}
const WAKE = [[100, { pose: 'open' }], [700, {}]]
const PINCH = [[130, { pose: 'pinch' }], [170, {}], [130, { pose: 'open' }], [200, {}]]

test('an open hand held still wakes, and only then', () => {
  assert.deepEqual(play(WAKE).names, ['wake'])
  assert.deepEqual(play([[100, { pose: 'open' }], [150, {}]]).names, [], 'too short')
  for (const pose of ['fist', 'up', 'down', 'pinch']) assert.deepEqual(play([[100, { pose }], [3000, {}]]).names, [], pose)
  assert.deepEqual(play([[100, { pose: 'open', size: .4 }], [2000, {}]]).names, [], 'somebody at the back of the room')
})
test('a waving hand never wakes it', () => {
  const wave = []; for (let i = 0; i < 20; i++) wave.push([140, { pose: 'open', x: i % 2 ? .7 : .3 }])
  assert.deepEqual(play(wave).names, [])
})
test('a pinch chooses where the hand was before it began', () => {
  // closing the fingers drags the palm down, as it does
  const { did, names } = play([...WAKE, [400, { x: .55 }], [400, {}], [130, { pose: 'pinch', y: .515 }], [150, {}], [130, { pose: 'open', y: .5 }], [200, {}]])
  assert.deepEqual(names, ['wake', 'shut', 'pick'])
  assert.ok(Math.abs(did[2].y - .5) < .02, 'y ' + did[2].y)
  assert.ok(did[2].x > .62 && did[2].x < .7, 'x ' + did[2].x)
})
test('a pinch that moves pulls, and one let go moving glides', () => {
  const { did, names } = play([...WAKE, [130, { pose: 'pinch' }], [100, {}], [400, { y: .35 }], [100, { pose: 'open', y: .32 }], [400, {}]])
  assert.equal(names[2], 'grab'); assert.ok(!names.includes('pick'))
  const far = did.filter(d => d.do === 'pull').reduce((n, d) => n + d.by, 0), v = did.find(d => d.do === 'let').v
  assert.ok(far < -.2 && far > -.5, 'pulled ' + far); assert.ok(v < -.5, 'glides at ' + v)
})
test('a pinch let go at rest does not glide', () => {
  const { did } = play([...WAKE, [130, { pose: 'pinch' }], [100, {}], [400, { y: .38 }], [500, {}], [130, { pose: 'open' }], [300, {}]])
  assert.equal(did.find(d => d.do === 'let').v, 0)
})
test('a pinch held and not moved was not meant', () => assert.deepEqual(play([...WAKE, [130, { pose: 'pinch' }], [1200, {}], [130, { pose: 'open' }], [200, {}]]).names, ['wake', 'shut']))
test('a lost hand lets the page go without a push', () => {
  const { did, names } = play([...WAKE, [130, { pose: 'pinch' }], [300, { y: .35 }], [500, { gone: true }]])
  assert.deepEqual(names.slice(-2), ['let', 'sleep']); assert.equal(did.at(-2).v, 0)
})
test('a fist, or a hand round a cup, pinches nothing and sleeps', () => assert.deepEqual(play([...WAKE, [200, { pose: 'fist' }], [1500, {}]]).names, ['wake', 'sleep']))
test('a hand held still stays on one spot', () => {
  const s = new Signs(), xs = []
  play(WAKE, { s }); let t = s.t
  for (let i = 0; i < 300; i++) { const l = s.see(hand({ noise: .004 }), t += 33); if (i > 30) xs.push(l.y) }
  const spread = Math.max(...xs) - Math.min(...xs)
  assert.ok(spread < .02, 'wandered ' + spread)
})
test('past the edge, coming back answers at once', () => {
  const { s, end } = play([...WAKE, [600, { x: .99 }], [300, {}]]), far = s.x
  assert.ok(far > .97)
  const back = play([[300, { pose: 'open', x: .93 }]], { s, from: { ...end } })
  assert.ok(back.look.x < far - .08, back.look.x + ' from ' + far)
})
test('near or far, the same movement goes the same way across the page', () => {
  const at = size => play([[100, { pose: 'open', size }], [700, {}], [500, { x: .5 + .08 * size }], [400, {}]]).look.x
  assert.ok(Math.abs(at(1) - at(.7)) < .03, at(1) + ' ' + at(.7))
})
test('fewer looks a second change nothing that happens', () => {
  for (const fps of [12, 15, 24, 60]) assert.deepEqual(play([...WAKE, [300, {}], ...PINCH.map(([ms, c]) => [ms * 1.3, c])], { fps }).names, ['wake', 'shut', 'pick'], fps + ' a second')
})
test('while a note is open only a held thumb counts, once', () => {
  const s = new Signs(); s.turn('thumb')
  assert.deepEqual(play([[100, { pose: 'open' }], [900, {}], ...PINCH, [300, { pose: 'fist' }], [800, {}]], { s }).names, [])
  assert.deepEqual(play([[100, { pose: 'up' }], [250, {}], [200, { gone: true }]], { s }).names, [], 'a glimpse')
  assert.deepEqual(play([[100, { pose: 'up' }], [2000, {}], [200, { gone: true }]], { s }).names, ['up'])
  assert.deepEqual(play([[100, { pose: 'down' }], [900, {}]], { s }).names, ['down'])
})
test('at rest nothing counts', () => { const s = new Signs(); s.turn('rest'); assert.deepEqual(play([...WAKE, ...PINCH], { s }).names, []) })
test('there is no sign that sends', () => {
  const all = new Set(); for (const mode of ['read', 'thumb', 'rest']) for (let i = 0; i < 40; i++) { const s = new Signs(); s.turn(mode); const poses = Object.keys(P)
    play(Array.from({ length: 30 }, () => [200 + 600 * (rnd() + .5), { pose: poses[Math.floor((rnd() + .5) * 5.99)], x: .5 + rnd() * .6, y: .5 + rnd() * .6 }]), { s }).names.forEach(n => all.add(n)) }
  assert.deepEqual([...all].sort(), ['down', 'grab', 'let', 'pick', 'pull', 'shut', 'sleep', 'up', 'wake'])
})
