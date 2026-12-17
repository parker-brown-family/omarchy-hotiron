import QtQuick
import QtQuick.Shapes

// What holds the open page, in three looks. Everything is flat: light comes from lines, never from a curved screen.
// 1 one line: a single lit line runs round the open card and its page as one shape.
// 2 bezel: the page sits in a dark case, with a lamp for every page that needs you.
// 3 hot metal: the cards are bars of iron, and the page is lit by the heat of the one that is open.
Item {
  id: root
  required property var win
  property rect card                  // the open card, and the pane it runs into
  property rect pane
  readonly property bool joined: card.width > 0 && card.height > 0
  readonly property bool side: win.wide
  readonly property real r: win.look === 2 ? 5 : 12
  readonly property real heat: win.page ? win.heat(win.page) : 0
  readonly property color glow: win.page && win.page.status === "new" ? win.look === 3 ? win.hotness(heat) : win.phosphor : win.mix(win.bg, win.hot, 0.45)
  anchors.fill: parent

  // The page has square corners of its own. These cover them with the window's colour.
  property color around: win.bg
  component Corner: Shape {
    property int turn: 0
    width: root.r; height: root.r; rotation: turn * 90; preferredRendererType: Shape.CurveRenderer
    ShapePath { fillColor: root.around; strokeWidth: -1; startX: 0; startY: 0; PathLine { x: root.r; y: 0 } PathArc { x: 0; y: root.r; radiusX: root.r; radiusY: root.r; direction: PathArc.Counterclockwise } PathLine { x: 0; y: 0 } }
  }
  Corner { x: root.pane.x; y: root.pane.y; visible: !root.joined || root.side ? root.card.y > root.pane.y + 2 || !root.joined : root.card.x > root.pane.x + 2 }
  Corner { turn: 1; x: root.pane.right - root.r; y: root.pane.y }
  Corner { turn: 2; x: root.pane.right - root.r; y: root.pane.bottom - root.r }
  Corner { turn: 3; x: root.pane.x; y: root.pane.bottom - root.r }

  // The outline: the pane, with the card growing out of its top or its side.
  readonly property var line: {
    var p = pane, c = card, r = root.r, k = Math.PI / 2, out = []
    function arc(cx, cy, from, way) { for (var i = 0; i <= 6; i++) { var a = from + way * k * i / 6; out.push(Qt.point(cx + Math.cos(a) * r, cy + Math.sin(a) * r)) } }
    if (!(p.width > 2 * r && p.height > 2 * r)) return []
    if (joined && !side) {
      var l = Math.max(p.x, c.x), q = Math.min(p.right, c.right), flushL = l < p.x + 2 * r, flushR = q > p.right - 2 * r
      if (flushL) out.push(Qt.point(p.x, p.y)); else { arc(p.x + r, p.y + r, Math.PI, 1); arc(l - r, p.y - r, k, -1) }
      if (flushL) l = p.x
      if (q - l > 2 * r) { arc(l + r, c.y + r, Math.PI, 1); arc(q - r, c.y + r, -k, 1) }
      if (flushR) out.push(Qt.point(p.right, p.y)); else { arc(q + r, p.y - r, Math.PI, -1); arc(p.right - r, p.y + r, -k, 1) }
      arc(p.right - r, p.bottom - r, 0, 1); arc(p.x + r, p.bottom - r, k, 1)
    } else if (joined) {
      var t = Math.max(p.y, c.y), b = Math.min(p.bottom, c.bottom), flushT = t < p.y + 2 * r, flushB = b > p.bottom - 2 * r
      if (flushT) t = p.y
      if (b - t < 2 * r) { arc(p.x + r, p.y + r, Math.PI, 1) }
      else { arc(c.x + r, t + r, Math.PI, 1); if (!flushT) { arc(p.x - r, t - r, k, -1); arc(p.x + r, p.y + r, Math.PI, 1) } }
      arc(p.right - r, p.y + r, -k, 1); arc(p.right - r, p.bottom - r, 0, 1)
      if (b - t < 2 * r || flushB) arc(p.x + r, p.bottom - r, k, 1)
      else { arc(p.x + r, p.bottom - r, k, 1); arc(p.x - r, b + r, 0, -1); arc(c.x + r, b - r, k, 1) }
    } else { arc(p.x + r, p.y + r, Math.PI, 1); arc(p.right - r, p.y + r, -k, 1); arc(p.right - r, p.bottom - r, 0, 1); arc(p.x + r, p.bottom - r, k, 1) }
    if (out.length) out.push(out[0])
    return out
  }
  // Brighter while the keys move along the cards, quiet while you read.
  readonly property real lift: win.at === "belt" ? 1 : 0.55
  component Line: ShapePath { fillColor: "transparent"; joinStyle: ShapePath.RoundJoin; PathPolyline { path: root.line } }
  Shape {
    anchors.fill: parent; visible: win.look !== 2; preferredRendererType: Shape.CurveRenderer
    Line { strokeWidth: 16; strokeColor: win.tint(root.glow, 0.05 * root.lift) }
    Line { strokeWidth: 10; strokeColor: win.tint(root.glow, 0.09 * root.lift) }
    Line { strokeWidth: 5; strokeColor: win.tint(root.glow, 0.2 * root.lift) }
    Line { strokeWidth: 2; strokeColor: root.glow }
  }

  // ---- the case ----
  Item {
    visible: win.look === 2; anchors.fill: parent
    Rectangle { x: root.pane.x - 1; y: root.pane.y - 1; width: root.pane.width + 2; height: root.pane.height + 2; radius: root.r; color: "transparent"; border { width: 1; color: Qt.rgba(0, 0, 0, 0.9) } }
    Rectangle { x: root.pane.x - 4; y: root.pane.y - 4; width: root.pane.width + 8; height: root.pane.height + 8; radius: root.r + 3; color: "transparent"; border { width: 1; color: win.tint(win.ink, 0.28) } }
    Rectangle { x: root.pane.x - 8; y: root.pane.y - 8; width: root.pane.width + 16; height: root.pane.height + 16; radius: root.r + 6; color: "transparent"; border { width: 1; color: win.tint(win.ink, 0.08) } }
    Repeater { // a lit bracket at each corner
      model: 4
      Item {
        required property int index
        readonly property bool far: index % 2 === 1
        readonly property bool low: index > 1
        x: far ? root.pane.right + 4 - 26 : root.pane.x - 4; y: low ? root.pane.bottom + 4 - 26 : root.pane.y - 4; width: 26; height: 26; clip: true
        Rectangle { x: parent.far ? -30 : 0; y: parent.low ? -30 : 0; width: 56; height: 56; radius: root.r + 3; color: "transparent"; border { width: 2; color: root.glow } }
      }
    }
  }
}
