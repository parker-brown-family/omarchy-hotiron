import QtQuick

// The strike itself: what plays while your notes go. One length in, one signal out.
// `length` is how long it plays, in milliseconds, from the settings card; `finished` says it is over and the
// window moves on to the next page. A send that wasn't delivered plays without end and never finishes:
// the card waits for the person. The real anvil drops in here, behind the same three names.
Item {
  id: root
  required property var win
  property int length: 5000
  property bool good: true
  property color heat: win.hot
  signal finished()
  property real clock: 0
  // The whole stroke fits the length: a shorter strike plays faster, with less of it to see.
  readonly property real pace: good && length > 0 ? Math.max(1, 3400 / length) : 1
  function play() { clock = 0; spin.restart(); if (good && length > 0) end.restart(); else end.stop() }
  function stop() { spin.stop(); end.stop() }
  implicitHeight: 92
  NumberAnimation { id: spin; target: root; property: "clock"; from: 0; to: 60; duration: 60000 / root.pace; loops: Animation.Infinite }
  Timer { id: end; interval: Math.max(1, root.length); onTriggered: root.finished() }

  Canvas {
    id: wire
    anchors.fill: parent
    readonly property real t: Math.floor(root.clock * 30)
    onTChanged: requestPaint()
    onPaint: {
      var c = getContext("2d"), w = width, h = height, s = t / 30, mid = h / 2, good = root.good
      c.reset()
      var heat = root.heat, ink = win.ink
      var rgba = function(k, a) { return Qt.rgba(k.r, k.g, k.b, a) }
      // the hologram's lines
      c.strokeStyle = rgba(heat, 0.09); c.lineWidth = 1
      for (var y = (s * 14) % 7; y < h; y += 7) { c.beginPath(); c.moveTo(0, y); c.lineTo(w, y); c.stroke() }
      var a = 74, b = w - 46, reach = good ? Math.min(1, s / 0.45) : Math.min(0.58, s / 0.45)
      // three wires, and a current running down them
      for (var i = -1; i <= 1; i++) {
        c.strokeStyle = rgba(ink, 0.22); c.lineWidth = 1.5
        c.beginPath(); c.moveTo(a, mid + i * 7); c.bezierCurveTo(a + 80, mid + i * 34, b - 80, mid - i * 34, b, mid + i * 7); c.stroke()
      }
      var at = function(i, u) { var v = 1 - u, y0 = mid + i * 7, y1 = mid + i * 34, y2 = mid - i * 34
        return [v*v*v*a + 3*v*v*u*(a+80) + 3*v*u*u*(b-80) + u*u*u*b, v*v*v*y0 + 3*v*v*u*y1 + 3*v*u*u*y2 + u*u*u*y0] }
      var still = good ? Math.max(0, 1 - Math.max(0, s - 2.2) / 1.2) : s < 0.9 ? 1 : 0.35
      for (i = -1; i <= 1; i++) {
        c.lineWidth = 2; c.strokeStyle = rgba(heat, 0.35 + 0.6 * still); c.beginPath()
        for (var u = 0; u <= reach + 0.001; u += 0.04) { var p = at(i, u), j = still * Math.sin(u * 47 + s * 61 + i * 5) * Math.sin(u * 3.14) * 7
          u ? c.lineTo(p[0], p[1] + j) : c.moveTo(p[0], p[1]) }
        c.stroke()
        if (good) for (var k = 0; k < 2; k++) { var q = at(i, (s * 0.8 + k * 0.5 + i * 0.13 + 1) % 1); c.fillStyle = rgba(win.phosphor, 0.9); c.beginPath(); c.arc(q[0], q[1], 2.6, 0, 6.3); c.fill() }
      }
      // the agent's end
      var hit = good && s > 0.4, pulse = hit ? Math.max(0, 1 - ((s - 0.4) % 1.6) / 1.1) : 0
      c.strokeStyle = rgba(heat, pulse * 0.8); c.lineWidth = 2; c.beginPath(); c.arc(b + 20, mid, 18 + (1 - pulse) * 20, 0, 6.3); c.stroke()
      c.fillStyle = hit ? rgba(heat, 0.9) : rgba(ink, 0.12); c.strokeStyle = hit ? rgba(heat, 1) : rgba(ink, 0.5)
      c.beginPath(); c.roundedRect(b + 5, mid - 14, 32, 28, 6, 6); c.fill(); c.stroke()
      c.strokeStyle = hit ? win.bg : rgba(ink, 0.7); c.lineWidth = 2.5; c.beginPath(); c.moveTo(b + 12, mid - 5); c.lineTo(b + 18, mid); c.lineTo(b + 12, mid + 5); c.moveTo(b + 21, mid + 6); c.lineTo(b + 30, mid + 6); c.stroke()
      // sparks off the anvil
      for (i = 0; i < 14; i++) { var f = s * 1.5 - 0.02 * i; if (f < 0 || f > 1) continue
        var g = i * 2.4; c.fillStyle = rgba(win.phosphor, 1 - f); c.fillRect(48 + Math.cos(g) * 60 * f, mid - 18 + Math.sin(g) * 34 * f + 40 * f * f, 3, 3) }
    }
  }
  Mark { x: 0; anchors.verticalCenter: parent.verticalCenter; height: 52; body: win.ink; iron: root.heat; sparks: root.good ? 0.6 + 0.4 * Math.sin(root.clock * 9) : 0 }
}
