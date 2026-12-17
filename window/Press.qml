import QtQuick

// A button that shows the key that does the same thing.
Rectangle {
  id: root
  required property var desk
  property string text
  property string key
  property bool strong: false
  signal pressed()
  implicitWidth: row.implicitWidth + 26; implicitHeight: 36
  width: implicitWidth; height: implicitHeight; radius: 9
  opacity: enabled ? 1 : 0.5
  color: strong ? (over.hovered ? Qt.lighter(desk.c.accent, 1.08) : desk.c.accent) : over.hovered ? Qt.alpha(desk.c.accent, 0.18) : Qt.alpha(desk.c.foreground, 0.06)
  border { width: 1; color: strong || over.hovered ? desk.c.accent : desk.lineHigh }
  scale: tap.pressed ? 0.97 : 1
  Behavior on scale { NumberAnimation { duration: 70 } }
  Row {
    id: row
    anchors.centerIn: parent
    spacing: 9
    Text { anchors.verticalCenter: parent.verticalCenter; textFormat: Text.PlainText; text: root.text; color: root.strong ? desk.c.background : desk.c.foreground; font { family: desk.style; pixelSize: 15; letterSpacing: 0.7 } }
    Rectangle {
      visible: root.key !== "" && root.enabled
      anchors.verticalCenter: parent.verticalCenter
      width: cap.implicitWidth + 12; height: 20; radius: 5; color: "transparent"
      border { width: 1; color: root.strong ? Qt.alpha(desk.c.background, 0.5) : desk.lineHigh }
      Text { id: cap; anchors.centerIn: parent; textFormat: Text.PlainText; text: root.key; color: root.strong ? desk.c.background : desk.soft; font { family: desk.plain; pixelSize: 12 } }
    }
  }
  HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
  TapHandler { id: tap; onTapped: root.pressed() }
}
