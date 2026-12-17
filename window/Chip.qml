import QtQuick

// A pile, or a project inside it.
Item {
  id: chip
  required property var modelData
  property var win
  property bool last: false
  readonly property bool on: modelData.pile ? win.pile === modelData.pile : win.project === modelData.name
  width: box.width + (last ? 14 : 0); height: 30
  Rectangle {
    id: box
    width: words.implicitWidth + (win.wide ? 20 : 24); height: 30; radius: 5
    color: chip.on ? win.paneFill : over.hovered ? win.rowFill : "transparent"
    border { width: 1; color: chip.on ? win.phosphorFaint : win.line }
    opacity: chip.on || over.hovered ? 1 : 0.7
    Row {
      id: words
      anchors.centerIn: parent
      spacing: 8
      Text { text: chip.modelData.name; textFormat: Text.PlainText; color: win.ink; font { family: win.family; pixelSize: 12; bold: chip.on } }
      Text { text: chip.modelData.n; color: chip.modelData.n ? win.hot : win.dim; font { family: win.family; pixelSize: 12 } }
    }
    HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
    TapHandler { onTapped: if (chip.modelData.pile) win.pick(chip.modelData.pile); else { win.project = chip.on ? "" : chip.modelData.name; if (win.index < 0 && win.cards.length) win.show(win.cards[0].id) } }
  }
}
