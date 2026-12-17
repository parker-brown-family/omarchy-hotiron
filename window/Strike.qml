import QtQuick
import QtQuick.Effects

// The way out: the one button that sends. Raised, lit from inside, and warm only when there is something to send.
Item {
  id: root
  required property var win
  property int n: 0
  property bool busy: false
  readonly property bool ready: n > 0 && !busy
  signal clicked()
  readonly property var tip: busy ? { title: "Sending", words: "Your notes are on their way to the agent." }
    : n ? { title: "Send " + win.notes(n), words: "They go to the agent that made this page, and it starts on them. Only notes added since your last send go.", keys: "Ctrl Shift Enter" }
    : { title: "Nothing to send yet", words: "Write a note first. Tab marks a passage, Enter opens a note on it." }
  width: row.implicitWidth + 34; height: 40
  readonly property color edge: win.phosphor
  RectangularShadow { visible: root.ready; anchors.fill: face; radius: 9; blur: mouse.containsMouse ? 34 : 24; spread: mouse.containsMouse ? 4 : 1; color: win.tint(root.edge, mouse.containsMouse ? 0.75 : 0.5) }
  RectangularShadow { visible: root.ready; anchors.fill: face; offset.y: 3; radius: 9; blur: 8; color: Qt.rgba(0, 0, 0, 0.5) }
  Rectangle {
    id: face
    width: parent.width; height: 36; radius: 9
    y: mouse.pressed && root.ready ? 3 : 1
    color: win.tint(win.ink, 0.05)
    gradient: root.ready ? gel : null
    Gradient { id: gel
      GradientStop { position: 0; color: Qt.lighter(win.hot, 1.32) }
      GradientStop { position: 0.48; color: win.hot }
      GradientStop { position: 0.52; color: Qt.darker(win.hot, 1.1) }
      GradientStop { position: 1; color: Qt.darker(win.hot, 1.28) } }
    border { width: root.ready ? 2 : 1; color: root.ready ? root.edge : win.tint(win.ink, 0.18) }
    Rectangle { visible: root.ready; x: 5; y: 3; width: parent.width - 10; height: 1; color: Qt.rgba(1, 1, 1, 0.6) }
    Row {
      id: row
      anchors.centerIn: parent; spacing: 10
      Mark { visible: root.n > 0; height: 18; anchors.verticalCenter: parent.verticalCenter; body: win.bg; iron: win.bg }
      Text { anchors.verticalCenter: parent.verticalCenter; text: root.busy ? "Sending" : root.n ? "Send " + win.notes(root.n) : "No new notes"; color: root.ready ? win.bg : win.dim; font { family: win.family; pixelSize: 14; bold: root.n > 0 } }
      Rectangle { visible: root.ready && root.win.width > 620; anchors.verticalCenter: parent.verticalCenter; width: cap.implicitWidth + 12; height: 20; radius: 4; color: win.tint(win.bg, 0.2); border { width: 1; color: win.tint(win.bg, 0.45) }
        Text { id: cap; anchors.centerIn: parent; text: "Ctrl ⇧ ⏎"; color: win.bg; font { family: win.family; pixelSize: 11; bold: true } } }
    }
    MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true; cursorShape: root.ready ? Qt.PointingHandCursor : Qt.ArrowCursor; onClicked: if (root.ready) { win.tipHide(root); root.clicked() }
      onContainsMouseChanged: containsMouse ? win.tipShow(root, root.tip) : win.tipHide(root) }
  }
}
