import QtQuick
import QtQuick.Effects

// The one tooltip for the whole window, after the Halo site's: a small glass card in the theme, with a pointer to what
// it describes. It reads top down: what the control is, with its key as a key cap, then what it does, then any rows.
// It waits a moment before it opens, and opens at once when the pointer moves from one control to the next. It
// leaves at once, never takes the pointer, never covers what it describes, and stays inside the window.
Item {
  id: root
  required property var win
  anchors.fill: parent
  z: 50

  property Item target: null
  property var tip: null                   // { title, words, keys, rows: [[label, words]] }
  property Item waiting: null
  property var waitingTip: null
  property real shut: 0                    // when the last one closed: the next one within a moment opens at once

  function show(item, t) {
    if (!item || !t) return
    if (target === item) { tip = t; return }
    waiting = item; waitingTip = t
    if (target || Date.now() - shut < 450) open()
    else rest.restart()
  }
  function hide(item) {
    if (item && item !== target && item !== waiting) return
    rest.stop(); waiting = null
    if (target) { target = null; shut = Date.now() }
    card.lit = false
  }
  function open() {
    rest.stop()
    if (!waiting || !waiting.visible) return
    target = waiting; tip = waitingTip; waiting = null
    card.lit = false; place(); card.lit = true; sweep.restart()
  }
  Timer { id: rest; interval: 320; onTriggered: root.open() }
  // A control that goes away, or the window that loses the pointer, takes its tooltip with it.
  Connections { target: root.target; function onVisibleChanged() { if (!root.target.visible) root.hide(root.target) } }
  Connections { target: root.win; function onActiveChanged() { if (!root.win.active) root.hide(null) } }

  property bool below: false
  property bool beside: false             // to the right of a card on the spine, pointing left
  property real aim: 0                     // where the pointer meets the card, from its left edge
  function place() {
    if (!target) return
    var r = target.mapToItem(root, 0, 0, target.width, target.height), gap = 10, w = card.width, h = card.height
    beside = !!target.tipBeside && r.x + r.width + gap + w < root.width - 8
    if (beside) {
      var y = Math.max(8, Math.min(root.height - h - 8, r.y + r.height / 2 - h / 2))
      card.x = Math.round(r.x + r.width + gap); card.y = Math.round(y)
      aim = Math.max(14, Math.min(h - 14, r.y + r.height / 2 - y)); below = false
      return
    }
    below = r.y - gap - h < 6
    var x = Math.max(8, Math.min(root.width - w - 8, r.x + r.width / 2 - w / 2))
    card.x = Math.round(x)
    card.y = Math.round(below ? Math.min(root.height - h - 8, r.y + r.height + gap) : r.y - gap - h)
    aim = Math.max(16, Math.min(w - 16, r.x + r.width / 2 - x))
  }
  onTipChanged: Qt.callLater(place)

  Item {
    id: card
    property bool lit: false
    visible: lit
    opacity: lit ? 1 : 0
    width: Math.min(340, Math.max(head.implicitWidth, body.implicitWidth, rows.implicitWidth) + 28)
    height: col.implicitHeight + 22
    onWidthChanged: root.place()
    onHeightChanged: root.place()
    transform: Translate { x: card.lit || !root.beside ? 0 : -4; y: card.lit || root.beside ? 0 : root.below ? -4 : 4; Behavior on x { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } } Behavior on y { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } } }
    Behavior on opacity { enabled: card.lit; NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }

    RectangularShadow { anchors.fill: glass; radius: 12; offset.y: 12; blur: 34; spread: -4; color: Qt.rgba(0, 0, 0, 0.7) }
    RectangularShadow { anchors.fill: glass; radius: 12; blur: 26; spread: -8; color: win.tint(win.phosphor, 0.45) }
    // the pointer, under the glass so only its tip shows
    Rectangle {
      width: 11; height: 11; rotation: 45
      x: root.beside ? -5 : root.aim - 5.5; y: root.beside ? root.aim - 5.5 : root.below ? -5 : card.height - 6
      color: glass.color; border { width: 1; color: glass.border.color }
    }
    Rectangle {
      id: glass
      anchors.fill: parent; radius: 12
      color: win.tint(win.mix(win.paneFill, win.bg, 0.35), 0.97)
      border { width: 1; color: win.mix(win.line, win.phosphor, 0.42) }
      clip: true
      // the iron's edge: a lit line across the top that runs in once as the card opens
      Rectangle {
        id: edge
        x: 12; y: 0; height: 1; width: parent.width - 24
        gradient: Gradient { orientation: Gradient.Horizontal
          GradientStop { position: 0; color: "transparent" }
          GradientStop { position: Math.max(0.01, Math.min(0.98, sweep.at - 0.25)); color: "transparent" }
          GradientStop { position: Math.max(0.02, Math.min(0.99, sweep.at)); color: win.phosphor }
          GradientStop { position: 1; color: win.tint(win.phosphor, 0.35) } }
      }
      NumberAnimation { id: sweep; target: sweep; property: "at"; from: 0; to: 1; duration: 420; easing.type: Easing.OutCubic; property real at: 1 }
    }
    Column {
      id: col
      x: 14; y: 11; width: card.width - 28; spacing: 5
      Row {
        id: head
        spacing: 10
        Text { text: root.tip ? root.tip.title : ""; textFormat: Text.PlainText; color: win.ink; font { family: win.family; pixelSize: 13; bold: true } }
        Repeater {
          model: root.tip && root.tip.keys ? root.tip.keys.split(" ") : []
          Rectangle {
            required property string modelData
            anchors.verticalCenter: parent.verticalCenter
            width: cap.implicitWidth + 12; height: 19; radius: 5
            color: win.tint(win.bg, 0.8); border { width: 1; color: win.tint(win.ink, 0.22) }
            Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 1 } height: 1; color: win.tint(win.ink, 0.12) }
            Text { id: cap; anchors.centerIn: parent; text: parent.modelData; color: win.ink; font { family: win.family; pixelSize: 11; bold: true } }
          }
        }
      }
      Text {
        id: body
        visible: text !== ""
        width: Math.min(implicitWidth, 312)
        text: root.tip && root.tip.words || ""; textFormat: Text.PlainText; wrapMode: Text.Wrap
        color: win.dim; font { family: win.family; pixelSize: 12 }
        lineHeight: 1.15
      }
      Grid {
        id: rows
        visible: !!(root.tip && root.tip.rows && root.tip.rows.length)
        columns: 2; columnSpacing: 12; rowSpacing: 4
        topPadding: 3
        Repeater {
          model: root.tip && root.tip.rows ? root.tip.rows.reduce(function(a, r) { return a.concat([[r[0], true], [r[1], false]]) }, []) : []
          Text {
            required property var modelData
            width: modelData[1] ? implicitWidth : Math.min(implicitWidth, 240)
            text: modelData[0]; textFormat: Text.PlainText; wrapMode: modelData[1] ? Text.NoWrap : Text.Wrap; maximumLineCount: 3; elide: Text.ElideRight
            color: modelData[1] ? win.dim : win.ink
            font { family: win.family; pixelSize: modelData[1] ? 10 : 12; letterSpacing: modelData[1] ? 1.1 : 0; capitalization: modelData[1] ? Font.AllUppercase : Font.MixedCase; bold: modelData[1] }
          }
        }
      }
    }
  }
}
