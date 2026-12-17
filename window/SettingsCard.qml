import QtQuick

// Ctrl+,: how Hotiron behaves, on one card in the look of the keys card. ↑ ↓ choose a row, ← → change it, Enter presses
// its button, Esc closes. Each setting stays where it was already kept: the strike and the two sizes in window.ini, the
// place in place.json, the screen in config.toml.
Rectangle {
  id: root
  required property var win
  color: Qt.rgba(win.bg.r * 0.5, win.bg.g * 0.5, win.bg.b * 0.5, 0.82)
  property int row: 0
  readonly property int rows: 5
  property var info: ({ place: null, screen: "tall", keeps: false, files: { window: "window.ini", place: "place.json", config: "config.toml" } })
  property string news: ""
  property bool newsGood: true
  readonly property int strikeAt: Math.max(0, win.strikes.findIndex(function(s) { return s.ms === win.strike }))

  function fetch() { news = ""; win.query({ do: "settings" }, function(r) { if (r.files) info = r }) }
  function hear(r) { if (r.files) info = r; news = r.said || ""; newsGood = r.good !== false }
  function keepHere() { win.query({ do: "home" }, hear) }
  function screen(to) { if (info.screen !== to) win.query({ do: "screen", to: to }, hear) }
  function strikeBy(by) { win.strike = win.strikes[Math.max(0, Math.min(win.strikes.length - 1, strikeAt + by))].ms }
  // A key on the card. False when it isn't one of the card's own.
  function press(k) {
    if (k === Qt.Key_Escape) win.setting = false
    else if (k === Qt.Key_Down || k === Qt.Key_J || k === Qt.Key_Tab) row = (row + 1) % rows
    else if (k === Qt.Key_Up || k === Qt.Key_K || k === Qt.Key_Backtab) row = (row + rows - 1) % rows
    else if (k === Qt.Key_Left || k === Qt.Key_Right || k === Qt.Key_H || k === Qt.Key_L) {
      var by = k === Qt.Key_Left || k === Qt.Key_H ? -1 : 1
      if (row === 0) strikeBy(by); else if (row === 1) win.frameBy(by); else if (row === 2) win.pageBy(by); else if (row === 4) screen(by < 0 ? "tall" : "here")
    }
    else if (k === Qt.Key_0) { if (row === 1) win.ui = 1; else if (row === 2) win.zoom = 1 }
    else if (k === Qt.Key_Return || k === Qt.Key_Enter) { if (row === 3) keepHere() }
    else return false
    return true
  }
  function pct(v) { return Math.round(v * 100) + "%" }

  MouseArea { anchors.fill: parent; hoverEnabled: true; onClicked: win.setting = false; onWheel: {} }
  Rectangle {
    id: panel
    anchors.horizontalCenter: parent.horizontalCenter
    y: 16; width: Math.min(parent.width - 32, 700); height: Math.min(col.height + 44, parent.height - 32); radius: 10; color: win.paneFill; border { width: 1; color: win.tint(win.hot, 0.6) }
    MouseArea { anchors.fill: parent }  // a click on the card stays on the card
    Flickable {
     anchors { fill: parent; margins: 22 }
     clip: true; contentHeight: col.height; boundsBehavior: Flickable.StopAtBounds
     Column {
      id: col
      width: parent.width; spacing: 6
      Text { text: "SETTINGS"; color: win.ink; bottomPadding: 6; font { family: win.family; pixelSize: 16; letterSpacing: 2.5; bold: true } }

      Choice {
        card: root; at: 0; name: "Strike"; says: "After a send an agent took, how long the strike plays before the next page that needs you opens. A send nobody took always waits for you."; kept: "window.ini"
        Repeater { model: win.strikes
          Pill { required property var modelData; win: root.win; label: modelData.name; strong: modelData.ms === root.win.strike
            tip: ({ title: modelData.ms ? "Strike for " + modelData.name : "No strike", words: modelData.ms === 0 ? "The next page opens the moment your notes are taken." : modelData.ms < 1000 ? "The anvil drops, and the next page opens." : "The strike plays for " + modelData.name.replace(" s", " seconds") + ", then the next page opens." })
            onClicked: { root.row = 0; root.win.strike = modelData.ms } } }
      }
      Choice {
        card: root; at: 1; name: "Frame"; says: "The frame round the page, bigger or smaller. The page keeps its own size."; kept: "window.ini"; keys: "Alt +  –  0"
        Pill { win: root.win; label: "–"; tip: ({ title: "Smaller frame", keys: "Alt –" }); onClicked: { root.row = 1; root.win.frameBy(-1) } }
        Text { anchors.verticalCenter: parent.verticalCenter; width: 52; horizontalAlignment: Text.AlignHCenter; text: root.pct(root.win.ui); color: root.win.ink; font { family: root.win.family; pixelSize: 14; bold: true } }
        Pill { win: root.win; label: "+"; tip: ({ title: "Bigger frame", keys: "Alt +" }); onClicked: { root.row = 1; root.win.frameBy(1) } }
        Pill { win: root.win; label: "as made"; enabled: Math.abs(root.win.ui - 1) > 0.01; tip: ({ title: "Frame as made", keys: "Alt 0" }); onClicked: { root.row = 1; root.win.ui = 1 } }
      }
      Choice {
        card: root; at: 2; name: "Page"; says: "The page itself, bigger or smaller: every page you open."; kept: "window.ini"; keys: "Ctrl +  –  0"
        Pill { win: root.win; label: "–"; tip: ({ title: "Smaller page", keys: "Ctrl –" }); onClicked: { root.row = 2; root.win.pageBy(-1) } }
        Text { anchors.verticalCenter: parent.verticalCenter; width: 52; horizontalAlignment: Text.AlignHCenter; text: root.pct(root.win.zoom); color: root.win.ink; font { family: root.win.family; pixelSize: 14; bold: true } }
        Pill { win: root.win; label: "+"; tip: ({ title: "Bigger page", keys: "Ctrl +" }); onClicked: { root.row = 2; root.win.pageBy(1) } }
        Pill { win: root.win; label: "as made"; enabled: Math.abs(root.win.zoom - 1) > 0.01; tip: ({ title: "Page as made", keys: "Ctrl 0" }); onClicked: { root.row = 2; root.win.zoom = 1 } }
      }
      Choice {
        card: root; at: 3; name: "Place"; kept: "place.json"; keys: "Ctrl Shift H"
        says: root.info.place ? "It opens at " + root.info.place + ", and Super H brings it back there." : "No place kept. Put the window where you want it among your tiles, at the size you want, and keep it here."
        Pill { win: root.win; strong: root.row === 3; enabled: root.info.keeps; label: "⏎  Keep it here"
          tip: root.info.keeps ? { title: "Keep it here", words: "The window opens here from now on, this size, on this screen and workspace.", keys: "Ctrl Shift H" } : { title: "Keep it here", words: "Only Hyprland can keep the window's place." }
          onClicked: { root.row = 3; root.keepHere() } }
      }
      Choice {
        card: root; at: 4; name: "Opens on"; kept: "config.toml"
        says: "While no place is kept: the upright screen, when you have one, or wherever you are. From the next time it opens."
        Pill { win: root.win; label: "the upright screen"; strong: root.info.screen !== "here"; tip: ({ title: "The upright screen", words: "That is where a page is read. With one screen, it opens there." }); onClicked: { root.row = 4; root.screen("tall") } }
        Pill { win: root.win; label: "where you are"; strong: root.info.screen === "here"; tip: ({ title: "Where you are", words: "On whichever screen you are using when it opens." }); onClicked: { root.row = 4; root.screen("here") } }
      }

      Text { visible: root.news !== ""; width: col.width; topPadding: 4; text: root.news; textFormat: Text.PlainText; wrapMode: Text.Wrap; color: root.newsGood ? win.hot : win.bad; font { family: win.family; pixelSize: 13 } }
      Item { width: 1; height: 8 }
      Text { text: "WHERE EACH IS KEPT"; color: win.dim; font { family: win.family; pixelSize: 11; letterSpacing: 1.4; bold: true } }
      Repeater { model: [["window.ini", root.info.files.window], ["place.json", root.info.files.place], ["config.toml", root.info.files.config]]
        Text { required property var modelData; width: col.width; elide: Text.ElideMiddle; textFormat: Text.PlainText; text: modelData[1]; color: win.dim; font { family: win.family; pixelSize: 12 } } }
      Text { width: col.width; topPadding: 6; wrapMode: Text.Wrap; text: "↑ ↓  choose   ·   ← →  change   ·   Enter  press   ·   Esc  close"; color: win.dim; font { family: win.family; pixelSize: 12 } }
     }
    }
  }

  // One row: its name, what it does, its controls, and where it is kept.
  component Choice: Rectangle {
    id: choice
    required property var card   // the card itself: a row can't see the card's own names
    property int at
    property string name
    property string says
    property string kept
    property string keys: ""
    default property alias controls: line.data
    readonly property bool on: card.row === at
    width: parent ? parent.width : 0; height: inner.height + 20; radius: 6
    color: on ? card.win.tint(card.win.hot, 0.08) : "transparent"
    border { width: 1; color: on ? card.win.tint(card.win.hot, 0.55) : "transparent" }
    TapHandler { onTapped: card.row = choice.at }
    Column {
      id: inner
      x: 12; y: 10; width: parent.width - 24; spacing: 8
      Row {
        spacing: 12; width: parent.width
        Text { width: 110; anchors.verticalCenter: parent.verticalCenter; text: choice.name; color: choice.on ? card.win.hot : card.win.ink; font { family: card.win.family; pixelSize: 14; bold: true } }
        Row { id: line; spacing: 6; anchors.verticalCenter: parent.verticalCenter }
      }
      Text { width: parent.width; leftPadding: 122; wrapMode: Text.Wrap; textFormat: Text.PlainText; color: card.win.dim; font { family: card.win.family; pixelSize: 12 }
        text: choice.says + "  ·  " + (choice.keys ? choice.keys + "  ·  " : "") + choice.kept }
    }
  }
}
