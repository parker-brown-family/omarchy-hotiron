// The one page that sees the camera. It looks at a frame, forgets it, and tells the window what the hand is doing.
// No picture is drawn, kept or sent: what it draws is the hand's bones.
import { Signs } from '/signs.js'
const v = document.querySelector('video'), c = document.querySelector('canvas'), g = c.getContext('2d')
const signs = new Signs(), BONES = [[0, 1, 2, 3, 4], [0, 5, 6, 7, 8], [5, 9, 10, 11, 12], [9, 13, 14, 15, 16], [13, 17, 18, 19, 20], [0, 17]]
let by = v, view = null, look = null, opt = {}, seen = 0, busy = 0, fade = 0
const tell = m => console.debug(opt.nonce + JSON.stringify(m))
const WHY = { NotFoundError: 'No camera was found', NotReadableError: 'Another program is using the camera', NotAllowedError: 'The camera was refused', OverconstrainedError: 'No camera was found' }

window.eye = {
  async start(o) {
    opt = o
    try {
      if (!(await navigator.mediaDevices.enumerateDevices()).some(d => d.kind === 'videoinput')) throw Object.assign(Error(), { name: 'NotFoundError' })
      // The recogniser first, which takes a second or two, and the camera only once there is something to look with.
      const { GestureRecognizer, FilesetResolver } = await import('/vision_bundle.mjs')
      const gl = new OffscreenCanvas(1, 1).getContext('webgl2'), x = gl && gl.getExtension('WEBGL_debug_renderer_info')
      if (!gl) throw Error('This window has no WebGL, which the hand recogniser needs')
      // The graphics card is two to three times quicker than the processor, unless it is only pretended.
      const card = !/llvmpipe|swiftshader|software/i.test(gl.getParameter(x ? x.UNMASKED_RENDERER_WEBGL : gl.RENDERER))
      const files = await FilesetResolver.forVisionTasks('/wasm'), blank = document.createElement('canvas')
      blank.width = 640; blank.height = 480; blank.getContext('2d').fillRect(0, 0, 640, 480)
      const make = async delegate => {
        const it = await GestureRecognizer.createFromOptions(files, { baseOptions: { modelAssetPath: '/gesture_recognizer.task', delegate }, runningMode: 'VIDEO', numHands: 1 })
        it.recognizeForVideo(blank, performance.now())    // the first look is the slow one
        return it
      }
      look = await (card ? make('GPU').catch(() => make('CPU')) : make('CPU'))
      // Pretended graphics hand a film over as a blank picture. Through a plain canvas it arrives.
      if (!card) { by = new OffscreenCanvas(640, 480); by.pen = by.getContext('2d', { willReadFrequently: true }) }
      const film = await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: 640 }, height: { ideal: 480 }, frameRate: { ideal: 30 } } })
      film.getVideoTracks()[0].onended = () => tell({ what: 'failed', why: 'The camera went away' })
      v.srcObject = film; await v.play()
      tell({ what: 'ready', by: card ? 'card' : 'processor' })
      v.requestVideoFrameCallback(frame)
    } catch (e) { tell({ what: 'failed', why: WHY[e.name] || e.message }) }
  },
  turn: mode => signs.turn(mode),
}

function frame(now, meta) {
  v.requestVideoFrameCallback(frame)
  const t = performance.now()
  if (!look || !seen && t - busy < 110) return    // an empty chair gets nine looks a second
  busy = t
  if (by.pen) by.pen.drawImage(v, 0, 0, 640, 480)
  const hand = look.recognizeForVideo(by, t).landmarks[0] || null
  if (hand) seen = 1; else if (seen && ++seen > 12) seen = 0
  const s = signs.see(hand, t, v.videoWidth / v.videoHeight), took = performance.now() - t
  draw(s)
  const r = n => Math.round(n * 1e4) / 1e4
  if (s.there || s.did.length || window.told) tell({ what: 'hand', there: s.there, awake: s.awake, waking: r(s.waking), x: r(s.x), y: r(s.y), close: r(s.close), pinch: s.pinch, reach: s.reach ? [r(s.reach.x), r(s.reach.y)] : null,
    thumb: s.thumb, held: r(s.held), did: s.did, took: r(took), shot: r(performance.timeOrigin + (meta.captureTime || now)) })
  window.told = s.there
}

// A hand of light, on glass: bright while it counts, faint while it doesn't.
function draw(s) {
  const d = devicePixelRatio, w = c.clientWidth, h = c.clientHeight
  if (c.width !== Math.round(w * d) || c.height !== Math.round(h * d)) { c.width = Math.round(w * d); c.height = Math.round(h * d) }
  g.setTransform(d, 0, 0, d, 0, 0); g.clearRect(0, 0, w, h)
  fade = s.there ? Math.min(1, fade + .25) : 0
  if (!s.at) return
  // Until it wakes you see where you are in the camera. Awake, you see where you are on the page. The view glides between.
  const a = v.videoWidth / v.videoHeight, to = s.space ? [s.space[0] + s.space[2] / 2, s.space[1] + s.space[3] / 2, h * .72 / s.space[3]] : s.thumb ? [s.at[9].x, s.at[9].y, h * 1.9] : [a / 2, .5, h]
  view = view && fade > .3 ? view.map((n, i) => n + (to[i] - n) * .25) : to
  const [cx, cy, k] = view, on = q => [(q.x - cx) * k + w / 2, (q.y - cy) * k + h / 2], p = s.at.map(on)
  if (s.space) { const [x, y] = on({ x: s.space[0], y: s.space[1] }); g.globalAlpha = .3; g.strokeStyle = opt.ink; g.lineWidth = 1; g.beginPath(); g.roundRect(x, y, s.space[2] * k, s.space[3] * k, 4); g.stroke() }
  const counts = s.awake || s.thumb, lit = counts ? opt.hot : opt.ink, thin = Math.max(1.4, h / 52)
  g.globalAlpha = fade * (counts ? 1 : .35 + .5 * s.waking); g.lineCap = g.lineJoin = 'round'
  g.strokeStyle = lit; g.shadowColor = lit; g.shadowBlur = counts ? thin * 5 : 0; g.lineWidth = thin
  for (const b of BONES) { g.beginPath(); b.forEach((i, n) => n ? g.lineTo(...p[i]) : g.moveTo(...p[i])); g.stroke() }
  g.fillStyle = lit
  for (const i of [4, 8]) { g.beginPath(); g.arc(...p[i], thin * (1.4 + 1.6 * s.close), 0, 7); g.fill() }
  const held = s.thumb ? s.held : s.awake ? 0 : s.waking
  if (held > 0) { const m = p[9]; g.globalAlpha = fade; g.strokeStyle = opt.hot; g.lineWidth = thin * 1.6; g.beginPath(); g.arc(m[0], (m[1] + p[0][1]) / 2, h * .3, -Math.PI / 2, -Math.PI / 2 + held * 2 * Math.PI); g.stroke() }
}
