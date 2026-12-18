import QtQuick

// The agent button, as on the Do Everything Strap. A click opens a new agent in the open page's project, ready for
// you to type. Pulled off its place it is carried (Carry.qml), and what it is dropped on is what the agent picks up.
Rectangle {
  id: pill
  required property var win
  required property var carry
  readonly property bool hovered: mouse.containsMouse
  readonly property bool away: carry.dragging
  readonly property var tip: ({ title: "Agent", keys: "Shift A",
    words: "Click: a new agent in Terminal Delight, in this page's project, ready for you to type. Drag it onto a card or the open page and let go: a new agent picks that page up, with your notes on it. Onto a project's name: a new agent in that project. Onto HOTIRON: one in Hotiron itself. On the cards, A picks up the open page.",
    rows: [["Opens in", carry.home]] })
  implicitWidth: row.implicitWidth + 26; implicitHeight: 30
  width: implicitWidth; height: implicitHeight; radius: 15
  color: away ? "transparent" : win.hot
  border { width: 1; color: win.hot }
  Row {
    id: row
    anchors.centerIn: parent
    spacing: 7
    AgentMark { win: pill.win; filled: true; visible: !pill.away; anchors.verticalCenter: parent.verticalCenter }
    Text { anchors.verticalCenter: parent.verticalCenter; text: "new"; textFormat: Text.PlainText; color: pill.away ? win.hot : win.bg; font { family: win.family; pixelSize: 13; bold: true } }
  }
  MouseArea {
    id: mouse
    property point from
    property bool away: false
    anchors.fill: parent
    hoverEnabled: true
    preventStealing: true
    cursorShape: pill.carry.dragging ? Qt.BlankCursor : Qt.OpenHandCursor
    onContainsMouseChanged: containsMouse && !pill.carry.dragging ? win.tipShow(pill, pill.tip) : win.tipHide(pill)
    onPressed: function(m) { from = Qt.point(m.x, m.y); away = false }
    onPositionChanged: function(m) {
      if (!pressed) return
      if (!away && Math.abs(m.x - from.x) + Math.abs(m.y - from.y) < 10) return
      // Put back with Esc, it stays back until the button is pressed again.
      if (away && !pill.carry.dragging) return
      if (!away) win.tipHide(null)
      away = true
      var p = pill.mapToItem(pill.carry, m.x, m.y)
      pill.carry.dragTo(p.x, p.y)
    }
    onReleased: if (away && pill.carry.dragging) pill.carry.dragEnd()
    onCanceled: { away = false; pill.carry.stop() }
    onClicked: if (!away) { win.tipHide(pill); pill.carry.fresh() }
  }
}
