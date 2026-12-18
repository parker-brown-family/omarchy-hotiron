import QtQuick
import QtQuick.Effects
import QtQuick.Shapes

// The agent button in your hand, as on the Do Everything Strap. The letters are the pointer. What a drop would pick
// up, a card or the open page, is lit with the line that holds the open page, and the light in the A's doorway jumps
// to its corner and sews it to the words about it. Meanwhile the list holds still, so what is lit is what a drop
// picks up. On a project's name it opens a new agent in that project; back on itself, one as a click does; on
// HOTIRON, one in Hotiron itself. Esc puts it back.
//
// Only a press or a drop here opens an agent: the window asks its own program, through its own address.
Item {
  id: hand
  required property var win
  required property Item belt
  required property var chipRows            // the piles and the projects
  required property Item head
  required property Item stage
  property bool camera: false             // while the camera is on, Esc is its own first
  property Item pill                       // the button itself: dropped back on it, it does what a click does
  property var brand: []                   // the mark and the word HOTIRON: a new agent in Hotiron itself
  anchors.fill: parent
  z: 70
  visible: dragging

  property bool dragging: false
  property point dragAt
  // What a drop here would pick up: { over, id, page, box }, or why it would not: { over, no }.
  property var drop: null
  property var folders: ({})               // page id -> where an agent would open, as the window's program says
  readonly property string home: win.page ? (folders[win.now] || win.page.project) : "~"

  // ---- what the button does ----
  function fresh() { win.act({ do: "agent", id: win.now || 0 }) }
  function pickup(id) {
    var go = function() { win.act({ do: "agent", id: id, pickup: true }) }
    if (id === win.now && win.reader) win.reader.pull(go); else go()  // a note being written goes into the file first
  }
  function pickupOpen() { if (win.now) pickup(win.now); else win.tell("Open a page first, or press Shift A for a new agent", true) }
  function learn(id, ask) {
    if (!id || folders[id] !== undefined) return
    win.query(Object.assign({ do: "agent", id: typeof id === "number" ? id : 0, dry: true }, ask || {}), function(r) { if (r.folder) { var f = Object.assign({}, hand.folders); f[id] = r.folder; hand.folders = f } })
  }
  Connections { target: hand.win; function onNowChanged() { hand.learn(hand.win.now) } }

  // ---- carried ----
  function dragTo(x, y) {
    dragAt = Qt.point(x, y)
    if (!dragging) { dragging = true; win.said = ""; win.tipHide(null) }
    look()
  }
  function look() {
    var now = under(dragAt.x, dragAt.y)
    drop = now
    if (now && now.id) learn(now.id)
    else if (now && now.ask) learn(now.over, now.ask)
  }
  function dragEnd() {
    look()
    var d = drop
    stop()
    if (!d) return win.tell("Nothing picked up. Drop it on a card, the open page or a project's name", true)
    if (d.no) return win.tell(d.no, true)
    if (d.ask) return win.act(Object.assign({ do: "agent", id: 0 }, d.ask))
    if (d.fresh) return fresh()
    if (!win.known(d.id)) return win.tell("That page left the list while you carried it there", false)
    pickup(d.id)
  }
  function stop() { dragging = false; drop = null }
  Shortcut { sequences: ["Escape"]; enabled: hand.dragging && !hand.camera; onActivated: hand.stop() }  // the camera goes off first (Main.qml)

  function holds(box, x, y) {
    if (!box || !box.visible) return false
    var p = hand.mapToItem(box, x, y)
    return p.x >= 0 && p.y >= 0 && p.x < box.width && p.y < box.height
  }
  // The card's own face, inside the room its list leaves round it for the glow: as Card.qml draws it.
  function faceOf(slot) {
    var on = slot.modelData.id === win.now, top = win.wide ? 0 : win.glowRoom + (on ? 0 : 4)
    var h = win.wide ? slot.height : slot.height - win.glowRoom - (on ? 0 : 8)
    var r = slot.mapToItem(hand, 0, top, slot.width, h), v = belt.mapToItem(hand, 0, 0, belt.width, belt.height)
    var left = Math.max(r.x, v.x), right = Math.min(r.x + r.width, v.x + v.width), up = Math.max(r.y, v.y), down = Math.min(r.y + r.height, v.y + v.height)
    return right - left > 20 && down - up > 12 ? Qt.rect(left, up, right - left, down - up) : null
  }
  function pane() {
    var a = head.mapToItem(hand, 0, 0), b = stage.mapToItem(hand, 0, 0, stage.width, stage.height)
    return Qt.rect(a.x, head.visible ? a.y : b.y, b.width, b.y + b.height - (head.visible ? a.y : b.y))
  }
  function under(x, y) {
    // The names first: the list's room for its glow runs up under them.
    for (var i = 0; i < chipRows.length; i++) {
      var row = chipRows[i]
      if (!holds(row, x, y)) continue
      var q = hand.mapToItem(row.contentItem, x, y), chip = row.itemAt(q.x, q.y)
      if (chip && chip.modelData) {
        var c = chip.mapToItem(hand, 0, 0, chip.width - (chip.last ? 14 : 0), chip.height)
        if (chip.modelData.pile)
          return { over: "c" + chip.modelData.pile, chip: chip.modelData, box: c, no: "A pile is not a page. Drop it on a card, the open page or a project's name" }
        return { over: "c" + chip.modelData.name, chip: chip.modelData, box: c, ask: { project: chip.modelData.name },
                 head: "NEW AGENT IN THIS PROJECT", title: chip.modelData.name }
      }
    }
    if (holds(belt, x, y)) {
      var p = hand.mapToItem(belt.contentItem, x, y), slot = belt.itemAt(p.x, p.y)
      if (slot && slot.modelData) {
        var face = faceOf(slot)
        if (face && x >= face.x && x < face.x + face.width && y >= face.y && y < face.y + face.height)
          return { over: "p" + slot.modelData.id, id: slot.modelData.id, page: slot.modelData, box: slot.modelData.id === win.now ? pane() : face }
      }
      return null
    }
    if (pill && holds(pill, x, y))
      return { over: "self", box: pill.mapToItem(hand, 0, 0, pill.width, pill.height), fresh: true, head: "NEW AGENT", title: "Ready for you to type, as a click opens it" }
    for (var j = 0; j < brand.length; j++)
      if (holds(brand[j], x, y)) {
        var m = brand[0].mapToItem(hand, 0, 0), e = brand[brand.length - 1].mapToItem(hand, brand[brand.length - 1].width, brand[brand.length - 1].height)
        return { over: "hotiron", box: Qt.rect(m.x - 4, m.y - 4, e.x - m.x + 8, e.y - m.y + 8), ask: { hotiron: true }, head: "NEW AGENT IN HOTIRON", title: "Work on Hotiron itself" }
      }
    if (win.now && win.page && (holds(head, x, y) || holds(stage, x, y)))
      return { over: "p" + win.now, id: win.now, page: win.page, box: pane() }
    return null
  }
  // Near either end of the list, it runs on. By the clock and not by the frame, so a slow screen runs on as fast.
  FrameAnimation {
    running: hand.dragging
    onTriggered: {
      var ticks = Math.min(0.25, frameTime) / 0.016, edge = 44
      if (!hand.holds(hand.belt, hand.dragAt.x, hand.dragAt.y)) return
      var p = hand.mapToItem(hand.belt, hand.dragAt.x, hand.dragAt.y), b = hand.belt
      if (hand.win.wide) {
        var by = p.y < edge ? p.y - edge : p.y > b.height - edge ? p.y - b.height + edge : 0, was = b.contentY
        if (by) b.contentY = Math.max(-b.topMargin, Math.min(Math.max(-b.topMargin, b.contentHeight + b.bottomMargin - b.height), b.contentY + by / 2.4 * ticks))
        if (b.contentY !== was) hand.look()
      } else {
        var bx = p.x < edge ? p.x - edge : p.x > b.width - edge ? p.x - b.width + edge : 0, wasX = b.contentX
        if (bx) b.contentX = Math.max(-b.leftMargin, Math.min(Math.max(-b.leftMargin, b.contentWidth + b.rightMargin - b.width), b.contentX + bx / 2.4 * ticks))
        if (b.contentX !== wasX) hand.look()
      }
    }
  }

  // ---- what the foot and the words beside the target say ----
  readonly property string foot: dragging ? (drop && drop.id ? "Let go: a new agent picks up " + (drop.page.title || "this page") + "   ·   Esc  put it back"
      : drop && (drop.ask || drop.fresh) ? "Let go: a new agent in " + (folders[drop.over] || (drop.fresh ? home : drop.title)) + "   ·   Esc  put it back"
      : "Drop it on a card, the open page or a project's name   ·   Esc  put it back") : ""
  readonly property var tag: {
    if (!drop) return { head: "PICK UP", title: "Drop it on a card, the open page or a project's name", lines: [] }
    if (drop.no) return { head: "", title: drop.no, lines: [] }
    if (drop.ask || drop.fresh) return { head: drop.head, title: drop.title, lines: [["opens in", folders[drop.over] || (drop.fresh ? home : "")]] }
    var p = drop.page
    return { head: drop.id === win.now ? "PICK UP THE OPEN PAGE" : "PICK UP THIS PAGE", title: p.title || "Untitled page",
      lines: [["opens in", folders[drop.id] || p.project || ""], ["reads", "the page" + (p.notes ? " and " + win.notes(p.notes) : ", no notes yet")]] }
  }

  // ---- drawn ----
  readonly property real size: 2.2
  readonly property real gap: 38
  property point at
  property point light
  property point words
  property var trail: []
  property string over: ""
  property bool sure: false
  property real sewn: 0
  property real clock: 0
  readonly property point knot: Qt.point(Math.max(tip.x, Math.min(light.x, tip.x + tip.width)), Math.max(tip.y, Math.min(light.y, tip.y + tip.height)))
  readonly property color white: "#ffffff"
  onVisibleChanged: { trail = []; over = ""; sewn = 0; sure = false; if (visible) step(0) }
  function near(from, to, k, dt) { var f = 1 - Math.exp(-k * dt); return Qt.point(from.x + (to.x - from.x) * f, from.y + (to.y - from.y) * f) }
  function step(dt) {
    var w = 18.5 * size, h = 16 * size, first = !trail.length
    clock += dt
    at = Qt.point(dragAt.x - w * 0.5, dragAt.y - h * 0.94)
    trail = [at].concat(trail).slice(0, 7)
    var d = drop, spot = d && d.box ? d.box : null
    var home = Qt.point(at.x + 6.66 * size, at.y + 13.76 * size)
    if (!spot) { over = ""; sure = false; sewn = 0; light = first ? home : near(light, home, 26, dt); return }
    var fresh = over === "", moved = over !== d.over
    over = d.over; sure = !!(d.id || d.ask || d.fresh)
    if (moved) sewn = 0
    // The words go below what they are about, or above where there is no room; beside it when it is tall.
    var tall = spot.height > height * 0.5
    var below = !tall && spot.y + spot.height + gap + tip.height < height - 8
    var right = spot.x + spot.width + gap + tip.width < width - 10
    var x = tall ? dragAt.x + gap : right ? spot.x + spot.width + gap : spot.x - gap - tip.width
    x = Math.max(8, Math.min(x, width - tip.width - 8))
    var y = tall ? Math.max(spot.y + 12, dragAt.y - tip.height - gap) : below ? spot.y + spot.height + gap * 0.8 : spot.y - gap * 0.8 - tip.height
    y = Math.max(8, Math.min(y, height - tip.height - 8))
    words = fresh ? Qt.point(x, y) : near(words, Qt.point(x, y), 24, dt)
    var corner = tall ? Qt.point(spot.x + spot.width, spot.y) : Qt.point(right ? spot.x + spot.width : spot.x, below ? spot.y + spot.height : spot.y)
    if (tall) corner = Qt.point(Math.min(spot.x + spot.width - 2, Math.max(spot.x + 2, dragAt.x)), spot.y)
    light = near(light, sure ? corner : home, 26, dt)
    if (sure && Math.abs(light.x - corner.x) + Math.abs(light.y - corner.y) < 8) sewn = Math.min(1, sewn + dt / 0.16)
  }
  // The letters are the pointer, so the arrow goes wherever the hand does.
  MouseArea { anchors.fill: parent; acceptedButtons: Qt.NoButton; cursorShape: Qt.BlankCursor }
  FrameAnimation { running: hand.dragging; onTriggered: hand.step(Math.min(0.05, frameTime)) }

  component Line: ShapePath { fillColor: "transparent"; joinStyle: ShapePath.RoundJoin; PathPolyline { path: ring.line } }
  // What a drop picks up, lit with the line that holds the open page, in that page's own colour.
  Shape {
    id: ring
    anchors.fill: parent
    visible: hand.sure && !!hand.drop && !!hand.drop.box
    preferredRendererType: Shape.CurveRenderer
    readonly property rect r: hand.drop && hand.drop.box ? hand.drop.box : Qt.rect(0, 0, 0, 0)
    readonly property color glow: hand.drop && hand.drop.page ? hand.win.colourOf(hand.drop.page, true) : hand.win.phosphor
    readonly property var line: {
      var r = ring.r, k = Math.PI / 2, out = [], c = Math.min(10, r.width / 2, r.height / 2)
      if (r.width < 4 || r.height < 4) return []
      function arc(cx, cy, from) { for (var i = 0; i <= 6; i++) { var a = from + k * i / 6; out.push(Qt.point(cx + Math.cos(a) * c, cy + Math.sin(a) * c)) } }
      arc(r.x + c, r.y + c, Math.PI); arc(r.x + r.width - c, r.y + c, -k); arc(r.x + r.width - c, r.y + r.height - c, 0); arc(r.x + c, r.y + r.height - c, k)
      out.push(out[0])
      return out
    }
    Line { strokeWidth: 16; strokeColor: hand.win.tint(ring.glow, 0.07) }
    Line { strokeWidth: 10; strokeColor: hand.win.tint(ring.glow, 0.13) }
    Line { strokeWidth: 5; strokeColor: hand.win.tint(ring.glow, 0.28) }
    Line { strokeWidth: 2; strokeColor: ring.glow }
  }

  // The thread: corner to corner, with a bead of light running along it.
  Item {
    visible: tip.visible && hand.sewn > 0
    x: hand.light.x; y: hand.light.y
    readonly property real dx: hand.knot.x - hand.light.x
    readonly property real dy: hand.knot.y - hand.light.y
    readonly property real reach: Math.sqrt(dx * dx + dy * dy) * hand.sewn
    rotation: Math.atan2(dy, dx) * 180 / Math.PI
    transformOrigin: Item.TopLeft
    RectangularShadow { x: 0; y: -2; width: parent.reach; height: 4; radius: 2; color: hand.win.phosphor; blur: 18; spread: 4 }
    Rectangle { x: 0; y: -2; width: parent.reach; height: 4; radius: 2; color: hand.win.phosphor }
    Rectangle { x: 0; y: -0.75; width: parent.reach; height: 1.5; color: hand.win.mix(hand.win.phosphor, hand.white, 0.75) }
    Rectangle { visible: hand.sewn === 1; width: 9; height: 5; radius: 2.5; y: -2.5; x: (parent.reach - 9) * ((hand.clock * 1.3) % 1); color: "#ffffff" }
  }
  Rectangle {
    id: tip
    visible: hand.over !== "" && !!hand.drop
    x: hand.words.x; y: hand.words.y
    width: tipCol.width + 28; height: tipCol.implicitHeight + 20; radius: 8
    color: hand.win.mix(hand.win.bg, Qt.color("black"), 0.45)
    border { width: hand.sure ? 1.5 : 1; color: hand.sure ? hand.win.phosphor : hand.win.tint(hand.win.ink, 0.3) }
    Glow { win: hand.win; kin: hand.sure }
    Column {
      id: tipCol
      x: 14; y: 10
      width: Math.min(330, Math.max(tipHead.implicitWidth, tipTitle.implicitWidth, tipLines.implicitWidth))
      spacing: 3
      Text { id: tipHead; visible: text !== ""; text: hand.tag.head; textFormat: Text.PlainText; color: hand.win.hot; font { family: hand.win.family; pixelSize: 10; letterSpacing: 1.4; bold: true } }
      Text { id: tipTitle; width: parent.width; text: hand.tag.title; textFormat: Text.PlainText; color: hand.win.ink; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight; font { family: hand.win.family; pixelSize: 13; bold: hand.sure } }
      Column {
        id: tipLines
        spacing: 3
        Repeater {
          model: hand.tag.lines
          delegate: Row {
            required property var modelData
            spacing: 8
            Text { width: 56; text: modelData[0]; textFormat: Text.PlainText; color: hand.win.dim; font { family: hand.win.family; pixelSize: 11 } }
            Text { width: Math.min(266, implicitWidth); text: modelData[1]; textFormat: Text.PlainText; color: hand.win.ink; elide: modelData[0] === "opens in" ? Text.ElideLeft : Text.ElideRight; font { family: hand.win.family; pixelSize: 11 } }
          }
        }
      }
    }
  }
  // Where the hand has just been.
  Repeater {
    model: 3
    delegate: AgentMark {
      required property int index
      readonly property var was: hand.trail[Math.min(hand.trail.length - 1, (index + 1) * 2)] || hand.at
      win: hand.win
      x: was.x; y: was.y; scale: hand.size; transformOrigin: Item.TopLeft
      ink: hand.win.phosphor; light: hand.win.phosphor
      opacity: Math.min(1, (Math.abs(was.x - hand.at.x) + Math.abs(was.y - hand.at.y)) / 40) * (0.2 - index * 0.06)
    }
  }
  Item {
    x: hand.at.x - 24; y: hand.at.y - 24
    width: 18.5 * hand.size + 48; height: 16 * hand.size + 48
    layer.enabled: hand.dragging
    layer.effect: MultiEffect { blurEnabled: true; blur: 1; blurMax: 22 }
    opacity: hand.sure ? 0.95 : 0.4
    AgentMark { win: hand.win; x: 24; y: 24; scale: hand.size; transformOrigin: Item.TopLeft; ink: hand.win.phosphor; light: hand.win.phosphor }
  }
  // A dark edge round the letters, so they read over a white page as well as over the frame.
  AgentMark { win: hand.win; x: hand.at.x; y: hand.at.y; scale: hand.size; transformOrigin: Item.TopLeft; light: "transparent"
    layer.enabled: hand.dragging; layer.smooth: true; layer.textureSize: Qt.size(Math.ceil(18.5 * hand.size * 2), Math.ceil(16 * hand.size * 2))
    layer.effect: MultiEffect { shadowEnabled: true; shadowColor: "#000000"; shadowOpacity: 0.85; shadowBlur: 0.25; shadowHorizontalOffset: 0; shadowVerticalOffset: 1 } }
  // The light out of the doorway.
  Rectangle {
    id: chip
    readonly property bool off: hand.sure && hand.sewn > 0
    width: off ? 12 : 3.2 * hand.size; height: off ? 15 : 4.48 * hand.size
    x: hand.light.x - width / 2; y: hand.light.y - height / 2
    color: off ? hand.win.mix(hand.win.phosphor, hand.white, 0.45) : hand.win.phosphor
    RectangularShadow { z: -1; anchors.fill: parent; color: hand.win.phosphor; blur: chip.off ? 26 : 10; spread: chip.off ? 7 : 1 }
  }
}
