import QtQuick
import QtQuick.Shapes

// What holds the open page: one lit line round the card and its page, as a single shape, in that card's own colour.
// Everything is flat: light comes from lines, never from a curved screen.
Item {
  id: root
  required property var win
  property rect card                  // the open card, and the pane it runs into
  property rect pane
  readonly property bool joined: card.width > 0 && card.height > 0
  readonly property bool side: win.wide
  readonly property real r: 12
  // How far the open card stands below the top of its page, down the spine: nearer than two corners, both corners are smaller.
  readonly property real drop: joined && side ? Math.max(0, card.y - pane.y) : 0
  readonly property real rt: drop > 2 ? Math.min(r, drop / 2) : r
  readonly property color glow: win.page ? win.colourOf(win.page, true) : win.phosphor
  anchors.fill: parent

  // The page has square corners of its own. These cover them with the window's colour.
  property color around: win.bg
  component Corner: Shape {
    id: corner
    property int turn: 0
    property real r: root.r
    width: r; height: r; rotation: turn * 90; preferredRendererType: Shape.CurveRenderer
    ShapePath { fillColor: root.around; strokeWidth: -1; startX: 0; startY: 0; PathLine { x: corner.r; y: 0 } PathArc { x: 0; y: corner.r; radiusX: corner.r; radiusY: corner.r; direction: PathArc.Counterclockwise } PathLine { x: 0; y: 0 } }
  }
  Corner { r: root.rt; x: root.pane.x; y: root.pane.y; visible: !root.joined || root.side ? root.card.y > root.pane.y + 2 || !root.joined : root.card.x > root.pane.x + 2 }
  Corner { turn: 1; x: root.pane.right - root.r; y: root.pane.y }
  Corner { turn: 2; x: root.pane.right - root.r; y: root.pane.bottom - root.r }
  Corner { turn: 3; x: root.pane.x; y: root.pane.bottom - root.r }

  // On the spine the open card runs on into its page.
  Rectangle { visible: root.joined && root.side; x: root.card.right - 15; y: root.card.y; width: 15; height: root.card.height; color: win.paneFill }

  // The outline: the pane, with the card growing out of its top or its side.
  readonly property var line: {
    var p = pane, c = card, r = root.r, k = Math.PI / 2, out = []
    function arc(cx, cy, from, way, size) { var s = size || r; for (var i = 0; i <= 6; i++) { var a = from + way * k * i / 6; out.push(Qt.point(cx + Math.cos(a) * s, cy + Math.sin(a) * s)) } }
    if (!(p.width > 2 * r && p.height > 2 * r)) return []
    if (joined && !side) {
      var l = Math.max(p.x, c.x), q = Math.min(p.right, c.right), flushL = l < p.x + 2 * r, flushR = q > p.right - 2 * r
      if (flushL) out.push(Qt.point(p.x, p.y)); else { arc(p.x + r, p.y + r, Math.PI, 1); arc(l - r, p.y - r, k, -1) }
      if (flushL) l = p.x
      if (flushR) q = p.right
      if (q - l > 2 * r) { arc(l + r, c.y + r, Math.PI, 1); arc(q - r, c.y + r, -k, 1) }
      if (flushR) out.push(Qt.point(p.right, p.y)); else { arc(q + r, p.y - r, Math.PI, -1); arc(p.right - r, p.y + r, -k, 1) }
      arc(p.right - r, p.bottom - r, 0, 1); arc(p.x + r, p.bottom - r, k, 1)
    } else if (joined) {
      var t = Math.max(p.y, c.y), b = Math.min(p.bottom, c.bottom), flushT = drop <= 2, flushB = b > p.bottom - 2 * r
      if (flushT) t = p.y
      if (b - t < 2 * r) { arc(p.x + r, p.y + r, Math.PI, 1) }
      else { arc(c.x + r, t + r, Math.PI, 1); if (!flushT) { arc(p.x - rt, t - rt, k, -1, rt); arc(p.x + rt, p.y + rt, Math.PI, 1, rt) } }
      arc(p.right - r, p.y + r, -k, 1); arc(p.right - r, p.bottom - r, 0, 1)
      if (flushB) arc(c.x + r, p.bottom - r, k, 1)  // the card's own corner, at the foot of the page
      else if (b - t < 2 * r) arc(p.x + r, p.bottom - r, k, 1)
      else { arc(p.x + r, p.bottom - r, k, 1); arc(p.x - r, b + r, 0, -1); arc(c.x + r, b - r, k, 1) }
    } else { arc(p.x + r, p.y + r, Math.PI, 1); arc(p.right - r, p.y + r, -k, 1); arc(p.right - r, p.bottom - r, 0, 1); arc(p.x + r, p.bottom - r, k, 1) }
    if (out.length) out.push(out[0])
    return out
  }
  // Brighter while the keys move along the cards, quiet while you read.
  readonly property real lift: win.at === "belt" ? 1 : 0.55
  component Line: ShapePath { fillColor: "transparent"; joinStyle: ShapePath.RoundJoin; PathPolyline { path: root.line } }
  Shape {
    anchors.fill: parent; preferredRendererType: Shape.CurveRenderer
    Line { strokeWidth: 16; strokeColor: win.tint(root.glow, 0.05 * root.lift) }
    Line { strokeWidth: 10; strokeColor: win.tint(root.glow, 0.09 * root.lift) }
    Line { strokeWidth: 5; strokeColor: win.tint(root.glow, 0.2 * root.lift) }
    Line { strokeWidth: 2; strokeColor: root.glow }
  }
}
