import QtQuick
import QtQuick.Controls

// The whole stack: search, what needs you, what an agent has, what is done.
Item {
  id: root
  required property var desk
  readonly property alias list: list
  function take() { search.forceActiveFocus() }
  function picked() { return list.currentItem ? list.model[list.currentIndex] : null }

  Item {
    id: head
    width: parent.width; height: 68
    Rectangle { anchors.fill: parent; color: Qt.alpha(desk.c.background, 0.5) }
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 2; color: desk.line }
    Image {
      id: mark
      x: 22; anchors.verticalCenter: parent.verticalCenter; width: 30; height: 30; sourceSize: Qt.size(90, 90)
      source: "data:image/svg+xml;utf8," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" fill="none" stroke="' + desk.c.accent
        + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 4h14M7 8h18"/><rect x="5" y="12" width="22" height="17" rx="3"/><path d="M11 20.5l3.6 3.6 7-7.4"/></svg>')
    }
    Text { id: name; anchors { left: mark.right; leftMargin: 13; verticalCenter: parent.verticalCenter } text: "ARTIFACTORY"; color: desk.c.bright_foreground || desk.c.foreground; font { family: desk.style; pixelSize: 28; letterSpacing: 5 } }
    Text {
      anchors { left: name.right; leftMargin: 16; baseline: name.baseline; right: chip.left; rightMargin: 12 }
      elide: Text.ElideRight
      text: desk.model.counts.new + (desk.model.counts.new === 1 ? " needs you" : " need you") + (desk.model.counts.sent ? " · " + desk.model.counts.sent + " with an agent" : "")
      color: desk.soft; font { family: desk.plain; pixelSize: 14 }
    }
    Rectangle {
      id: chip
      visible: !!desk.c.name
      anchors { right: parent.right; rightMargin: -6; verticalCenter: parent.verticalCenter }
      width: worn.implicitWidth + 34; height: 28; radius: 6; color: desk.c.accent
      Text { id: worn; x: 13; anchors.verticalCenter: parent.verticalCenter; textFormat: Text.PlainText; text: (desk.c.name || "").toUpperCase(); color: desk.c.background; font { family: desk.style; pixelSize: 13; letterSpacing: 1.6 } }
    }
  }
  Item {
    id: inner
    width: Math.min(parent.width - 48, 980)
    anchors { top: head.bottom; bottom: parent.bottom; horizontalCenter: parent.horizontalCenter; topMargin: 22 }

    TextField {
      id: search
      width: parent.width; height: 52
      font { family: desk.plain; pixelSize: 19 }
      leftPadding: 18
      color: desk.c.foreground
      placeholderText: "Search every page"
      placeholderTextColor: desk.soft
      selectByMouse: true
      background: Rectangle { radius: 12; color: desk.glass; border.width: search.activeFocus ? 2 : 1; border.color: search.activeFocus ? Qt.alpha(desk.c.accent, 0.8) : desk.lineHigh }
      onTextChanged: { list.currentIndex = 0; desk.find(desk.model.tab, text) }
      Keys.onPressed: function(e) {
        var step = e.key === Qt.Key_Down ? 1 : e.key === Qt.Key_Up ? -1 : e.key === Qt.Key_PageDown ? 6 : e.key === Qt.Key_PageUp ? -6 : 0
        if (step) { list.currentIndex = Math.max(0, Math.min(list.count - 1, list.currentIndex + step)); e.accepted = true }
        else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) { var p = root.picked(); if (p) desk.show(p.id); e.accepted = true }
        else if (e.key === Qt.Key_Tab || e.key === Qt.Key_Backtab) {
          var all = ["new", "sent", "done"], i = all.indexOf(desk.model.tab)
          desk.find(all[(i + (e.key === Qt.Key_Tab ? 1 : 2)) % 3], text); list.currentIndex = 0; e.accepted = true
        } else if (e.key === Qt.Key_Escape) { if (text) text = ""; else desk.backToPage(); e.accepted = true }
        else if (e.key === Qt.Key_Delete && !text) { var q = root.picked(); if (q) desk.act({ do: "forget", id: q.id }); e.accepted = true }
      }
    }

    Row {
      id: tabs
      anchors { top: search.bottom; topMargin: 16 }
      spacing: 8
      Repeater {
        model: [["new", "Needs you"], ["sent", "With the agent"], ["done", "Done"]]
        Rectangle {
          required property var modelData
          readonly property bool on: !desk.model.query && desk.model.tab === modelData[0]
          width: label.implicitWidth + 28; height: 34; radius: 17
          color: on ? desk.c.accent : hover.hovered ? desk.lift : "transparent"
          Text {
            id: label
            anchors.centerIn: parent
            textFormat: Text.PlainText
            text: modelData[1] + "  " + desk.model.counts[modelData[0]]
            color: parent.on ? desk.c.background : desk.c.foreground
            font { family: desk.style; pixelSize: 16; letterSpacing: 0.6 }
          }
          HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
          TapHandler { onTapped: { search.text = ""; desk.find(modelData[0], ""); list.currentIndex = 0; search.forceActiveFocus() } }
        }
      }
    }

    ListView {
      id: list
      anchors { top: tabs.bottom; topMargin: 16; bottom: parent.bottom; left: parent.left; right: parent.right }
      clip: true
      spacing: 10
      model: desk.model.list
      boundsBehavior: Flickable.StopAtBounds
      highlightMoveDuration: 120
      ScrollBar.vertical: ScrollBar {}
      // A new list must not throw the place in it back to the top.
      property int kept: 0
      onCurrentIndexChanged: if (count) kept = currentIndex
      onModelChanged: currentIndex = Math.max(0, Math.min(count - 1, kept))

      delegate: Rectangle {
        id: card
        required property var modelData
        required property int index
        readonly property bool on: ListView.isCurrentItem
        width: list.width - 14; height: 132; radius: 12
        color: on ? desk.glassHigh : desk.glass
        border { width: on ? 2 : 1; color: on ? desk.c.accent : over.hovered ? Qt.alpha(desk.c.accent, 0.7) : desk.line }
        HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
        TapHandler { gesturePolicy: TapHandler.ReleaseWithinBounds; onTapped: function(e) { if (e.position.x < tick.x - 8) desk.show(card.modelData.id) } }

        Rectangle {
          id: tick
          readonly property bool full: card.modelData.status === "done"
          anchors { right: parent.right; rightMargin: 18; verticalCenter: parent.verticalCenter }
          width: 26; height: 26; radius: 13
          color: full ? desk.c.green : "transparent"
          border { width: 1.5; color: full || at.hovered ? desk.c.green : desk.lineHigh }
          Text { anchors.centerIn: parent; text: "✓"; color: tick.full ? desk.c.background : at.hovered ? desk.c.green : "transparent"; font { pixelSize: 14; bold: true } }
          HoverHandler { id: at; cursorShape: Qt.PointingHandCursor; margin: 8 }
          TapHandler { margin: 8; gesturePolicy: TapHandler.WithinBounds; onTapped: tick.full ? desk.act({ do: "back", id: card.modelData.id }) : desk.finish(card.modelData.id) }
        }
        Rectangle {
          id: frame
          x: 12; y: 12; width: 86; height: 108; radius: 6; clip: true
          color: desk.c.background; border { width: 1; color: desk.line }
          Image {
            id: shot
            anchors.fill: parent; anchors.margins: 1
            source: card.modelData.shot
            fillMode: Image.PreserveAspectCrop; verticalAlignment: Image.AlignTop
            asynchronous: true; cache: false; mipmap: true
          }
          Text {
            visible: shot.status !== Image.Ready
            anchors.centerIn: parent
            text: card.modelData.kind === "markdown" ? "MD" : "HTML"
            color: desk.soft; font { family: desk.style; pixelSize: 15 }
          }
        }
        Column {
          anchors { left: frame.right; leftMargin: 16; right: tick.left; rightMargin: 14; verticalCenter: parent.verticalCenter }
          spacing: 5
          Text {
            width: parent.width; textFormat: Text.PlainText; text: card.modelData.title
            color: desk.c.bright_foreground || desk.c.foreground; font { family: desk.plain; pixelSize: 18; weight: 600 }
            elide: Text.ElideRight; maximumLineCount: 2; wrapMode: Text.Wrap
          }
          Text {
            visible: text !== ""
            width: parent.width; textFormat: Text.PlainText; text: card.modelData.found || card.modelData.ask
            color: desk.c.foreground; font { family: desk.plain; pixelSize: 15 }
            elide: Text.ElideRight; maximumLineCount: 2; wrapMode: Text.Wrap
          }
          Text { width: parent.width; textFormat: Text.PlainText; text: desk.about(card.modelData); color: desk.soft; font { family: desk.plain; pixelSize: 13 } elide: Text.ElideRight }
        }
      }
      Text {
        visible: !list.count
        anchors { top: parent.top; topMargin: 60; horizontalCenter: parent.horizontalCenter }
        text: desk.model.query ? "No page has those words" : desk.model.tab === "new" ? "Nothing needs you" : desk.model.tab === "sent" ? "No agent has notes to answer" : "Nothing finished yet"
        color: desk.soft; font { family: desk.style; pixelSize: 24 }
      }
    }
  }
}
