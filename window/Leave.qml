import QtQuick
import QtQuick.Effects

// Something is about to leave for your browser or your mail, where Hotiron's walls end. A page's script can write what it
// likes into a link, your unsent notes among it, so the whole address is shown here and nothing opens until you say so.
// A link you pressed whose address was in the page's file all along skips this, unless the settings say to ask (desk.py, links).
// The light starts on staying: an Enter meant for the page opens nothing.
Item {
  id: root
  required property var win
  property var news: null              // { url, to, mail } for a link, { page: true } for the open page itself
  property bool open: false            // which button the light is on
  readonly property string url: news && news.url || ""
  visible: !!news
  signal yes(var what)
  signal no()
  // One question at a time: a page can't change the address under a hand that is already going for the button.
  function ask(n) { if (news) return; open = false; box.contentY = 0; news = n; ready.restart() }
  function out() { news = null }
  function press(way) { if (!way) no(); else if (!ready.running) yes(news) }
  function key(e) {
    var k = e.key
    if (k === Qt.Key_Escape) no()
    else if (k === Qt.Key_Left || k === Qt.Key_Right || k === Qt.Key_Tab || k === Qt.Key_Backtab) open = !open
    else if (k === Qt.Key_Up || k === Qt.Key_Down) box.contentY = Math.max(0, Math.min(box.contentHeight - box.height, box.contentY + (k === Qt.Key_Down ? 40 : -40)))
    else if ((k === Qt.Key_Return || k === Qt.Key_Enter) && !e.isAutoRepeat && !(e.modifiers & (Qt.ControlModifier | Qt.ShiftModifier | Qt.AltModifier))) press(open)
  }
  Timer { id: ready; interval: 600 }

  Rectangle { anchors.fill: parent; color: win.tint(win.bg, 0.55) }
  MouseArea { anchors.fill: parent; onClicked: root.no(); onWheel: {} }
  Item {
    id: panel
    anchors.horizontalCenter: parent.horizontalCenter
    y: Math.max(24, Math.min(parent.height * 0.2, parent.height - height - 24))
    width: Math.min(620, parent.width - 40); height: body.height + 44
    RectangularShadow { anchors.fill: parent; radius: 12; blur: 60; spread: 4; color: win.tint(win.hot, 0.35) }
    Rectangle { anchors.fill: parent; radius: 12; color: win.mix(win.bg, win.paneFill, 0.6); border { width: 2; color: win.hot } }
    MouseArea { anchors.fill: parent }
    Column {
      id: body
      x: 24; y: 22; width: parent.width - 48; spacing: 14
      Text { width: parent.width; wrapMode: Text.WrapAnywhere; textFormat: Text.PlainText; color: win.hot; font { family: win.family; pixelSize: 20; bold: true }
        text: !root.news ? "" : root.news.page ? "Open this page in your browser?" : root.news.mail ? "Write to " + root.news.to + "?" : "Open " + root.news.to + "?" }
      Rectangle {
        visible: root.url !== ""
        width: parent.width; height: box.height + 20; radius: 6; color: win.trayFill; border { width: 1; color: win.tint(win.ink, 0.14) }
        Flickable { id: box; x: 12; y: 10; width: parent.width - 24; height: Math.min(contentHeight, 180); contentHeight: address.height; clip: true; boundsBehavior: Flickable.StopAtBounds
          Text { id: address; width: box.width; text: root.url; textFormat: Text.PlainText; wrapMode: Text.WrapAnywhere; color: win.ink; font { family: win.family; pixelSize: 13 } } }
      }
      Text { width: parent.width; wrapMode: Text.Wrap; textFormat: Text.PlainText; color: win.dim; font { family: win.family; pixelSize: 13 }
        text: !root.news ? "" : root.news.page ? "Your notes are saved in it. In here a page can't reach the web. In your browser it can, and a page could send them."
          : (root.url.length > 200 ? "This address is " + root.url.length + " characters long. " : "") + "The page wrote this address, and everything in it goes to " + (root.news.mail ? "your mail program" : "that site") + ". A page can hide your notes in one. If it is longer than the link should be, stay here." }
      Row {
        spacing: 10
        Pill { win: root.win; strong: !root.open; label: "Stay here"; tip: ({ title: "Stay here", words: "Nothing opens.", keys: "Esc" }); onClicked: root.press(false) }
        Pill { win: root.win; strong: root.open; label: !root.news || !root.news.mail ? "Open in your browser" : "Open in your mail"; tip: ({ title: "Open it", words: "Exactly as it is written here.", keys: "→ Enter" }); onClicked: root.press(true) }
      }
    }
  }
}
