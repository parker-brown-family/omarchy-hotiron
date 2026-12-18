import QtQuick
import QtQuick.Shapes
import QtWebEngine

// Reading with a hand. The camera belongs to one small view in the corner, which says only where the hand is
// and what it did. Everything a person sees of it is drawn here, over the page, so the page never learns of it.
// Nothing here sends: the send button and its keys are Main.qml's, and no gesture leads to them.
Item {
  id: root
  required property var win                 // Main.qml
  readonly property var reader: win.reader
  property string phase: "off"             // off, asking, fetching, starting, on
  readonly property bool on: phase === "starting" || phase === "on"
  property var given: null                  // the camera view's address
  property var hand: ({ there: false, awake: false, waking: 0, x: 0.5, y: 0.5, close: 0, pinch: "", reach: null, thumb: "", held: 0 })
  property string doing: "read"             // read, listen, write, draft
  property var lit: null                    // the passage under the hand, in this window's pixels
  property bool picked: false               // framed by a pinch
  property real seconds: 0
  property string why: ""
  property bool counting: false             // the note will be kept by itself in a moment
  property var timing: []                   // the last looks: [taken by the camera, ms to read it, on the screen]
  // The microphone is asked for apart from the camera, each time. Without it a note is typed.
  property bool voice: false
  readonly property bool hearing: doing === "listen" || doing === "write"
  readonly property bool rest: doing === "read" && (!win.active || win.over)   // a hand moves only a page you can see
  z: 5
  property var foot: null                   // a place under the page for the camera's lamp, when the window shows its foot
  readonly property int sill: small.width + 66

  // ---- on and off ----
  function toggle() { on || phase === "fetching" ? stop("") : phase === "asking" ? phase = "off" : begin() }
  property int started: 0                   // each start asked for; a stop makes every answer still coming stale
  function begin() { var t = ++started; win.act({ do: "hands" }, function(r) { if (t === root.started) root.came(r) }) }
  function came(r) {
    if (r.failed) { phase = "off"; return }
    if (r.need) { phase = r.need.fetching ? "fetching" : "asking"; megabytes = r.need.megabytes; already = r.need.near; if (phase === "asking") card.forceActiveFocus(); return }
    if (!alone) alone = forgets.instance()
    given = r; phase = "starting"; idle.restart()
    if (!win.over) win.goIn()
  }
  // Nothing of this view is kept: no name, so no folder, and no disk. Not the pages' profile, so nothing is shared with them.
  WebEngineProfilePrototype { id: forgets }
  property WebEngineProfile alone: null
  property int megabytes: 17
  property bool already: false              // the recogniser is on this machine already
  function fetch() { phase = "fetching"; win.goIn(); win.act({ do: "hands-fetch" }, function(r) { if (root.phase === "fetching") root.came(r) }) }
  function stop(said) {
    started++
    if (phase === "off") return
    var open = doing
    phase = "off"; given = null; counting = false; voice = false; clear(); report()
    win.act({ do: "hands-off" })
    // What was being said isn't lost: the microphone closes now, and the words wait in the open note.
    if (open === "listen") take(false)
    doing = "read"
    if (said) win.tell(said, true)
  }
  function clear() { lit = null; picked = false; hand = { there: false, awake: false, waking: 0, x: hand.x, y: hand.y, close: 0, pinch: "", reach: null, thumb: "", held: 0 } }
  Connections { target: root.on ? win : null; function onFrameSwapped() { for (var i = root.timing.length - 1; i >= 0 && !root.timing[i][2]; i--) root.timing[i][2] = Date.now() } }
  // One line in the window's log when the camera goes off: how quick it was, and nothing about what it saw.
  function report() {
    var t = timing.filter(function(l) { return l[2] }); timing = []
    if (!t.length) return
    var at = function(list, part) { return Math.round(list.sort(function(a, b) { return a - b })[Math.floor(list.length * part)]) }
    var late = t.map(function(l) { return l[2] - l[0] }), read = t.map(function(l) { return l[1] }), gaps = []
    for (var i = 1; i < t.length; i++) if (t[i][0] - t[i - 1][0] < 500) gaps.push(t[i][0] - t[i - 1][0])
    console.info("hands: " + t.length + " looks by the " + by + ", one each " + at(gaps, 0.5) + " ms; reading a frame " + at(read, 0.5) + " ms (slowest 5%: " + at(read, 0.95) + "); camera to screen " + at(late, 0.5) + " ms (slowest 5%: " + at(late, 0.95) + ")")
  }
  property string by: ""
  Timer { id: idle; interval: 180000; running: root.on && root.doing === "read"; onTriggered: root.stop("Camera off: no hand for three minutes") }

  // ---- what the hand did ----
  function px(v) { return v * root.height / win.zoom }
  readonly property int inset: win.film || win.bare || win.look ? 0 : 3   // the open card's mark, down the side of the page
  function here(p) { return p ? Object.assign(p, { x: p.x * win.zoom + inset, y: p.y * win.zoom, w: p.w * win.zoom, h: p.h * win.zoom }) : null }
  function at(x, y, then) {
    var r = reader, z = win.zoom
    if (!r) return
    r.hand("at", [(x * root.width - inset) / z, y * root.height / z], function(p) { if (r === root.reader) then(here(p)) })
  }
  property real asked: 0                    // one question at a time, but an answer that never comes is not waited for
  function follow() {
    var now = Date.now()
    if (now - asked < 250 || !reader || !hand.awake || hand.pinch || picked && lit) return
    asked = now
    at(hand.x, hand.y, function(p) { if (root.asked !== now) return; root.asked = 0; if (root.hand.awake && !root.hand.pinch && root.doing === "read") root.light(p) })
  }
  // What was lit, and when: a pinch moves the hand, and it means the passage that was lit before it did.
  property var lately: []
  function light(p) {
    if ((p ? p.id : "") !== (lit ? lit.id : "")) { lately.push([Date.now(), p]); if (lately.length > 12) lately.shift() }
    lit = p
  }
  function took(m) {
    hand = m
    if (m.awake) idle.restart()
    for (var i = 0; i < m.did.length; i++) did(m.did[i])
    follow()
    if (timing.length > 900) timing.shift()
    timing.push([m.shot, m.took, 0])
  }
  function did(d) {
    var r = reader
    if (!r) return
    if (d.do === "sleep") { light(null); picked = false }
    else if (d.do === "shut") {
      if (picked) return
      var then = Date.now() - d.ago, was = null
      for (var i = 0; i < lately.length && lately[i][0] <= then; i++) was = lately[i][1]
      if (was && lit && was.id !== lit.id) { r.hand("choose", [was.id]); lit = was }
    }
    else if (d.do === "wake") r.hand("wake")
    else if (d.do === "grab") { light(null); picked = false; r.hand("grab", [(d.x * root.width - inset) / win.zoom, d.y * root.height / win.zoom]) }
    else if (d.do === "pull") r.hand("pull", [px(d.by)])
    else if (d.do === "let") { r.hand("let", [px(d.v)]); if (d.v) asked = Date.now() + 400 }   // nothing lights while the page glides
    else if (d.do === "pick") {
      if (picked && lit && near(d)) return note()
      first = d
      if (picked) { picked = false; return at(d.x, d.y, function(p) { root.light(p); root.picked = !!p }) }
      if (lit) { picked = true; pop.restart() }
    }
    else if (d.do === "up") { if (doing === "listen") take(true); else if (doing === "draft") keep() }
    else if (d.do === "down" && doing !== "read") drop()
  }
  // The second pinch needn't land exactly: a hand drifts between the two. Near the first one, or near the passage.
  property var first: ({ x: 0, y: 0 })
  function near(d) { var x = d.x * root.width, y = d.y * root.height; return Math.abs(d.x - first.x) < 0.14 && Math.abs(d.y - first.y) < 0.1 || x > lit.x - 90 && x < lit.x + lit.w + 90 && y > lit.y - 60 && y < lit.y + lit.h + 60 }

  // ---- a note, said aloud ----
  property var noted: null                  // the page the note is on
  property var noteBox: null                // where it is being written, over the page
  // Chosen or being written on: the light stays on the passage if the page moves under it.
  function stay() {
    var r = reader
    if (!r) return
    r.hand("where", [], function(p) {
      if (r !== root.reader || !root.picked) return
      if (!p) { root.lit = null; root.noteBox = null; return }
      root.noteBox = root.here(p.box)
      root.lit = root.here(p)
    })
  }
  Timer { interval: 70; repeat: true; running: root.on && root.picked; onTriggered: root.stay() }
  readonly property bool covered: doing !== "read" && !!noted && !!noted.given && /^(brief|kit)$/.test(noted.given.kind)  // its own note box lies over the page
  function note() {
    var r = reader
    r.hand("open", [], function(open) {
      if (!open || r !== root.reader) { root.picked = false; return }
      noted = r; why = ""; doing = "draft"; r.take()
      if (voice) listen()
    })
  }
  function listen() {
    why = ""; seconds = 0; counting = false; doing = "listen"
    win.act({ do: "listen" }, function(got) { if (got.failed) { win.said = ""; root.why = got.said; if (root.doing === "listen") root.doing = "draft" } else if (!root.hearing) win.act({ do: "hush" }) })
  }
  // Ctrl+M, and nothing else, lets a pinch open the microphone, until the camera goes off.
  function speak() {
    voice = !voice
    if (voice && doing === "draft") listen()
    else if (!voice && doing === "listen") take(false)   // it closes now, and what was said is still yours
    else if (doing !== "write") win.tell(voice ? "A pinch that starts a note now opens the microphone. Ctrl+M stops that" : "The microphone stays off, so notes are typed", true)
  }
  // Another page is in front: what was lit was on the last one.
  onReaderChanged: if (doing === "read") { lit = null; picked = false; lately = [] }
  function take(keeping) {
    var r = noted
    if (on) doing = "write"
    win.act({ do: "heard" }, function(got) {
      if (got.failed) { root.why = got.said; win.said = "" } else if (!got.text) root.why = "Nothing was heard, so type the note or put your thumb down"
      // Heard words are kept somewhere the person can see: in the note, or, when the note has closed meanwhile, said back.
      var lost = function() { win.tell("The note closed before your words came: \u201c" + got.text + "\u201d", false) }
      if (got.text) { if (r) r.hand("say", [got.text], function(put) { if (!put) lost() }); else lost() }
      if (root.doing === "read" && (got.failed || !got.text)) win.tell(root.why, false)
      if (root.doing !== "write") return
      root.doing = "draft"
      root.counting = keeping && !!got.text
    })
  }
  function keep() {
    counting = false
    if (noted) noted.hand("keep", [], function(kept) { if (kept) { root.ended(); root.kept() } else root.why = "There's nothing in the note yet" })
  }
  function drop() {
    counting = false
    if (doing === "listen") win.act({ do: "hush" })
    if (noted) noted.hand("drop")
    ended()
  }
  function ended() { doing = "read"; noted = null; why = ""; picked = false; lit = null; noteBox = null }
  signal kept()
  onKept: { bloom.restart(); win.tell("Note kept. Ctrl+Shift+Enter sends your notes", true) }
  onDoingChanged: { if (doing !== "draft") counting = false; tune() }
  onRestChanged: tune()
  function tune() { if (phase === "on") eye.run("eye.turn('" + (rest ? "rest" : doing === "read" ? "read" : "thumb") + "')"); if (rest) clear() }
  // The note may also be added, or closed, with the keyboard.
  Timer {
    interval: 400; repeat: true; running: root.on && root.noted !== null
    onTriggered: {
      if (root.doing === "listen") root.seconds += 0.4
      if (root.noted !== root.reader) return root.away()
      root.noted.hand("busy", [], function(busy) { if (busy === false && root.doing !== "read" && root.doing !== "write") root.away() })
    }
  }
  // Another page was opened mid-sentence: the words still go to the note they were said for.
  function away() { if (doing === "listen") { if (noted !== reader) take(false); else win.act({ do: "hush" }) } ended() }
  Connections { target: root.noted; function onTouchedChanged() { root.counting = false } }
  NumberAnimation { id: count; target: ring; property: "t"; from: 0; to: 1; duration: 2600; running: root.counting; onFinished: if (root.counting) root.keep() }
  QtObject { id: ring; property real t: 0 }
  Component.onDestruction: if (doing === "listen") win.act({ do: "hush" })

  // ---- on the page: the passage, and the hand ----
  // Chosen: the passage is left exactly as it is, and the rest of the page steps back from it.
  Item {
    id: dusk
    anchors.fill: parent
    clip: true
    visible: opacity > 0 && !win.over; opacity: root.picked && frame.there ? 1 : 0
    Behavior on opacity { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
    readonly property var box: root.noteBox   // the note being written is lit too
    readonly property real round: !win.rim ? 0 : win.look === 2 ? 5 : 12   // the page's own corners, as Hearth.qml cuts them
    Shape {
      anchors.fill: parent
      ShapePath {
        strokeWidth: -1; fillColor: Qt.rgba(0, 0, 0, 0.4); fillRule: ShapePath.OddEvenFill
        PathRectangle { width: dusk.width; height: dusk.height; bottomLeftRadius: dusk.round; bottomRightRadius: dusk.round }
        PathRectangle { x: frame.x; y: frame.y; width: frame.width; height: frame.height; radius: 4 }
        PathRectangle { x: dusk.box ? dusk.box.x : 0; y: dusk.box ? dusk.box.y : 0; width: dusk.box ? dusk.box.w : 0; height: dusk.box ? dusk.box.h : 0; radius: 10 }
      }
    }
    // The light round its edge, outside it only.
    Repeater { model: [0.5, 0.3, 0.17, 0.08]
      Rectangle { required property real modelData; required property int index; readonly property int o: 2 * (index + 1)
        x: frame.x - o; y: frame.y - o; width: frame.width + 2 * o; height: frame.height + 2 * o; radius: 4 + o; color: "transparent"; border { width: 2; color: win.tint(win.phosphor, modelData) } } }
  }
  Rectangle {
    id: frame
    readonly property real out: root.picked ? 7 : 5
    property var p: ({ x: 0, y: 0, w: 0, h: 0 })   // where it was, while it fades
    readonly property real cut: root.noteBox && root.noteBox.y > p.y + 24 && root.noteBox.y < p.y + p.h + out ? root.noteBox.y : 0   // where the note lies over the passage, the frame stops
    readonly property bool there: !!root.lit && !root.covered && !(root.hand.pinch === "pull")
    Connections { target: root; function onLitChanged() { if (root.lit) frame.p = root.lit } }
    visible: opacity > 0 && !win.over
    opacity: there ? 1 : 0
    x: Math.max(3, p.x - out); y: p.y - out; width: Math.min(root.width - 3, p.x + p.w + out) - Math.max(3, p.x - out); height: (cut > 0 ? cut - p.y : p.h + out) + out; radius: 4
    color: win.tint(win.hot, root.picked ? 0 : 0.08)
    border { width: 2; color: win.tint(win.hot, root.picked ? 1 : 0.55) }
    Behavior on opacity { NumberAnimation { duration: 120 } }
    Behavior on x { enabled: frame.opacity > 0.5; NumberAnimation { duration: 130; easing.type: Easing.OutCubic } }
    Behavior on y { enabled: frame.opacity > 0.5; NumberAnimation { duration: 130; easing.type: Easing.OutCubic } }
    Behavior on width { enabled: frame.opacity > 0.5; NumberAnimation { duration: 130; easing.type: Easing.OutCubic } }
    Behavior on height { enabled: frame.opacity > 0.5; NumberAnimation { duration: 130; easing.type: Easing.OutCubic } }
    SequentialAnimation { id: pop; NumberAnimation { target: frame; property: "scale"; from: 1; to: 1.014; duration: 70 } NumberAnimation { target: frame; property: "scale"; to: 1; duration: 160; easing.type: Easing.OutBack } }
    Rectangle {
      visible: root.picked && root.doing === "read"
      anchors { right: parent.right; rightMargin: 10; verticalCenter: frame.y > 20 ? parent.top : parent.bottom }
      width: tip.implicitWidth + 22; height: 26; radius: 13; color: win.hot
      Text { id: tip; anchors.centerIn: parent; text: root.voice ? "pinch again to say a note" : "pinch again to write a note"; color: win.bg; font { family: win.family; pixelSize: 12; bold: true } }
    }
  }
  // Kept: the passage glows once, and is left alone.
  Rectangle {
    id: glow
    visible: opacity > 0; opacity: 0
    x: frame.x; y: frame.y; width: frame.width; height: frame.height; radius: 4; color: win.tint(Qt.color(win.model.theme.green || win.hot), 0.25); border { width: 2; color: win.model.theme.green || win.hot }
    NumberAnimation { id: bloom; target: glow; property: "opacity"; from: 1; to: 0; duration: 900; easing.type: Easing.InQuad }
  }

  // Thumb and finger, as far apart as yours are. They meet when you pinch.
  Item {
    id: pointer
    property real sx: root.width / 2
    property real sy: root.height / 2
    readonly property bool there: root.hand.awake && root.doing === "read"
    visible: opacity > 0 && !win.over; opacity: there ? 1 : 0; scale: there ? 1 : 1.8
    Behavior on opacity { NumberAnimation { duration: 140 } }
    Behavior on scale { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
    x: sx; y: sy
    // Thirty looks a second, drawn at the screen's own rate: a third of the way there each 60th.
    FrameAnimation {
      running: pointer.visible
      onTriggered: {
        var k = 1 - Math.exp(-frameTime * 45), tx = root.hand.x * root.width, ty = root.hand.y * root.height
        pointer.sx += (tx - pointer.sx) * k; pointer.sy += (ty - pointer.sy) * k
      }
    }
    onThereChanged: if (there) { sx = root.hand.x * root.width; sy = root.hand.y * root.height }
    readonly property bool closed: root.hand.pinch !== ""
    readonly property real wide: closed ? 0 : 7 + 17 * (1 - root.hand.close)
    readonly property real turn: root.hand.reach ? Math.atan2(root.hand.reach[1], root.hand.reach[0]) : -0.8
    Repeater {
      model: [-1, 1]
      Rectangle {
        required property int modelData
        x: Math.cos(pointer.turn) * pointer.wide * modelData - width / 2
        y: Math.sin(pointer.turn) * pointer.wide * modelData - height / 2
        width: pointer.closed ? 22 : 14; height: width; radius: width / 2
        color: win.hot; border { width: 2; color: win.bg }
        Behavior on x { NumberAnimation { duration: 50 } }
        Behavior on y { NumberAnimation { duration: 50 } }
        Behavior on width { NumberAnimation { duration: 90; easing.type: Easing.OutBack } }
      }
    }
    Text { visible: root.hand.pinch === "pull"; x: -width / 2; y: -38; text: "▲"; color: win.hot; style: Text.Outline; styleColor: win.bg; font.pixelSize: 14 }
    Text { visible: root.hand.pinch === "pull"; x: -width / 2; y: 20; text: "▼"; color: win.hot; style: Text.Outline; styleColor: win.bg; font.pixelSize: 14 }
  }

  // ---- the corner: the camera is on, what it sees, and what you can do now ----
  Rectangle {
    id: tile
    readonly property bool big: root.phase === "on" && (root.hand.there || root.doing !== "read")
    visible: root.on
    // Under the page until a hand is up, so it lies over nothing you might want to press.
    readonly property bool low: !big && !!root.foot
    x: low ? root.foot.x : root.width - width - 16; y: low ? root.foot.y : root.height - height - 16
    width: big ? 208 : root.sill; height: big ? 208 : 34; radius: big ? 14 : 17
    Behavior on x { enabled: root.phase === "on"; NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
    Behavior on y { enabled: root.phase === "on"; NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
    color: win.cardFill; border { width: 1; color: win.tint(root.hand.awake || root.doing !== "read" ? win.hot : win.ink, 0.45) }
    Behavior on width { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
    Behavior on height { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
    Behavior on radius { NumberAnimation { duration: 200 } }
    Loader {
      id: eye
      active: root.on
      x: tile.big ? 14 : 10; y: tile.big ? 34 : 3; width: tile.big ? 180 : 38; height: tile.big ? 126 : 28
      function run(code) { if (item) item.runJavaScript(code) }
      sourceComponent: WebEngineView {
        profile: root.alone
        backgroundColor: "transparent"
        settings.focusOnNavigationEnabled: false
        activeFocusOnPress: false
        url: root.given ? root.given.url : "about:blank"
        onPermissionRequested: function(p) {
          // The camera, for this address. Never the microphone, and never anything else.
          root.given && p.permissionType === WebEnginePermission.PermissionType.MediaVideoCapture && root.given.url.indexOf(p.origin.toString()) === 0 ? p.grant() : p.deny()
        }
        onNavigationRequested: function(r) { if (!root.given || r.url.toString() !== root.given.url) r.reject() }
        onLoadingChanged: function(i) { if (i.status === WebEngineView.LoadSucceededStatus && root.given) runJavaScript("eye.start(" + JSON.stringify({ nonce: root.given.nonce, hot: win.phosphor.toString(), ink: win.ink.toString() }) + ")") }
        onRenderProcessTerminated: function(how) { if (how !== WebEngineView.NormalTerminationStatus) root.stop("The hand view stopped, so the camera is off") }
        onJavaScriptConsoleMessage: function(level, text) {
          if (!root.given || text.indexOf(root.given.nonce) !== 0) return
          var m = JSON.parse(text.slice(root.given.nonce.length))
          if (m.what === "hand") { if (root.phase === "on") root.took(m) }
          else if (m.what === "ready") { root.by = m.by; root.phase = "on"; root.tune() }
          else if (m.what === "failed") { var why = m.why; root.stop(""); win.tell(why + ", so hands are off", false) }
        }
      }
    }
    Text { visible: tile.big && root.doing !== "read" && !root.hand.there; anchors.centerIn: eye; text: "👍   👎"; opacity: 0.55; font.pixelSize: 30 }
    component Lamp: Row { // filled while it is on, hollow while it is off
      property bool lit: false
      property string says: ""
      spacing: 6
      Rectangle { width: 8; height: 8; radius: 4; color: parent.lit ? win.bad : "transparent"; border { width: parent.lit ? 0 : 1; color: win.dim } anchors.verticalCenter: parent.verticalCenter }
      Text { text: parent.says; color: parent.lit ? win.ink : win.dim; font { family: win.family; pixelSize: 10; letterSpacing: 1; bold: true } }
    }
    Lamp { x: 14; y: 12; visible: tile.big && tile.height > 60; lit: true; says: "CAMERA ON" }
    Lamp { x: tile.width - width - 14; y: 12; visible: tile.big && tile.height > 60; lit: root.doing === "listen"; says: root.doing === "listen" ? "MIC ON" : "MIC OFF" }
    Text {
      visible: tile.big && tile.height > 180
      anchors { bottom: parent.bottom; bottomMargin: 10; horizontalCenter: parent.horizontalCenter }
      width: 190; height: 32; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; wrapMode: Text.Wrap; lineHeight: 1.1
      text: root.saying; color: root.hand.awake || root.doing !== "read" ? win.hot : win.ink; font { family: win.family; pixelSize: 12 }
    }
    Row {
      id: small
      anchors { left: parent.left; leftMargin: 52; verticalCenter: parent.verticalCenter }
      visible: !tile.big; spacing: 8
      Rectangle { width: 8; height: 8; radius: 4; color: win.bad; anchors.verticalCenter: parent.verticalCenter }
      Text { text: root.phase === "starting" ? "Camera starting" : root.rest ? (win.active ? "Camera on · waits for the page" : "Camera on · waits for this window") : "Camera on · raise an open hand"; color: win.ink; font { family: win.family; pixelSize: 12 } }
    }
    HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
    MouseArea { anchors.fill: parent; onClicked: root.stop("Camera off") }
    Rectangle {
      visible: over.hovered; anchors.fill: parent; radius: parent.radius; color: win.tint(win.bg, 0.86)
      Text { anchors.centerIn: parent; text: tile.big ? "Turn the camera off\nEsc does it too" : "Turn the camera off · Esc"; horizontalAlignment: Text.AlignHCenter; color: win.ink; font { family: win.family; pixelSize: 12 } }
    }
  }
  readonly property string saying: doing === "listen" ? "thumb up ends it" : doing === "write" ? "writing it down" : doing === "draft" ? "up keeps it, down drops it"
    : !hand.awake ? hand.waking > 0 ? "hold it there" : "open your hand, hold still" : hand.pinch === "pull" ? "pull the page, let go to glide" : picked ? (voice ? "pinch again and talk" : "pinch again for a note") : "pinch: choose\npinch and pull: scroll"

  // ---- the note being said ----
  Rectangle {
    visible: opacity > 0; opacity: root.on && root.doing !== "read" ? 1 : 0
    Behavior on opacity { NumberAnimation { duration: 140 } }
    x: 16; width: root.width - 208 - 44
    // At the foot, unless the note is being written there.
    readonly property bool above: !!root.noteBox && root.noteBox.y + root.noteBox.h > root.height - 84 && frame.y > 84
    y: above ? 16 : root.height - height - 16
    height: 64; radius: 14; color: win.cardFill; border { width: 1; color: win.tint(win.hot, 0.6) }
    Item {
      id: dot
      x: 20; anchors.verticalCenter: parent.verticalCenter; width: 24; height: 24
      Rectangle {
        anchors.centerIn: parent; width: 24; height: 24; radius: 12; color: win.tint(win.bad, 0.35); visible: root.doing === "listen"
        SequentialAnimation on scale { running: root.doing === "listen"; loops: Animation.Infinite; NumberAnimation { from: 0.6; to: 1.5; duration: 900; easing.type: Easing.OutQuad } NumberAnimation { to: 0.6; duration: 700; easing.type: Easing.InOutQuad } }
      }
      Rectangle { anchors.centerIn: parent; width: 12; height: 12; radius: 6; color: root.doing === "listen" ? win.bad : win.hot; opacity: root.doing === "write" ? 0.5 : 1 }
    }
    Column {
      anchors { left: dot.right; leftMargin: 14; right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter }
      spacing: 4
      Text { width: parent.width; elide: Text.ElideRight; textFormat: Text.PlainText; color: win.ink; font { family: win.family; pixelSize: 15; bold: true }
        text: root.doing === "listen" ? "Listening  " + Math.floor(root.seconds / 60) + ":" + ("0" + Math.floor(root.seconds % 60)).slice(-2) : root.doing === "write" ? "Writing it down" : root.counting ? "Keeping this note" : root.voice ? "Your note" : "Type your note" }
      Text { width: parent.width; elide: Text.ElideRight; textFormat: Text.PlainText; color: root.why ? win.bad : win.dim; font { family: win.family; pixelSize: 12 }
        text: root.why || (root.doing === "listen" ? "Rest your arm while you talk. 👍 when you've said it, 👎 to drop it" : root.doing === "write" ? "Your dictation is turning it into words" : root.voice ? "👍 keeps it, 👎 drops it. Type to change it" : "👍 keeps it, 👎 drops it. Ctrl+M to say it instead") }
    }
    Rectangle { visible: root.counting; anchors { left: parent.left; bottom: parent.bottom; leftMargin: 14 } height: 3; radius: 2; color: win.hot; width: (parent.width - 28) * (1 - ring.t) }
  }

  // ---- the first time ----
  Rectangle {
    id: card
    visible: root.phase === "asking" || root.phase === "fetching"
    anchors.centerIn: parent
    width: Math.min(parent.width - 40, 560); height: says.height + 56; radius: 12; color: win.paneFill; border { width: 1; color: win.tint(win.hot, 0.6) }
    Keys.onPressed: function(e) {
      if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) { if (root.phase === "asking") root.fetch() } else if (e.key === Qt.Key_Escape) { root.phase = "off"; win.goIn() } else return
      e.accepted = true
    }
    Column {
      id: says
      x: 28; y: 28; width: parent.width - 56; spacing: 14
      Text { text: "READ WITH YOUR HANDS"; color: win.ink; font { family: win.family; pixelSize: 16; letterSpacing: 2; bold: true } }
      Text { width: parent.width; wrapMode: Text.Wrap; lineHeight: 1.25; color: win.ink; font { family: win.family; pixelSize: 14 }
        text: "The camera watches for one hand. Pull the page, choose a passage, write a note.\n\nThe picture stays in this window. It is never saved, never sent, and no page can see it. The microphone stays off until you press Ctrl+M. Esc turns it all off.\n\n" + (root.already ? "It reads your hand with Google's hand recogniser, which is already on this computer." : "It needs Google's hand recogniser first: " + root.megabytes + " MB, fetched once from npmjs.org and googleapis.com.") }
      Row {
        spacing: 10; visible: root.phase === "asking"
        Pill { win: root.win; strong: true; label: root.already ? "⏎  turn the camera on" : "⏎  fetch it and turn on"; onClicked: root.fetch() }
        Pill { win: root.win; label: "Esc  not now"; onClicked: { root.phase = "off"; win.goIn() } }
      }
      Rectangle { visible: root.phase === "fetching"; width: parent.width; height: 8; radius: 4; color: win.trayFill
        Rectangle { height: 8; radius: 4; color: win.hot; width: parent.width * Math.max(0.02, Math.min(1, (win.model.fetched || 0) / (root.megabytes * 1e6))) } }
    }
  }
}
