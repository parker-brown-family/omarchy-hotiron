import QtQuick
import QtQuick.Controls

// One search over every page there has been, by any word in it. The top edge stays
// where it is while the list under it changes.
Rectangle {
  id: root
  required property var win
  property var rows: []
  property int asked: 0
  color: Qt.rgba(win.bg.r * 0.5, win.bg.g * 0.5, win.bg.b * 0.5, 0.82)
  onVisibleChanged: if (visible) { box.text = ""; look(); box.forceActiveFocus() }
  function look() {
    var mine = ++asked
    win.act({ do: "find", q: box.text }, function(r) { if (mine === asked && r.rows) { rows = r.rows; list.currentIndex = 0 } })
  }
  function go() { var p = rows[list.currentIndex]; if (p) { win.finding = false; win.show(p.id) } }
  MouseArea { anchors.fill: parent; hoverEnabled: true; onClicked: win.finding = false; onWheel: {} }

  Rectangle {
    id: sheet
    anchors.horizontalCenter: parent.horizontalCenter
    y: 16
    width: Math.min(parent.width - 32, 940); height: Math.min(parent.height - 32, Math.max(210, 62 + list.count * 110 + 56))
    radius: 10; color: win.paneFill; border { width: 1; color: win.tint(win.hot, 0.6) }
    MouseArea { anchors.fill: parent }
    TextField {
      id: box
      anchors { left: parent.left; right: parent.right; top: parent.top; margins: 16 }
      height: 46; leftPadding: 14
      font { family: win.family; pixelSize: 17 }
      color: win.ink; placeholderText: "Any word in any page"; placeholderTextColor: win.dim
      background: Rectangle { radius: 6; color: win.trayFill; border { width: 1; color: box.text ? win.hot : win.tint(win.ink, 0.12) } }
      onTextChanged: if (root.visible) root.look()
      Keys.onPressed: function(e) {
        var by = e.key === Qt.Key_Down ? 1 : e.key === Qt.Key_Up ? -1 : e.key === Qt.Key_PageDown ? 6 : e.key === Qt.Key_PageUp ? -6 : 0
        if (by) list.currentIndex = Math.max(0, Math.min(list.count - 1, list.currentIndex + by))
        else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) root.go()
        else if (e.key === Qt.Key_Escape) { if (text) text = ""; else win.finding = false }
        else return
        e.accepted = true
      }
    }
    ListView {
      id: list
      anchors { left: parent.left; right: parent.right; top: box.bottom; bottom: foot.top; margins: 16; topMargin: 12; bottomMargin: 8 }
      clip: true; spacing: 6; model: root.rows; boundsBehavior: Flickable.StopAtBounds; highlightMoveDuration: 100
      ScrollBar.vertical: ScrollBar {}
      delegate: Rectangle {
        id: row
        required property var modelData
        required property int index
        readonly property bool lit: ListView.isCurrentItem
        width: list.width - 12; height: 104; radius: 6
        color: lit ? win.mix(win.paneFill, win.hot, 0.16) : over.hovered ? win.rowFill : win.cardFill
        border { width: lit ? 2 : 1; color: lit ? win.phosphor : win.line }
        HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: { list.currentIndex = row.index; root.go() } }
        Rectangle {
          id: frame
          x: 9; y: 9; width: 66; height: 86; radius: 3; clip: true; color: win.trayFill; border { width: 1; color: win.line }
          Image { id: shot; anchors { fill: parent; margins: 1 } source: row.modelData.shot; fillMode: Image.PreserveAspectCrop; verticalAlignment: Image.AlignTop; asynchronous: true; cache: false; mipmap: true }
          Text { visible: shot.status !== Image.Ready; anchors.centerIn: parent; text: row.modelData.kind === "markdown" ? "MD" : "HTML"; color: win.dim; font { family: win.family; pixelSize: 11 } }
        }
        Column {
          anchors { left: frame.right; leftMargin: 14; right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter }
          spacing: 5
          Text { width: parent.width; textFormat: Text.PlainText; text: row.modelData.title; color: win.ink; elide: Text.ElideRight; font { family: win.family; pixelSize: 15; bold: true } }
          Text { visible: text !== ""; width: parent.width; textFormat: Text.PlainText; text: row.modelData.found || row.modelData.ask; color: win.ink; elide: Text.ElideRight; maximumLineCount: 2; wrapMode: Text.Wrap; font { family: win.family; pixelSize: 12 } }
          Text { width: parent.width; textFormat: Text.PlainText; text: win.about(row.modelData); color: win.dim; elide: Text.ElideRight; font { family: win.family; pixelSize: 11 } }
        }
      }
      Text { visible: !list.count && box.text !== ""; text: "No page has those words"; color: win.dim; font { family: win.family; pixelSize: 13 } }
    }
    Text { id: foot; anchors { left: parent.left; bottom: parent.bottom; margins: 16 } text: "↑  ↓  page   ·   Enter  open   ·   Esc  close"; color: win.dim; font { family: win.family; pixelSize: 12 } }
  }
}
