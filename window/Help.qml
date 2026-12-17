import QtQuick

// F1: every key there is.
Rectangle {
  id: root
  required property var win
  color: Qt.rgba(win.bg.r * 0.5, win.bg.g * 0.5, win.bg.b * 0.5, 0.82)
  readonly property var rows: [
    ["Ctrl Shift Enter", "Send your notes to the agent, with the one you are writing"], ["Alt P I O S", "In a note on sound or video: play, start here, end here, keep this still"], ["Ctrl G", "Go to the agent that made this page"], ["Ctrl P", "Pin this page for your full attention, out of the line. On the cards, P does it too"], ["Ctrl D", "Done with this page. On the belt, Space does it too"], ["Ctrl Z", "Take that back"],
    ["", ""],
    ["Tab", "The passage on screen, then the next. Shift Tab goes back"], ["Enter", "Write a note on that passage. Ctrl Enter starts on the one on screen"], ["Ctrl Enter", "Add the note you are writing"], ["Ctrl V", "Paste a picture into a note"],
    ["Click, or Z", "A picture fills the window. Again, and it goes back"], ["Drag", "A picture, film or sound, out of the page into any program. The small button on it does it too"],
    ["↑  ↓  Space", "Move down the page"], ["Alt ←  →", "The page you were on before, closed or not, and forward again. The mouse's side buttons too"],
    ["", ""],
    ["Esc", "From the page to the cards. Enter goes back in"], ["Arrows", "Along the cards. From the page, Ctrl Tab"], ["1 – 9", "That card"], ["Tab", "On the cards: the next pile"], ["/", "Find any page"],
    ["Shift A", "On the cards: a new agent in Terminal Delight, in this page's project, ready for you to type. A click on the agent button does it too"], ["A", "On the cards: a new agent that picks up this page, told your notes on it. Drag the agent button onto any card, or onto the page, to do it for that one. Esc puts it back"],
    ["", ""],
    ["Ctrl F", "Find words on this page"], ["Ctrl Shift H", "Keep the window where it is now, this size. It opens there, and Super H brings it back there"], ["Ctrl +  –  0", "The page bigger, smaller, as made. Ctrl and the wheel over the page do the same"], ["Alt +  –  0", "The frame round the page bigger, smaller, as made. Ctrl and the wheel over the frame do the same"], ["Ctrl R", "Load the page again"], ["Ctrl Shift C", "Copy your new notes"], ["Ctrl B", "Open the page in your web browser"], ["F2", "Fold the cards"], ["F11", "Only the page"],
    ["", ""],
    ["Ctrl H", "Read with your hands: the camera on or off"], ["Ctrl M", "With the camera on: the microphone opens for a note, or stays off"], ["Esc", "The camera off, first of all, while it is on"], ["Open hand", "Held still, it wakes. Lower it and it sleeps"], ["Pinch", "Choose the lit passage. Again: a note on it, typed or said"], ["Pinch, pull", "Move the page. Let go moving and it glides"], ["Thumb up", "Keep the note. One you are saying is written down first"], ["Thumb down", "Drop it"]]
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
            width: 150; height: 24
            Rectangle { visible: !!modelData[0]; width: cap.implicitWidth + 14; height: 24; radius: 4; color: win.cardFill; border { width: 1; color: win.tint(win.ink, 0.3) }
              Text { id: cap; anchors.centerIn: parent; text: modelData[0]; color: win.ink; font { family: win.family; pixelSize: 12; bold: true } } }
          }
          Text { id: says; width: col.width - 166; anchors.verticalCenter: parent.verticalCenter; text: modelData[1]; color: win.ink; wrapMode: Text.Wrap; font { family: win.family; pixelSize: 13 } }
        }
      }
     }
    }
  }
}
