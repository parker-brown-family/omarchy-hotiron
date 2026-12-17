import QtQuick
import QtQuick.Controls

// One waiting page, in the belt across a tall window or the list down the side of a wide one.
Rectangle {
  id: root
  required property var modelData
  property var desk
  property bool tall: false
  readonly property bool on: modelData.id === desk.now
  height: tall ? words.height + 22 : 50
  radius: 12
  color: on ? desk.glassHigh : over.hovered ? Qt.alpha(desk.glassHigh, 0.7 * desk.glassHigh.a) : desk.glass
  border { width: on ? 2 : 1; color: on ? desk.c.accent : over.hovered ? Qt.alpha(desk.c.accent, 0.7) : desk.line }
  Column {
    id: words
    anchors { left: parent.left; right: badge.visible ? badge.left : parent.right; leftMargin: 13; rightMargin: 9; verticalCenter: parent.verticalCenter }
    spacing: 2
    Text {
      width: parent.width; textFormat: Text.PlainText; text: root.modelData.title
      elide: Text.ElideRight; maximumLineCount: root.tall ? 2 : 1; wrapMode: root.tall ? Text.Wrap : Text.NoWrap
      color: root.on || !root.modelData.opened ? (desk.c.bright_foreground || desk.c.foreground) : desk.c.foreground
      font { family: desk.plain; pixelSize: root.tall ? 14 : 13; weight: 560 }
    }
    Text {
      width: parent.width; textFormat: Text.PlainText; elide: Text.ElideRight
      text: [root.modelData.project, desk.ago(root.modelData.changed)].join(" · ")
      color: desk.soft; font { family: desk.plain; pixelSize: 12 }
    }
  }
  Rectangle {
    id: badge
    readonly property int n: root.modelData.unsent
    visible: n > 0 || !root.modelData.opened
    anchors { right: parent.right; rightMargin: 11; verticalCenter: parent.verticalCenter }
    width: n ? Math.max(20, count.implicitWidth + 11) : 8; height: n ? 20 : 8; radius: height / 2
    color: desk.c.accent
    Text { id: count; anchors.centerIn: parent; visible: badge.n > 0; text: badge.n; color: desk.c.background; font { family: desk.plain; pixelSize: 12; bold: true } }
  }
  HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
  TapHandler { onTapped: desk.show(root.modelData.id) }
}
