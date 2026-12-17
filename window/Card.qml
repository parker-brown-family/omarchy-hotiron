import QtQuick

// One page on the belt. The open one stands taller and runs into the page below.
Item {
  id: slot
  required property var modelData
  required property int index
  property var win
  readonly property bool on: modelData.id === win.now
  readonly property bool lit: on && win.at === "belt"
  readonly property bool small: win.folded
  readonly property string status: modelData.status === "done" ? "done" : modelData.status === "sent" ? "with " + (modelData.agent || "the agent") : modelData.status === "later" ? "pinned" : modelData.opened ? "opened" : "new"
  z: on ? 1 : 0
  Rectangle {
    id: box
    y: win.wide ? 0 : win.glowRoom + (slot.on ? 0 : 4)
    width: parent.width; height: win.wide ? slot.height : slot.height - win.glowRoom - (slot.on ? 0 : 8)
    radius: 6
    color: slot.on ? win.paneFill : win.cardFill
    gradient: slot.lit ? warm : null
    Gradient { id: warm; GradientStop { position: 0; color: win.mix(win.paneFill, win.hot, 0.34) } GradientStop { position: 0.9; color: win.paneFill } }
    border { width: slot.lit ? 2 : 1; color: slot.lit ? win.phosphor : slot.on ? win.phosphorFaint : win.line }
    opacity: slot.on || over.hovered ? 1 : win.at === "belt" ? 0.9 : 0.8
    Behavior on opacity { NumberAnimation { duration: 160 } }
    Glow { win: slot.win; lit: slot.lit; kin: slot.on }
    // Square at the foot, so the open card has no edge against the page's own row.
    Rectangle { visible: slot.on && !win.wide; anchors { left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: parent.border.width; rightMargin: parent.border.width } height: 8; color: win.paneFill }
    Rectangle { visible: slot.on || !slot.modelData.opened; width: parent.width; height: 3; radius: 2; color: win.hot }
    Text {
      id: where
      visible: !slot.small
      anchors { left: parent.left; right: number.left; top: parent.top; leftMargin: 11; rightMargin: 6; topMargin: 12 }
      elide: Text.ElideRight; textFormat: Text.PlainText; text: slot.modelData.project + " · " + slot.status
      color: win.dim; font { family: win.family; pixelSize: 11; letterSpacing: 1.1; capitalization: Font.AllUppercase }
    }
    Text {
      id: number
      visible: !slot.small && slot.index < 9
      anchors { right: parent.right; top: parent.top; rightMargin: 11; topMargin: 11 }
      text: slot.index + 1; color: slot.lit ? win.hot : win.dim; font { family: win.family; pixelSize: 12; bold: true }
    }
    Text {
      anchors { left: parent.left; right: parent.right; leftMargin: 11; rightMargin: 11 }
      y: slot.small ? (slot.on ? 9 : 8) : 32
      textFormat: Text.PlainText; text: slot.modelData.title
      wrapMode: slot.small ? Text.NoWrap : Text.Wrap; maximumLineCount: slot.small ? 1 : 2; elide: Text.ElideRight
      color: win.ink; font { family: win.family; pixelSize: 14; bold: true }
    }
    Rectangle {
      id: mine
      readonly property int waiting: slot.modelData.unsent
      visible: !slot.small && waiting > 0
      anchors { left: parent.left; bottom: parent.bottom; leftMargin: 11; bottomMargin: slot.on ? 17 : 10 }
      width: unsent.implicitWidth + 12; height: 19; radius: 4; color: win.hot
      Text { id: unsent; anchors.centerIn: parent; text: mine.waiting + " to send"; color: win.bg; font { family: win.family; pixelSize: 11; bold: true } }
    }
    Text {
      visible: !slot.small && !mine.visible && slot.modelData.notes > 0
      anchors { left: parent.left; bottom: parent.bottom; leftMargin: 11; bottomMargin: slot.on ? 18 : 11 }
      text: win.notes(slot.modelData.notes); color: win.dim; font { family: win.family; pixelSize: 11 }
    }
    Text {
      visible: !slot.small
      anchors { right: parent.right; bottom: parent.bottom; rightMargin: 11; bottomMargin: slot.on ? 18 : 11 }
      text: win.age(slot.modelData); color: win.dim; font { family: win.family; pixelSize: 11 }
    }
    HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
    TapHandler { onTapped: win.show(slot.modelData.id) }
  }
}
