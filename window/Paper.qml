import QtQuick
import QtWebEngine
import QtTest

// A PDF a page linked to, open over that page. The whole of it is the file: pulled from anywhere, it goes into any
// program as the file itself. That takes the place of choosing words in it, so O opens it in the person's PDF program.
Item {
  id: root
  required property var win
  property var file: null              // { uri, path, name }
  property var small: null             // a picture of it, to hang under the pointer while it is carried
  readonly property bool up: file !== null
  // The reader for PDFs keeps to itself: no name, so no folder, and nothing shared with the pages.
  WebEngineProfilePrototype { id: forgets }
  property WebEngineProfile alone: null
  readonly property int page: win.now
  onPageChanged: out()
  visible: up

  function open(f) { if (!alone) alone = forgets.instance(); small = null; file = f; take() }
  function out() { file = null; small = null }
  function take() { keys.forceActiveFocus() }
  function shut() { out(); win.goIn() }
  function elsewhere() { var f = file; shut(); win.act({ do: "elsewhere", url: f.uri }) }
  function carry() { win.carry(file, small ? small.url : "") }

  // The engine's PDF reader hears the wheel and never a key, however it is given the keyboard, so the keys turn the wheel.
  TestEvent { id: wheel }
  function roll(by, held) { if (sheet.item) wheel.mouseWheel(sheet, sheet.width / 2, sheet.height / 2, Qt.NoButton, held || Qt.NoModifier, 0, by, -1) }
  Item {
    id: keys
    Keys.onPressed: function(e) {
      var k = e.key, far = sheet.height * 0.85
      if (e.modifiers & Qt.ControlModifier) { if (k === Qt.Key_Plus || k === Qt.Key_Equal) root.roll(120, Qt.ControlModifier); else if (k === Qt.Key_Minus) root.roll(-120, Qt.ControlModifier); else return }
      else if (k === Qt.Key_Down || k === Qt.Key_J) root.roll(-120)
      else if (k === Qt.Key_Up || k === Qt.Key_K) root.roll(120)
      else if (k === Qt.Key_PageUp || k === Qt.Key_Space && e.modifiers & Qt.ShiftModifier) root.roll(far)
      else if (k === Qt.Key_PageDown || k === Qt.Key_Space) root.roll(-far)
      else if (k === Qt.Key_Home) root.roll(1e6)
      else if (k === Qt.Key_End) root.roll(-1e6)
      else return
      e.accepted = true
    }
  }

  Shortcut { sequences: ["Escape"]; enabled: root.up && !root.covered; onActivated: root.shut() }
  Shortcut { sequences: ["O"]; enabled: root.up && !root.covered; onActivated: root.elsewhere() }
  readonly property bool covered: win.finding || win.helping || win.setting || win.camera

  Rectangle { anchors.fill: parent; color: win.bg }
  Item {
    id: bar
    width: parent.width; height: 52
    Text {
      id: name
      anchors { left: parent.left; leftMargin: 18; verticalCenter: parent.verticalCenter }
      width: Math.min(implicitWidth, Math.max(80, buttons.x - 36)); elide: Text.ElideMiddle; textFormat: Text.PlainText
      text: root.file ? root.file.name : ""; color: win.hot; font { family: win.family; pixelSize: 15; bold: true }
    }
    Text {
      anchors { left: name.right; leftMargin: 16; right: buttons.left; rightMargin: 16; verticalCenter: parent.verticalCenter }
      visible: width > 120; elide: Text.ElideRight; text: "Drag it into any program"; color: win.dim; font { family: win.family; pixelSize: 13 }
    }
    Pull { anchors { fill: parent; rightMargin: parent.width - buttons.x } }
    Row {
      id: buttons
      anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter }
      spacing: 8
      Pill { win: root.win; label: "PDF program"; tip: ({ title: "Your PDF program", words: "Opens it there, to select words or print.", keys: "O" }); onClicked: root.elsewhere() }
      Pill { win: root.win; label: "close"; tip: ({ title: "Back to the page", words: "Puts the PDF away.", keys: "Esc" }); onClicked: root.shut() }
    }
  }
  Loader {
    id: sheet
    anchors { top: bar.bottom; left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: win.rim; rightMargin: win.rim }
    active: root.up
    sourceComponent: WebEngineView {
      id: view
      property url address: ""      // as the engine spells it, so the two can be compared
      profile: root.alone
      backgroundColor: win.bg
      settings.pdfViewerEnabled: true; settings.pluginsEnabled: true   // the first does nothing without the second
      settings.javascriptCanOpenWindows: false
      activeFocusOnPress: false; settings.focusOnNavigationEnabled: false
      Component.onCompleted: { address = root.file.uri + "#toolbar=0&navpanes=0&view=FitH"; url = address }
      onNavigationRequested: function(r) { if (r.isMainFrame && r.url.toString().split("#")[0] !== address.toString().split("#")[0]) r.reject() }
      onPermissionRequested: function(p) { p.deny() }
      onLoadingChanged: function(i) {
        if (i.status === WebEngineView.LoadSucceededStatus) look.restart()
        else if (i.status === WebEngineView.LoadFailedStatus) { root.shut(); win.tell("Couldn't open that PDF: " + i.errorString, false) }
      }
      onRenderProcessTerminated: function(how) { if (how !== WebEngineView.NormalTerminationStatus) { root.shut(); win.tell("That PDF couldn't be drawn. The page is as you left it", false) } }
      // Once for each PDF: reading pixels back off a busy graphics card stops the window.
      Timer { id: look; interval: 900; onTriggered: { var f = root.file; view.grabToImage(function(shot) { if (root.file === f) root.small = shot }, Qt.size(180, Math.round(180 * view.height / Math.max(1, view.width)))) } }
    }
  }
  // The edge is left to the reader's own scroll bar. The wheel goes through to it from everywhere.
  Pull { anchors { fill: sheet; rightMargin: 18 } }

  component Pull: MouseArea {
    property point at
    property bool gone: false
    acceptedButtons: Qt.LeftButton | Qt.RightButton
    cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
    onPressed: function(e) { at = Qt.point(e.x, e.y); gone = e.button !== Qt.LeftButton; root.take() }
    onPositionChanged: function(e) { if (pressed && !gone && root.up && Math.hypot(e.x - at.x, e.y - at.y) > 8) { gone = true; root.carry() } }
  }
}
