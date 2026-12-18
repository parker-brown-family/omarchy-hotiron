import QtQuick
import QtQuick.Controls
import "keys.js" as KeyList
import "fuzzy.js" as Fuzzy

// F1: every key there is, found as you type. Each word typed is found in a key or its words, as written or as its
// letters in order, and what matched is lit. Esc clears what was typed, then closes the card.
Rectangle {
  id: root
  required property var win
  color: Qt.rgba(win.bg.r * 0.5, win.bg.g * 0.5, win.bg.b * 0.5, 0.82)
  readonly property bool searching: box.text.trim() !== ""
  // what the card lists: every key with its groups, or only what was found, best first
  readonly property var shown: searching
    ? Fuzzy.find(box.text, KeyList.rows).map(function(h) { return { row: KeyList.rows[h.index], marks: h.marks } })
    : KeyList.rows.map(function(r) { return { row: r, marks: [[], []] } })
  readonly property int count: KeyList.rows.filter(function(r) { return r[0] !== "" }).length

  function focusBox() { box.forceActiveFocus() }
  function scroll(by) { view.contentY = Math.max(0, Math.min(Math.max(0, view.contentHeight - view.height), view.contentY + by)) }
  onVisibleChanged: if (visible) { box.text = ""; view.contentY = 0; box.forceActiveFocus() }
  MouseArea { anchors.fill: parent; hoverEnabled: true; onClicked: win.helping = false; onWheel: function(w) { root.scroll(-w.angleDelta.y) } }

  Rectangle {
    id: card
    anchors.horizontalCenter: parent.horizontalCenter
    y: 16; width: Math.min(parent.width - 32, 700); height: Math.min(head.height + col.height + 58, parent.height - 32)
    radius: 10; color: win.paneFill; border { width: 1; color: win.tint(win.hot, 0.6) }
    MouseArea { anchors.fill: parent; onClicked: box.forceActiveFocus() }  // a click on the card stays on the card
    Item {
      id: head
      anchors { left: parent.left; right: parent.right; top: parent.top; margins: 22 }
      height: 40
      Text { id: title; anchors.verticalCenter: parent.verticalCenter; text: "KEYS"; color: win.ink; font { family: win.family; pixelSize: 16; letterSpacing: 2.5; bold: true } }
      Rectangle {  // the settings, from the corner of the card that lists their key
        id: cog
        anchors { right: parent.right; verticalCenter: parent.verticalCenter }
        width: 38; height: 38; radius: 19
        color: cogPress.containsMouse ? win.tint(win.ink, 0.14) : win.tint(win.ink, 0.07)
        border { width: 1; color: win.tint(win.ink, 0.22) }
        Text { anchors.centerIn: parent; text: "\u2699\ufe0e"; color: win.ink; font { family: win.family; pixelSize: 19 } }
        MouseArea {
          id: cogPress; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
          onClicked: { win.tipHide(cog); win.helping = false; win.setting = true }
          onContainsMouseChanged: containsMouse ? win.tipShow(cog, { title: "Settings", words: "The strike, the frame and the page, and where the window opens.", keys: "Ctrl ," }) : win.tipHide(cog)
        }
      }
      TextField {
        id: box
        anchors { left: title.right; leftMargin: 18; right: cog.left; rightMargin: 10; verticalCenter: parent.verticalCenter }
        height: 38; leftPadding: 12; rightPadding: found.width + 16
        font { family: win.family; pixelSize: 14 }
        color: win.ink; placeholderText: "Type to find a key, or what it does"; placeholderTextColor: win.dim
        background: Rectangle { radius: 6; color: win.trayFill; border { width: 1; color: root.searching ? win.hot : win.tint(win.ink, 0.12) } }
        onTextChanged: view.contentY = 0
        Keys.onPressed: function(e) {
          var k = e.key
          if (k === Qt.Key_Down || k === Qt.Key_Up) root.scroll(k === Qt.Key_Down ? 60 : -60)
          else if (k === Qt.Key_PageDown || k === Qt.Key_PageUp) root.scroll((k === Qt.Key_PageDown ? 1 : -1) * view.height * 0.9)
          else if (k === Qt.Key_Escape) { if (text) text = ""; else win.helping = false }
          else return
          e.accepted = true
        }
        Text { id: found; visible: root.searching; anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
          text: root.shown.length + " of " + root.count; color: win.dim; font { family: win.family; pixelSize: 12 } }
      }
    }
    Flickable {
     id: view
     anchors { left: parent.left; right: parent.right; top: head.bottom; bottom: parent.bottom; margins: 22; topMargin: 14 }
     clip: true; contentHeight: col.height; boundsBehavior: Flickable.StopAtBounds
     Column {
      id: col
      width: view.width; spacing: 8
      Text { visible: root.searching && !root.shown.length; text: "No key matches"; color: win.dim; font { family: win.family; pixelSize: 13 } }
      Repeater {
        model: root.shown
        Row {
          required property var modelData
          readonly property var row: modelData.row
          spacing: 16; height: row[0] ? Math.max(24, says.implicitHeight) : 6
          Item {
            width: 150; height: 24
            Rectangle { visible: !!row[0]; width: cap.implicitWidth + 14; height: 24; radius: 4; color: win.cardFill; border { width: 1; color: win.tint(win.ink, 0.3) }
              Text { id: cap; anchors.centerIn: parent; textFormat: Text.StyledText; text: Fuzzy.lit(row[0], modelData.marks[0], win.hot); color: win.ink; font { family: win.family; pixelSize: 12; bold: true } } }
          }
          Text { id: says; width: col.width - 166; anchors.verticalCenter: parent.verticalCenter; textFormat: Text.StyledText; text: Fuzzy.lit(row[1], modelData.marks[1], win.hot); color: win.ink; wrapMode: Text.Wrap; font { family: win.family; pixelSize: 13 } }
        }
      }
     }
    }
  }
}
