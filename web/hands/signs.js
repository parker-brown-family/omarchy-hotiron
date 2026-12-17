// What a hand means. No camera here: 21 points and a time go in, what the hand is doing comes out.
// Lengths are in hands: 1 is wrist to middle knuckle, about 10 cm, so it reads the same near the camera and far from it.
// The points are MediaPipe's: 0 wrist, 4 thumb tip, 5 8 first finger, 9 12 middle, 13 16 ring, 17 20 little.
const RULES = {
  wake: 350,          // ms an open hand is held still before it counts. Waving, scratching and reaching never hold still
  still: 1.2,         // hands a second, at most, while waking
  small: .09,         // of the picture's height: anyone further away is not the reader
  wide: 2.6, tall: 2.2, // the space the page is spread over, about 25 cm: what an arm bent at the elbow reaches without tiring
  shut: .30, open: .42, // thumb tip to finger tip. Two numbers, so a pinch doesn't flicker
  aim: 120,           // ms: a pinch moves the hand, so it lands where the hand was before it began
  slop: .16,          // a pinch that moves further than this is a pull
  tap: 700,           // a pinch held longer, going nowhere, was not meant
  lost: 250,          // ms without a hand before it sleeps
  odd: 700,           // ms as a fist, or round a cup, before it sleeps
  thumb: 500,         // ms a thumb is held
}
const far = (a, b) => Math.hypot(a.x - b.x, a.y - b.y)
const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v))

// The 1 euro filter (Casiez, Roussel, Vogel, CHI 2012): steady when slow, quick when fast.
class Steady {
  constructor(least, more) { this.least = least; this.more = more; this.v = null; this.d = 0 }
  see(v, dt) {
    if (this.v === null) { this.v = v; return v }
    const a = hz => 1 / (1 + 1 / (2 * Math.PI * hz * dt))
    this.d += a(1.5) * ((v - this.v) / dt - this.d)
    this.v += a(this.least + this.more * Math.abs(this.d)) * (v - this.v)
    return this.v
  }
}

export function read(hand, aspect) {
  const p = hand.map(q => ({ x: (1 - q.x) * aspect, y: q.y }))   // as in a mirror
  const size = Math.max(far(p[0], p[9]), far(p[5], p[17]) * 1.25) || 1e-6
  const up = (p[0].y - p[9].y) / (far(p[0], p[9]) || 1e-6)
  const long = [[8, 6], [12, 10], [16, 14], [20, 18]].map(([tip, mid]) => far(p[tip], p[0]) > far(p[mid], p[0]) * 1.1)
  const fingers = long.filter(Boolean).length
  const palm = [0, 5, 9, 13, 17].reduce((s, i) => ({ x: s.x + p[i].x / 5, y: s.y + p[i].y / 5 }), { x: 0, y: 0 })
  const others = p.filter((_, i) => i < 2 || i > 4).map(q => q.y), thumb = far(p[2], p[4])
  const lean = (p[2].y - p[4].y) / (thumb || 1e-6)
  return {
    p, size, palm, gap: far(p[4], p[8]) / size, reach: { x: (p[8].x - p[4].x) / size, y: (p[8].y - p[4].y) / size },
    open: fingers >= 3 && long[0] && long[1] && up > .6 && far(p[5], p[17]) > .4 * far(p[0], p[9]),
    usable: up > .25, fingers,
    thumb: fingers > 1 || thumb < .4 * size ? '' : lean > .7 && p[4].y < Math.min(...others) - .12 * size ? 'up' : lean < -.7 && p[4].y > Math.max(...others) + .12 * size ? 'down' : '',
  }
}

export class Signs {
  constructor(rules) { this.rules = { ...RULES, ...rules }; this.mode = 'read'; this.sleep() }
  sleep() { Object.assign(this, { awake: false, waking: 0, pinch: '', size: 0, trail: [], shutting: 0, opening: 0, oddly: 0, close: 0, x: .5, y: .5 }) }
  /** 'read': point, pinch, pull. 'thumb': only a thumb counts. 'rest': nothing does. */
  turn(mode) { if (mode !== this.mode) { this.mode = mode; this.sleep(); this.thumb = ''; this.held = 0; this.fired = false } }

  /** hand: 21 points from 0 to 1 in the picture, or null. Returns what to show, with `did`: what just happened. */
  see(hand, t, aspect = 4 / 3) {
    const R = this.rules, did = [], dt = clamp((t - (this.t ?? t - 33)) / 1000, .004, .25), now = hand && read(hand, aspect)
    this.t = t
    const seen = now && now.size >= R.small ? now : null
    if (seen) this.seen = t
    if (this.mode === 'thumb') this.byThumb(seen, dt, did)
    else if (this.mode === 'read') seen ? this.follow(seen, t, dt, did) : this.awake ? t - this.seen > R.lost && this.drop(did) : this.waking = Math.max(0, this.waking - dt * 3)
    return { there: !!seen, awake: this.awake, waking: this.waking, x: this.x, y: this.y, close: this.close, pinch: this.pinch, reach: seen && seen.reach, thumb: this.thumb || '', held: this.held || 0, did, at: seen && seen.p,
      space: this.awake ? [this.home.x - R.wide * this.size / 2, this.home.y - R.tall * this.size / 2, R.wide * this.size, R.tall * this.size] : null }
  }

  drop(did) { if (this.pinch === 'pull') did.push({ do: 'let', v: 0 }); this.sleep(); did.push({ do: 'sleep' }) }

  byThumb(h, dt, did) {
    const sign = h ? h.thumb : ''
    if (sign !== this.thumb) { this.thumb = sign; this.held = 0; this.fired = false }
    if (!sign || this.fired) return
    this.held = clamp(this.held + dt * 1000 / this.rules.thumb)
    if (this.held >= 1) { this.fired = true; did.push({ do: sign }) }
  }

  follow(h, t, dt, did) {
    const R = this.rules
    this.size = this.size ? this.size + clamp(dt * 1.5) * (h.size - this.size) : h.size
    if (!this.awake) {
      const was = this.was; this.was = h.palm
      const quick = was ? far(was, h.palm) / h.size / dt : 99
      this.waking = clamp(this.waking + (h.open && quick < R.still ? dt * 1000 / R.wake : -dt * 3))
      if (this.waking < 1) return
      // Wherever the hand woke is the middle of the page, so an elbow can stay on the desk.
      Object.assign(this, { awake: true, size: h.size, home: { ...h.palm }, fx: new Steady(1.6, 3), fy: new Steady(1.6, 3), trail: [], oddly: 0, was: null })
      did.push({ do: 'wake' })
    }
    let x = this.fx.see((h.palm.x - this.home.x) / this.size, dt) / R.wide + .5, y = this.fy.see((h.palm.y - this.home.y) / this.size, dt) / R.tall + .5
    // Past an edge the space comes along, so coming back answers at once.
    const ex = x - clamp(x), ey = y - clamp(y)
    if (ex) { this.home.x += ex * R.wide * this.size; this.fx.v -= ex * R.wide }
    if (ey && this.pinch !== 'pull') { this.home.y += ey * R.tall * this.size; this.fy.v -= ey * R.tall; y = clamp(y) }
    x = clamp(x)
    this.trail.push({ t, x, y }); while (this.trail.length > 2 && t - this.trail[0].t > 400) this.trail.shift()
    const ago = ms => this.trail.findLast(q => t - q.t >= ms) || this.trail[0]

    this.close = clamp((.9 - h.gap) / (.9 - R.shut))
    // A fist and a hand round a cup bring thumb and finger together too. Neither leaves two fingers out.
    this.shutting = h.gap < R.shut && h.fingers >= 2 ? this.shutting + 1 : 0
    this.opening = h.gap > R.open ? this.opening + 1 : 0
    if (!this.pinch && this.shutting >= 2) { const a = ago(R.aim); this.pinch = 'down'; this.began = t; this.from = { x, y }; this.x = a.x; this.y = a.y; did.push({ do: 'shut', ago: t - a.t }) }
    if (this.pinch === 'down') {
      const dx = Math.abs(x - this.from.x) * R.wide, dy = Math.abs(y - this.from.y) * R.tall
      if (this.opening >= 2) { if (t - this.began <= R.tap) did.push({ do: 'pick', x: this.x, y: this.y }); this.pinch = '' }
      else if (dy > R.slop && dy > dx) { this.pinch = 'pull'; did.push({ do: 'grab', x: this.x, y: this.y }); this.last = y }
      else if (dx > R.slop * 1.6) this.pinch = 'void'
    } else if (this.pinch === 'pull') {
      if (this.opening >= 2) {
        // How fast it was going before the fingers began to part, which is what was meant.
        const a = ago(200), b = ago(70), v = b.t > a.t ? (b.y - a.y) / (b.t - a.t) * 1000 : 0
        did.push({ do: 'let', v: Math.abs(v) > .25 ? v : 0 }); this.pinch = ''
      } else if (!this.opening) { did.push({ do: 'pull', by: y - this.last }); this.last = y }
    } else if (this.pinch === 'void' && this.opening >= 2) this.pinch = ''
    if (!this.pinch || this.pinch === 'pull') { this.x = x; this.y = clamp(y) }

    // Not a hand that is pointing any more: turned down, closed, or holding something.
    this.oddly = h.usable && (h.fingers >= 2 || this.pinch) ? 0 : this.oddly + dt * 1000
    if (this.oddly > R.odd) this.drop(did)
  }
}
