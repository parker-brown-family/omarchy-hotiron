import QtQuick
import QtQuick.Effects

// What happened to your notes, for as long as the fuse burns. Then the page closes by itself.
Item {
  id: root
  required property var win
  property var news: null              // { who, n, state, why, good, can_go, title }
  property real fuse: 1
  property real clock: 0
  readonly property bool good: !!news && news.good
  readonly property color heat: good ? win.hot : win.bad
  readonly property string word: !news ? "" : news.state === "delivered" ? "STRUCK" : news.state === "waiting" ? "IN THE FIRE" : news.state === "unknown" ? "NO WORD YET" : "NOT DELIVERED"
  readonly property string line: !news ? "" : news.state === "delivered" ? win.notes(news.n) + " handed to " + news.who + (news.why ? ". " + news.why.charAt(0).toUpperCase() + news.why.slice(1) : "")
    : news.state === "waiting" ? win.notes(news.n) + " queued for " + news.who + ". They go in as soon as it stops for breath"
    : news.state === "unknown" ? "Hotiron keeps asking. Your notes are on the clipboard too"
    : "Your notes are on the clipboard, ready to paste. " + (news.why ? news.why.charAt(0).toUpperCase() + news.why.slice(1) : news.who.charAt(0).toUpperCase() + news.who.slice(1) + " isn't listening")
  visible: !!news
  signal go()
  signal stay()
  signal burnt()
  function light(n) { news = n; clock = 0; fuse = 1; strike.restart(); if (n.good) burn.restart(); else burn.stop() }
  function out() { burn.stop(); news = null }
  SequentialAnimation { id: strike
    NumberAnimation { target: panel; property: "scale"; from: 0.86; to: 1; duration: 260; easing.type: Easing.OutBack } }
  NumberAnimation { target: root; property: "clock"; from: 0; to: 60; duration: 60000; running: root.visible; loops: Animation.Infinite }
  NumberAnimation { id: burn; target: root; property: "fuse"; from: 1; to: 0; duration: 7000; paused: running && over.hovered; onFinished: if (root.visible) root.burnt() }

  Rectangle { anchors.fill: parent; color: win.tint(win.bg, 0.55) }
  MouseArea { anchors.fill: parent; hoverEnabled: true; onClicked: root.stay(); onWheel: {} }
  Item {
    id: panel
    anchors.horizontalCenter: parent.horizontalCenter
    y: Math.max(24, Math.min(parent.height * 0.2, parent.height - height - 24))
    width: Math.min(600, parent.width - 40); height: body.height + 48
    HoverHandler { id: over }
    RectangularShadow { anchors.fill: parent; radius: 12; blur: 60; spread: 4; color: win.tint(root.heat, 0.45) }
    Rectangle { anchors.fill: parent; radius: 12; color: win.mix(win.bg, win.paneFill, 0.5); border { width: 2; color: root.heat }
      gradient: Gradient { GradientStop { position: 0; color: win.mix(win.paneFill, root.heat, 0.2) } GradientStop { position: 0.7; color: win.mix(win.bg, win.paneFill, 0.6) } } }
    MouseArea { anchors.fill: parent }
    Column {
      id: body
      x: 24; y: 22; width: parent.width - 48; spacing: 14
      Canvas {
        id: wire
        width: parent.width; height: 92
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
        Mark { x: 0; anchors.verticalCenter: parent.verticalCenter; height: 52; body: win.ink; iron: root.heat; sparks: root.good ? 0.6 + 0.4 * Math.sin(root.clock * 9) : 0 }
      }
      Text { width: parent.width; text: root.word; color: root.heat; font { family: win.family; pixelSize: 30; bold: true; letterSpacing: 5 } }
      Text { width: parent.width; text: root.line; textFormat: Text.PlainText; wrapMode: Text.Wrap; color: win.ink; font { family: win.family; pixelSize: 15 } }
      Text { visible: text !== ""; width: parent.width; text: root.news && root.news.title || ""; textFormat: Text.PlainText; elide: Text.ElideRight; color: win.dim; font { family: win.family; pixelSize: 12 } }
      Row {
        spacing: 10
        Pill { win: root.win; visible: !!root.news && !!root.news.can_go; strong: true; label: "⏎  Go to the agent"; tip: ({ title: "Go to the agent", words: "Brings its window and pane to the front, so you can watch it start on your notes.", keys: "Enter" }); onClicked: root.go() }
        Pill { win: root.win; label: "Esc  Stay here"; tip: ({ title: "Stay here", words: "Back to this page. The fuse goes out and nothing closes.", keys: "Esc" }); onClicked: root.stay() }
      }
      // the fuse
      Item {
        visible: root.good
        width: parent.width; height: 16
        Rectangle { y: 7; width: parent.width; height: 2; radius: 1; color: win.tint(win.ink, 0.14) }
        Rectangle { y: 6; width: parent.width * root.fuse; height: 4; radius: 2; color: win.hot }
        Rectangle { readonly property real flick: 0.7 + 0.3 * Math.sin(root.clock * 41); x: parent.width * root.fuse - 5; y: 3; width: 10; height: 10; radius: 5; color: win.phosphor; scale: flick
          RectangularShadow { anchors.fill: parent; z: -1; radius: 5; blur: 18; spread: 5; color: win.tint(win.phosphor, 0.8 * parent.flick) } }
      }
      Text { visible: root.good; text: over.hovered ? "The fuse waits while you are here" : "This page closes when the fuse is out"; color: win.dim; font { family: win.family; pixelSize: 11 } }
    }
  }
}
