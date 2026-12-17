import QtQuick

// A picture grown out of its page to fill the window, and shrunk back to where it was.
Item {
  id: root
  property var win
  property var from: null             // where it is drawn on the page, in window pixels
  property var carried: null          // its file
  property real t: 0
  property bool leaving: false
  readonly property bool up: from !== null
  readonly property var pic: /\.(gif|webp)$/i.test(still.source) ? moving : still
  visible: up
  anchors.fill: parent

  function open(spot, got) { close.stop(); from = spot; carried = got; leaving = false; t = 0; still.source = got.uri; if (pic === moving) moving.source = got.uri; begin() }
  function begin() {
    if (!up || leaving || grow.running || t > 0) return
    if (still.status === Image.Ready) { win.lift(); grow.start(); keys.forceActiveFocus() }
    else if (still.status === Image.Error) { drop(); win.tell("That picture can't be opened on its own", false) }
  }
  function shut() {
    if (!up || leaving) return
    leaving = true
    // Back to where it is now. If that is off the screen, it fades where it stands.
    win.whereNow(function(spot) { if (spot && spot.seen) root.from = spot; else root.fade = true; close.start() })
  }
  property bool fade: false
  function drop() { var was = win; from = null; carried = null; t = 0; fade = false; leaving = false; still.source = ""; moving.source = ""; was.landed() }
  NumberAnimation { id: grow; target: root; property: "t"; to: 1; duration: 260; easing.type: Easing.OutCubic }
  SequentialAnimation { id: close; NumberAnimation { target: root; property: "t"; to: 0; duration: 220; easing.type: Easing.InOutCubic } ScriptAction { script: root.drop() } }

  Rectangle { anchors.fill: parent; color: win.bg; opacity: Math.min(1, root.t * 1.7) * 0.96 }
  Item {
    id: frame
    readonly property real nw: Math.max(1, still.implicitWidth)
    readonly property real nh: Math.max(1, still.implicitHeight)
    readonly property real k: Math.min(root.width / nw, root.height / nh)
    readonly property real s: root.fade ? 1 : root.t
    function lerp(a, b) { return a + (b - a) * s }
    x: root.up ? lerp(root.from.x, (root.width - nw * k) / 2) : 0
    y: root.up ? lerp(root.from.y, (root.height - nh * k) / 2) : 0
    width: root.up ? lerp(root.from.w, nw * k) : 0
    height: root.up ? lerp(root.from.h, nh * k) : 0
    opacity: root.fade ? root.t : 1
    clip: true
    Image { id: still; anchors.fill: parent; asynchronous: true; cache: false; mipmap: true; fillMode: Image.PreserveAspectCrop; visible: root.t > 0 && root.pic === still; onStatusChanged: root.begin() }
    AnimatedImage { id: moving; anchors.fill: parent; cache: false; fillMode: Image.PreserveAspectCrop; visible: root.t > 0 && root.pic === moving }
  }
  Text {
    anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 18 }
    opacity: hint.running ? 0.9 : 0; Behavior on opacity { NumberAnimation { duration: 300 } }
    text: "Click to put it back  ·  drag it out into any program  ·  F11 whole screen"; color: win.ink; style: Text.Outline; styleColor: win.bg; font { family: win.family; pixelSize: 13 }
    Timer { id: hint; interval: 2600; running: root.t === 1 }
  }
  MouseArea {
    id: area
    property point at
    property bool gone: false
    anchors.fill: parent
    enabled: root.up
    acceptedButtons: Qt.LeftButton | Qt.BackButton
    cursorShape: Qt.PointingHandCursor
    onPressed: function(e) { at = Qt.point(e.x, e.y); gone = false }
    onPositionChanged: function(e) { if (pressed && !gone && Math.hypot(e.x - at.x, e.y - at.y) > 8 && root.carried) { gone = true; win.carry(root.carried) } }
    onReleased: if (!gone) root.shut()
    onWheel: function(w) { w.accepted = true }
  }
  Item {
    id: keys
    Keys.onPressed: function(e) {
      if (e.modifiers & (Qt.ControlModifier | Qt.AltModifier) || e.key === Qt.Key_F11) return
      if ([Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space, Qt.Key_Z].indexOf(e.key) >= 0 && !e.isAutoRepeat) root.shut()
      e.accepted = true
    }
  }
}
