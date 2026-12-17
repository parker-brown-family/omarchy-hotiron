import QtQuick

// F1: every key there is.
Rectangle {
  id: root
  required property var win
  color: Qt.rgba(win.bg.r * 0.5, win.bg.g * 0.5, win.bg.b * 0.5, 0.82)
  readonly property var rows: [
    ["Enter", "Send your notes to the agent, from the page or the belt"], ["Ctrl Enter", "Add the note you are writing"], ["Alt P I O S", "In a note on sound or video: play, start here, end here, keep this still"], ["Ctrl D", "Done with this page. On the belt, Space does it too"], ["Ctrl Z", "Take that back"],
    ["", ""],
    ["Esc", "From the page up to the belt"], ["↓", "From the belt down to the page"], ["←  →", "Along the belt. Alt with them works from the page"], ["1 – 9", "That card"], ["Tab", "The next pile"], ["/", "Find any page. Ctrl K works from the page"],
    ["", ""],
    ["Ctrl F", "Find words on this page"], ["Ctrl +  –  0", "Bigger, smaller, as made"], ["Ctrl R", "Load the page again"], ["Ctrl Shift C", "Copy your new notes"], ["Ctrl B", "Open the page in your web browser"], ["F2", "Fold the belt"], ["F11", "Only the page"]]
  MouseArea { anchors.fill: parent; hoverEnabled: true; onClicked: win.helping = false; onWheel: function(w) { root.scroll(-w.angleDelta.y) } }
  function scroll(by) { view.contentY = Math.max(0, Math.min(Math.max(0, view.contentHeight - view.height), view.contentY + by)) }
  onVisibleChanged: view.contentY = 0
  Rectangle {
    anchors.horizontalCenter: parent.horizontalCenter
    y: 16; width: Math.min(parent.width - 32, 700); height: Math.min(col.height + 44, parent.height - 32); radius: 10; color: win.paneFill; border { width: 1; color: win.tint(win.hot, 0.6) }
    Flickable {
     id: view
     anchors { fill: parent; margins: 22 }
     clip: true; contentHeight: col.height; boundsBehavior: Flickable.StopAtBounds
     Column {
      id: col
      width: view.width; spacing: 8
      Text { text: "KEYS"; color: win.ink; bottomPadding: 6; font { family: win.family; pixelSize: 16; letterSpacing: 2.5; bold: true } }
      Repeater {
        model: root.rows
        Row {
          required property var modelData
          spacing: 16; height: modelData[0] ? Math.max(24, says.implicitHeight) : 6
          Item {
            width: 130; height: 24
            Rectangle { visible: !!modelData[0]; width: cap.implicitWidth + 14; height: 24; radius: 4; color: win.cardFill; border { width: 1; color: win.tint(win.ink, 0.3) }
              Text { id: cap; anchors.centerIn: parent; text: modelData[0]; color: win.ink; font { family: win.family; pixelSize: 12; bold: true } } }
          }
          Text { id: says; width: col.width - 146; anchors.verticalCenter: parent.verticalCenter; text: modelData[1]; color: win.ink; wrapMode: Text.Wrap; font { family: win.family; pixelSize: 13 } }
        }
      }
     }
    }
  }
}
