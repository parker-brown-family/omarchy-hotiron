import QtQuick

Rectangle {
  id: pill
  required property var win
  property string label
  property bool strong: false
  property var tip: null                   // what it does, for the tooltip: { title, words, keys }
  signal clicked()
  implicitWidth: words.implicitWidth + 26; implicitHeight: 30
  width: implicitWidth; height: implicitHeight; radius: 15
  opacity: enabled ? 1 : 0.5
  color: strong ? win.hot : mouse.containsMouse ? win.tint(win.ink, 0.14) : win.tint(win.ink, 0.07)
  border { width: 1; color: strong ? win.hot : win.tint(win.ink, 0.22) }
  Text { id: words; anchors.centerIn: parent; text: pill.label; textFormat: Text.PlainText; color: pill.strong ? win.bg : win.ink; font { family: win.family; pixelSize: 13; bold: pill.strong } }
  MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { win.tipHide(pill); pill.clicked() }
    onContainsMouseChanged: containsMouse ? win.tipShow(pill, pill.tip) : win.tipHide(pill) }
}
