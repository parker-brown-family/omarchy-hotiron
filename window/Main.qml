import QtQuick
import QtQuick.Controls
import QtQuick.Effects
import QtQuick.Window
import QtCore
import QtWebEngine

Window {
  id: root
  visible: true
  width: 1080; height: 1500
  minimumWidth: 420; minimumHeight: 320
  title: "Artifactory"
  color: c.background

  readonly property string address: Qt.application.arguments[Qt.application.arguments.length - 2]
  readonly property string home: Qt.application.arguments[Qt.application.arguments.length - 1]
  property var model: ({ v: 0, tab: "new", query: "", counts: { new: 0, sent: 0, done: 0 }, stack: [], list: [], changed: [], wanted: null, now: 0,
    theme: { background: "#14161c", foreground: "#cdd1d8", accent: "#dcb468", green: "#8ba686", red: "#d9636c" } })
  readonly property var c: model.theme
  readonly property color lift: c.lighter_background || Qt.tint(c.background, Qt.alpha(c.foreground, 0.08))
  readonly property color glass: Qt.alpha(c.background, 0.58)
  readonly property color glassHigh: Qt.alpha(lift, 0.8)
  readonly property color line: Qt.alpha(c.foreground, 0.14)
  readonly property color lineHigh: Qt.alpha(c.foreground, 0.27)
  readonly property string style: styled.status === FontLoader.Ready ? styled.name : "sans-serif"
  readonly property string plain: plained.status === FontLoader.Ready ? plained.name : "sans-serif"
  FontLoader { id: styled; source: "fonts/Federo-Regular.woff2" }
  FontLoader { id: plained; source: "fonts/IBMPlexSans-var.woff2" }
  readonly property bool wide: width >= 1300
  readonly property color soft: c.dark_foreground || Qt.alpha(c.foreground, 0.7)
  property alias zoom: kept.zoom

  property int now: 0                  // the page on show; 0 is the stack
  property int before: 0               // the page Esc goes back to
  property var live: []                // pages kept loaded, newest first
  readonly property var page: { for (var l of [model.stack, model.list]) for (var p of l) if (p.id === now) return p; return known[now] || null }
  property var known: ({})
  property bool sending: false

  Settings { id: kept; location: "file://" + root.home + "/window.ini"; property real zoom: 1.0 }

  WebEngineProfilePrototype {
    id: storage
    storageName: "pages"
    persistentStoragePath: root.home + "/browser"
    cachePath: root.home + "/browser/cache"
    httpCacheMaximumSize: 100 * 1048576
  }
  property WebEngineProfile profile: null  // made once the window is: the engine crashes on an empty one
  Connections { target: root.profile; function onDownloadRequested(d) { d.accept(); root.tell("Saving " + d.downloadFileName + " to Downloads", true) } }

  // ---- the desk ----
  function request(method, what, body, then) {
    var x = new XMLHttpRequest()
    x.onreadystatechange = function() {
      if (x.readyState !== XMLHttpRequest.DONE) return
      var r = null
      try { r = JSON.parse(x.responseText) } catch (e) {}
      then(r)
    }
    x.open(method, address + "/" + what)
    if (body) x.setRequestHeader("Content-Type", "application/json")
    x.send(body ? JSON.stringify(body) : null)
  }
  function watch() {
    request("GET", "state?v=" + model.v, null, function(r) {
      if (!r) return again.start()
      var wanted = r.wanted && (!model.wanted || r.wanted[0] !== model.wanted[0]) ? r.wanted[1] : 0
      model = r
      var k = known
      r.stack.concat(r.list).forEach(function(p) { k[p.id] = p })
      known = k
      if (wanted) show(wanted)
      Qt.callLater(watch)
    })
  }
  Timer { id: again; interval: 500; onTriggered: root.watch() }
  function act(a, then) {
    request("POST", "act", a, function(r) {
      r = r || { failed: true, said: "Artifactory stopped answering", good: false }
      if (r.said) tell(r.said, r.good)
      if (r.show) show(r.show)
      if (then) then(r)
    })
  }
  function find(tab, q) { act({ do: "find", tab: tab, q: q }) }
  Component.onCompleted: { profile = storage.instance(); stack.take(); watch() }

  // ---- moving about ----
  function reader() { for (var i = 0; i < pages.count; i++) { var it = pages.itemAt(i); if (it && it.pageId === now) return it } return null }
  function show(id) {
    if (live.indexOf(id) < 0) live = [id].concat(live).slice(0, 5)
    else if (live.length > 4) live = [id].concat(live.filter(function(x) { return x !== id }))
    now = id
    searching = false
    var r = reader()
    if (r) r.take()
  }
  function toStack() { if (now) before = now; now = 0; stack.take() }
  function backToPage() { if (before) show(before) }
  function step(by) {
    var s = model.stack, i = s.findIndex(function(p) { return p.id === now })
    if (s.length) show(s[(i + by + s.length) % s.length].id)
  }
  // Answered or done: on to the next one that needs you, or the stack when none does.
  function onward(from) {
    var s = model.stack, i = s.findIndex(function(p) { return p.id === from })
    var next = s.filter(function(p) { return p.id !== from })
    before = 0
    if (next.length) show(i >= 0 && s[i + 1] ? s[i + 1].id : next[0].id)
    else { now = 0; stack.take() }
  }
  function send() {
    var r = reader(), id = now
    if (!r || sending) return
    sending = true
    r.snapshot(function(state) {
      act({ do: "send", id: id, state: state }, function(got) { sending = false; if (!got.failed && now === id) onward(id) })
    })
  }
  function done() { var id = now || (stack.picked() || {}).id; if (id) finish(id) }
  function finish(id) {
    var r = id === now ? reader() : null
    var close = function() { act({ do: "done", id: id }, function() { tell("Done: " + ((known[id] || {}).title || "that page"), true); undo = id; if (now === id) onward(id) }) }
    r ? r.pull(close) : close()
  }
  property int undo: 0
  function bringBack() { if (undo) { var id = undo; undo = 0; act({ do: "back", id: id }, function() { show(id) }) } }
  function fresh() { var r = reader(); if (r) r.pull(function() { r.load() }) }

  function ago(t) {
    var s = model.now - t
    return s < 90 ? "just now" : s < 5400 ? Math.round(s / 60) + " min ago" : s < 129600 ? Math.round(s / 3600) + " h ago" : Math.round(s / 86400) + " days ago"
  }
  function notes(n) { return n + (n === 1 ? " note" : " notes") }
  function about(p) {
    return [p.agent, p.project, ago(p.status === "sent" ? p.sent : p.status === "done" ? p.done : p.changed), p.notes ? notes(p.notes) : ""].filter(Boolean).join("  ·  ")
  }

  // ---- what just happened ----
  property string said: ""
  property bool good: true
  function tell(text, ok) { said = text; good = ok !== false; quiet.interval = good ? 5000 : 12000; quiet.restart() }
  Timer { id: quiet; onTriggered: root.said = "" }

  // ---- keys that work over any page ----
  Shortcut { sequences: ["Ctrl+D"]; onActivated: root.done() }
  Shortcut { sequences: ["Ctrl+Z"]; enabled: root.undo > 0 && root.said !== ""; onActivated: root.bringBack() }
  Shortcut { sequences: ["Ctrl+K", "Ctrl+Space"]; onActivated: root.now ? root.toStack() : root.backToPage() }
  Shortcut { sequences: ["Ctrl+Tab", "Alt+Right", "Ctrl+PgDown"]; onActivated: root.step(1) }
  Shortcut { sequences: ["Ctrl+Shift+Tab", "Alt+Left", "Ctrl+PgUp"]; onActivated: root.step(-1) }
  Shortcut { sequences: ["Ctrl+Shift+Return"]; onActivated: root.send() }
  Shortcut { sequences: ["Ctrl+R", "F5"]; onActivated: root.fresh() }
  Shortcut { sequences: ["Ctrl+F"]; enabled: root.now > 0; onActivated: { root.searching = true; field.forceActiveFocus(); field.selectAll() } }
  Shortcut { sequences: ["Ctrl+=", "Ctrl++"]; onActivated: root.zoom = Math.min(3, Math.round(root.zoom * 10 + 1) / 10) }
  Shortcut { sequences: ["Ctrl+-"]; onActivated: root.zoom = Math.max(0.5, Math.round(root.zoom * 10 - 1) / 10) }
  Shortcut { sequences: ["Ctrl+0"]; onActivated: root.zoom = 1 }
  Shortcut { sequences: ["Ctrl+Shift+C"]; enabled: root.now > 0; onActivated: root.act({ do: "copy", id: root.now }) }
  Shortcut { sequences: ["Ctrl+B"]; enabled: root.now > 0; onActivated: root.act({ do: "browser", id: root.now }) }
  Shortcut { sequences: ["F11"]; onActivated: root.bare = !root.bare }
  Shortcut { sequences: ["Ctrl+Q"]; onActivated: root.close() }
  property bool bare: false
  readonly property bool chrome: !bare && !(reader() && reader().full)
  visibility: reader() && reader().full ? Window.FullScreen : Window.AutomaticVisibility

  // Notes typed a moment ago go into the file before the window goes.
  property bool leaving: false
  onClosing: function(e) {
    var r = reader()
    if (leaving || !r || !r.given) return
    e.accepted = false
    leaving = true
    late.start()
    r.pull(function() { root.close() })
  }
  Timer { id: late; interval: 2500; onTriggered: root.close() }

  // ---- the ground: the wallpaper, out of focus, under the theme's own colour ----
  Item {
    anchors.fill: parent
    Image {
      id: paper
      anchors.fill: parent; visible: false
      source: root.c.ground || ""
      sourceSize.width: 320; fillMode: Image.PreserveAspectCrop; asynchronous: true
    }
    MultiEffect { anchors.fill: parent; source: paper; visible: paper.status === Image.Ready; blurEnabled: true; blur: 1; blurMax: 64; autoPaddingEnabled: false }
    Rectangle {
      anchors.fill: parent
      gradient: Gradient {
        GradientStop { position: 0; color: Qt.alpha(root.c.background, 0.62) }
        GradientStop { position: 0.7; color: Qt.alpha(root.c.background, 0.86) }
        GradientStop { position: 1; color: Qt.alpha(root.c.background, 0.92) }
      }
    }
  }

  // ---- what needs you: a belt across a tall window, a list down the side of a wide one ----
  Item {
    id: belt
    readonly property bool shown: root.chrome && root.now > 0
    width: !shown ? 0 : root.wide ? 292 : parent.width
    height: !shown ? 0 : root.wide ? parent.height - foot.height : 70
    visible: shown
    Rectangle { x: root.wide ? parent.width - 1 : 0; y: root.wide ? 0 : parent.height - 1; width: root.wide ? 1 : parent.width; height: root.wide ? parent.height : 1; color: root.line }
    Press {
      id: all
      x: 12; y: root.wide ? 14 : 10
      width: root.wide ? belt.width - 24 : implicitWidth; height: root.wide ? 40 : 50
      desk: root; text: "All pages"; key: "Esc"
      onPressed: root.toStack()
    }
    ListView {
      id: cards
      anchors { left: root.wide ? parent.left : all.right; right: parent.right; top: root.wide ? all.bottom : parent.top; bottom: parent.bottom
        leftMargin: root.wide ? 12 : 8; rightMargin: root.wide ? 12 : 0; topMargin: 10; bottomMargin: root.wide ? 0 : 10 }
      orientation: root.wide ? ListView.Vertical : ListView.Horizontal
      spacing: 8; clip: true
      model: root.model.stack
      currentIndex: root.model.stack.findIndex(function(p) { return p.id === root.now })
      highlightMoveDuration: 160
      WheelHandler { enabled: !root.wide; orientation: Qt.Vertical; onWheel: function(e) { cards.contentX = Math.max(0, Math.min(Math.max(0, cards.contentWidth - cards.width), cards.contentX - e.angleDelta.y)) } }
      delegate: Tile { desk: root; tall: root.wide; width: root.wide ? cards.width : 224 }
    }
  }

  // ---- the pages ----
  Item {
    anchors { top: root.wide ? parent.top : belt.bottom; bottom: foot.top; left: root.wide ? belt.right : parent.left; right: parent.right }
    visible: root.now > 0
    Repeater {
      id: pages
      model: Loaded { id: liveModel }
      Reader {
        required property int key
        pageId: key
        desk: root
        anchors.fill: parent
        current: root.now === key
        onAsked: function(what, more) {
          if (!current) return
          if (what === "send") root.send()
          else if (what === "escape") root.bare ? root.bare = false : root.toStack()
          else if (what === "pull") pull()
          else if (what === "link") root.act({ do: "link", url: more.url })
        }
      }
    }
    WheelHandler { acceptedModifiers: Qt.ControlModifier; onWheel: function(e) { root.zoom = Math.max(0.5, Math.min(3, Math.round(root.zoom * 10 + (e.angleDelta.y > 0 ? 1 : -1)) / 10)) } }

    // The agent rebuilt the page while it was open.
    Rectangle {
      visible: root.model.changed.indexOf(root.now) >= 0
      anchors { top: parent.top; topMargin: 14; horizontalCenter: parent.horizontalCenter }
      width: newer.implicitWidth + 36; height: 38; radius: 19; color: root.c.accent
      Text { id: newer; anchors.centerIn: parent; text: "This page was rewritten · show the new one"; color: root.c.background; font { family: root.plain; pixelSize: 14; bold: true } }
      HoverHandler { cursorShape: Qt.PointingHandCursor }
      TapHandler { onTapped: root.fresh() }
    }
    Rectangle {
      id: finder
      visible: root.searching
      anchors { top: parent.top; right: parent.right; margins: 14 }
      width: 320; height: 44; radius: 10; color: root.lift; border { width: 1; color: root.c.accent }
      TextField {
        id: field
        anchors { fill: parent; margins: 4 }
        color: root.c.foreground; font { family: root.plain; pixelSize: 15 } placeholderText: "Find on this page"; placeholderTextColor: root.soft
        background: null
        onTextChanged: if (root.reader()) root.reader().find(text, false)
        Keys.onPressed: function(e) {
          if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) { root.reader().find(text, !!(e.modifiers & Qt.ShiftModifier)); e.accepted = true }
          else if (e.key === Qt.Key_Escape) { root.searching = false; root.reader().find("", false); root.reader().take(); e.accepted = true }
        }
      }
    }
  }
  property bool searching: false
  onLiveChanged: liveModel.sync(live)

  Stack { id: stack; desk: root; anchors { top: parent.top; bottom: foot.top; left: parent.left; right: parent.right } visible: root.now === 0; onVisibleChanged: if (visible) take() }

  // ---- the foot: what the keys do now ----
  Item {
    id: foot
    anchors.bottom: parent.bottom
    width: parent.width; height: root.chrome || root.said ? 60 : 0
    visible: height > 0
    Rectangle { width: parent.width; height: 1; color: root.line }
    Rectangle { visible: root.said !== ""; y: 12; x: 16; width: 3; height: 36; radius: 2; color: root.good ? root.c.green : root.c.red }
    Text {
      anchors { left: parent.left; right: buttons.left; leftMargin: root.said ? 30 : 20; rightMargin: 16; verticalCenter: parent.verticalCenter }
      textFormat: Text.PlainText; elide: Text.ElideRight; maximumLineCount: 2; wrapMode: Text.Wrap
      lineHeight: 1.15
      font { family: root.plain; pixelSize: 15 }
      color: root.said || root.now && root.page && root.page.ask ? root.c.foreground : root.soft
      text: root.sending ? "Sending…" : root.said ? root.said : !root.now ? "" : root.page && root.page.ask ? root.page.ask : root.page ? root.about(root.page) : ""
    }
    Row {
      id: buttons
      anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter }
      spacing: 8
      Press { desk: root; visible: root.undo > 0 && root.said !== ""; text: "Undo"; key: "Ctrl Z"; onPressed: root.bringBack() }
      Press { desk: root; visible: !root.now; enabled: !!stack.list.count; text: "Open"; key: "⏎"; onPressed: { var p = stack.picked(); if (p) root.show(p.id) } }
      Press { desk: root; enabled: root.now > 0 || !!stack.list.count; text: "Done"; key: "Ctrl D"; onPressed: root.done() }
      Press {
        desk: root; visible: root.now > 0
        strong: enabled; enabled: !!root.page && root.page.unsent > 0 && !root.sending
        text: enabled ? "Send " + root.notes(root.page.unsent) + (root.page.agent ? " to " + root.page.agent : "") : "No new notes"
        key: "⏎"; onPressed: root.send()
      }
    }
  }
}
