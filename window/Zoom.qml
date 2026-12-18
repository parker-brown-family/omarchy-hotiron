import QtQuick

// A picture grown out of its page to fill the window, and shrunk back to where it was.
Item {
  id: root
  property var win
  property var from: null             // where it is drawn on the page, in window pixels
  property var carried: null          // its file
  property real t: 0
  property bool leaving: false
  property bool stepping: false       // the gallery went on to another: the ground stays while it comes in
  readonly property bool up: from !== null
  readonly property var pic: /\.(gif|webp)$/i.test(still.source) ? moving : still
  visible: up
  anchors.fill: parent

  function open(spot, got) {
    // One already up gives way to the next where it stands; the next fades in at its own size.
    stepping = up && !leaving && t > 0
    close.stop(); grow.stop(); from = spot; carried = got; leaving = false; t = 0; fade = stepping
    still.source = got.uri; moving.source = pic === moving ? got.uri : ""; begin()
  }
  // "3 / 11", for about a second, each time the gallery steps. It waits for the picture to show.
  property string counted: ""
  property bool fresh: false
  function count(words) { counted = words; fresh = true }
  function begin() {
    if (!up || leaving || grow.running || t > 0) return
    // The keys stay with the page, which hands the picture's back (web/guest.js); `keys` hears them if the page has none.
    if (still.status === Image.Ready) { win.lift(); grow.start(); if (win.zoomed && win.zoomed.ready) win.zoomed.take(); else keys.forceActiveFocus(); if (fresh) { fresh = false; tally.restart() } }
    else if (still.status === Image.Error) { drop(); win.tell("That picture can't be opened on its own", false) }
  }
  function shut() {
    if (!up || leaving) return
    leaving = true; stepping = false
    // Back to where it is now. If that is off the screen, it fades where it stands.
    win.whereNow(function(spot) { root.fade = !(spot && spot.seen); if (!root.fade) root.from = spot; close.start() })
  }
  property bool fade: false
  function drop() { var was = win; grow.stop(); close.stop(); from = null; carried = null; t = 0; fade = false; leaving = false; stepping = false; fresh = false; tally.stop(); still.source = ""; moving.source = ""; was.landed() }
  NumberAnimation { id: grow; target: root; property: "t"; to: 1; duration: 260; easing.type: Easing.OutCubic }
  SequentialAnimation { id: close; NumberAnimation { target: root; property: "t"; to: 0; duration: 220; easing.type: Easing.InOutCubic } ScriptAction { script: root.drop() } }

  Rectangle { anchors.fill: parent; color: win.bg; opacity: Math.min(1, (root.stepping ? 1 : root.t) * 1.7) * 0.96 }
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
    text: "Click to put it back  ·  drag it out into any program  ·  ,  .  the one before or after  ·  F11 whole screen"; color: win.ink; style: Text.Outline; styleColor: win.bg; font { family: win.family; pixelSize: 13 }
    Timer { id: hint; interval: 2600; running: root.t === 1 }
  }
  Rectangle {
    anchors { top: parent.top; horizontalCenter: parent.horizontalCenter; topMargin: 32 }
    width: tallyWords.implicitWidth + 36; height: 42; radius: 21
    color: Qt.rgba(0, 0, 0, 0.72)
    opacity: tally.running ? 1 : 0; visible: opacity > 0
    Behavior on opacity { NumberAnimation { duration: 160 } }
    Text { id: tallyWords; anchors.centerIn: parent; textFormat: Text.PlainText; text: root.counted; color: win.hot; font { family: win.family; pixelSize: 18; bold: true } }
    Timer { id: tally; interval: 1000 }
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
      if (e.key === Qt.Key_Comma || e.key === Qt.Key_Period) { if (!e.isAutoRepeat && !root.leaving) win.gallery(e.key === Qt.Key_Period ? 1 : -1); e.accepted = true; return }
      if ([Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space, Qt.Key_Z].indexOf(e.key) >= 0 && !e.isAutoRepeat) root.shut()
      e.accepted = true
    }
  }
}
