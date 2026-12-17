import QtQuick
import QtQuick.Controls
import QtQuick.Window
import QtCore
import QtWebEngine

// One screen, after the Do Everything Strap: the piles, a belt of cards, and the
// open card running into the page itself.
Window {
  id: win
  visible: true
  width: 1080; height: 1500
  minimumWidth: 420; minimumHeight: 320
  title: "Artifactory"
  readonly property var main: win     // what the parts are given: inside them "win" is their own
  color: bg

  readonly property string address: Qt.application.arguments[Qt.application.arguments.length - 2]
  readonly property string home: Qt.application.arguments[Qt.application.arguments.length - 1]
  property var model: ({ v: 0, piles: { new: [], sent: [], done: [] }, counts: { new: 0, sent: 0, done: 0 }, changed: [], wanted: null, now: 0,
    theme: { background: "#14161c", foreground: "#cdd1d8", muted: "#8a8f99", accent: "#dcb468", red: "#d9636c" } })

  // ---- the Strap's colours, from the theme you are wearing ----
  readonly property color bg: model.theme.background
  readonly property color ink: model.theme.foreground
  // The theme's grey, lifted towards the ink until small words in it can be read.
  readonly property color dim: {
    var c = Qt.color(model.theme.muted || model.theme.foreground), t = 0
    while (contrast(mix(c, ink, t), paneFill) < 4.8 && t < 1) t += 0.08
    return mix(c, ink, t)
  }
  function light(c) { var f = function(v) { return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4) }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b) }
  function contrast(a, b) { var x = light(a), y = light(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05) }
  readonly property color hot: model.theme.accent
  readonly property color bad: model.theme.red
  readonly property string family: "monospace"
  function tint(c, a) { return Qt.rgba(c.r, c.g, c.b, a) }
  function mix(a, b, t) { return Qt.rgba(a.r + (b.r - a.r) * t, a.g + (b.g - a.g) * t, a.b + (b.b - a.b) * t, 1) }
  readonly property color bandFill: mix(bg, ink, 0.05)
  readonly property color cardFill: mix(bg, Qt.color("black"), model.theme.mode === "light" ? 0.04 : 0.22)
  readonly property color paneFill: mix(bg, ink, 0.09)
  readonly property color trayFill: mix(bg, Qt.color("black"), model.theme.mode === "light" ? 0.05 : 0.18)
  readonly property color rowFill: mix(bg, ink, 0.06)
  readonly property color line: tint(ink, 0.13)
  readonly property color phosphor: hot.hsvHue < 0 ? hot : Qt.hsva(hot.hsvHue, Math.min(1, hot.hsvSaturation * 1.8), 1, 1)
  readonly property color phosphorFaint: tint(phosphor, 0.42)
  readonly property int glowRoom: 26

  property alias zoom: kept.zoom
  readonly property bool folded: kept.belt === "folded" || kept.belt === "" && height < 900
  Settings { id: kept; location: "file://" + win.home + "/window.ini"; property real zoom: 1.0; property string belt: "" }
  WebEngineProfilePrototype {
    id: storage
    storageName: "pages"
    persistentStoragePath: win.home + "/browser"
    cachePath: win.home + "/browser/cache"
    httpCacheMaximumSize: 100 * 1048576
  }
  property WebEngineProfile profile: null  // made once the window is: the engine crashes on an empty one
  Connections { target: win.profile; function onDownloadRequested(d) { d.accept(); win.tell("Saving " + d.downloadFileName + " to Downloads", true) } }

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
      var wanted = r.wanted && (!model.wanted || r.wanted[0] !== model.wanted[0]) ? r.wanted[1] : 0, first = model.v === 0
      model = r
      if (wanted) { finding = helping = false; show(wanted, true) }
      else if (first && cards.length) show(cards[0].id)
      Qt.callLater(watch)
    })
  }
  Timer { id: again; interval: 500; onTriggered: win.watch() }
  function act(a, then) {
    request("POST", "act", a, function(r) {
      r = r || { failed: true, said: "Artifactory stopped answering", good: false }
      if (r.said) tell(r.said, r.good)
      if (r.show) show(r.show, true)
      if (then) then(r)
    })
  }
  Component.onCompleted: { profile = storage.instance(); keys.forceActiveFocus(); watch() }

  // ---- which pile, which project, which card ----
  property string pile: "new"
  property string project: ""
  readonly property var projects: {
    var n = {}, out = []
    model.piles[pile].forEach(function(p) { if (!n[p.project]) out.push(p.project); n[p.project] = (n[p.project] || 0) + 1 })
    return out.length < 2 ? [] : out.map(function(p) { return { name: p, n: n[p] } })
  }
  readonly property var cards: model.piles[pile].filter(function(p) { return !project || p.project === project })
  property int now: 0
  property var live: []                // pages kept loaded
  readonly property int index: cards.findIndex(function(p) { return p.id === now })
  readonly property var page: {
    for (var k of ["new", "sent", "done"]) for (var p of model.piles[k]) if (p.id === now) return p
    return null
  }
  readonly property var reader: { pages.count; now; for (var i = 0; i < pages.count; i++) { var it = pages.itemAt(i); if (it && it.pageId === now) return it } return null }
  property bool finding: false
  property bool helping: false
  property bool searching: false
  property bool sending: false
  readonly property string at: reader && reader.focused ? "page" : "belt"

  function pileOf(id) { for (var k of ["new", "sent", "done"]) if (model.piles[k].some(function(p) { return p.id === id })) return k; return pile }
  // `into` puts the keyboard in the page; without it the light stays on the belt.
  function show(id, into) {
    if (live.indexOf(id) < 0) live = [id].concat(live).slice(0, 5)
    var k = pileOf(id)
    if (k !== pile) { pile = k; project = "" }
    if (project && !cards.some(function(p) { return p.id === id })) project = ""
    now = id
    searching = false
    if (into) goIn(); else keys.forceActiveFocus()
  }
  function goIn() { if (reader) reader.take() }
  function goUp() { searching = false; keys.forceActiveFocus() }
  function step(by, into) { var s = cards; if (s.length) show(s[Math.max(0, Math.min(s.length - 1, index + by))].id, into) }
  function pick(k) { pile = k; project = ""; if (cards.length) show(cards[0].id); else { now = 0; keys.forceActiveFocus() } }
  // Answered or done: on to the next one that needs you, the keyboard where it was.
  function onward(from, into) {
    var i = cards.findIndex(function(p) { return p.id === from }), rest = cards.filter(function(p) { return p.id !== from })
    if (rest.length) show(rest[Math.min(Math.max(i, 0), rest.length - 1)].id, into)
    else if (project) { project = ""; onward(from, into) }
    else { now = 0; keys.forceActiveFocus() }
  }

  // ---- what you do with one ----
  function send() {
    var r = reader, id = now, into = at === "page"
    if (!r || sending) return
    sending = true
    r.snapshot(function(state) {
      act({ do: "send", id: id, state: state }, function(got) { sending = false; if (!got.failed && now === id && pile === "new") onward(id, into) })
    })
  }
  property int undo: 0
  function done() {
    var id = now, into = at === "page"
    if (!id) return
    if (page && page.status === "done") return act({ do: "back", id: id }, function() { tell("Back on the pile that needs you", true) })
    var title = page ? page.title : "that page"
    var close = function() { act({ do: "done", id: id }, function() { tell("Done: " + title, true); undo = id; if (now === id) onward(id, into) }) }
    reader ? reader.pull(close) : close()
  }
  function bringBack() { if (undo) { var id = undo; undo = 0; act({ do: "back", id: id }, function() { said = ""; show(id, true) }) } }
  function fresh() { var r = reader; if (r) r.pull(function() { r.load() }) }

  function ago(t) {
    var s = model.now - t
    return s < 90 ? "now" : s < 5400 ? Math.round(s / 60) + " min" : s < 129600 ? Math.round(s / 3600) + " h" : Math.round(s / 86400) + " days"
  }
  function age(p) { return ago(p.status === "sent" && p.sent ? p.sent : p.status === "done" && p.done ? p.done : p.changed) }
  function notes(n) { return n + (n === 1 ? " note" : " notes") }
  function about(p) { return [p.project, p.status === "new" ? "needs you" : p.status === "sent" ? "with " + (p.agent || "the agent") : "done", age(p), p.notes ? notes(p.notes) : ""].filter(Boolean).join(" · ") }

  property string said: ""
  property bool good: true
  function tell(text, ok) { said = text; good = ok !== false; quiet.interval = good ? 5000 : 12000; quiet.restart() }
  Timer { id: quiet; onTriggered: win.said = "" }

  // ---- keys over any page ----
  Shortcut { sequences: ["Ctrl+D"]; onActivated: win.done() }
  Shortcut { sequences: ["Ctrl+Z"]; enabled: win.undo > 0 && win.said !== ""; onActivated: win.bringBack() }
  Shortcut { sequences: ["Ctrl+K"]; onActivated: { win.helping = false; win.finding = !win.finding } }
  Shortcut { sequences: ["F1"]; onActivated: { win.finding = false; win.helping = !win.helping } }
  Shortcut { sequences: ["Ctrl+Tab", "Alt+Right", "Ctrl+PgDown"]; onActivated: win.step(1, true) }
  Shortcut { sequences: ["Ctrl+Shift+Tab", "Alt+Left", "Ctrl+PgUp"]; onActivated: win.step(-1, true) }
  Shortcut { sequences: ["Ctrl+R", "F5"]; onActivated: win.fresh() }
  Shortcut { sequences: ["Ctrl+F"]; enabled: win.now > 0; onActivated: { win.searching = true; field.forceActiveFocus(); field.selectAll() } }
  Shortcut { sequences: ["Ctrl+=", "Ctrl++"]; onActivated: win.zoom = Math.min(3, Math.round(win.zoom * 10 + 1) / 10) }
  Shortcut { sequences: ["Ctrl+-"]; onActivated: win.zoom = Math.max(0.5, Math.round(win.zoom * 10 - 1) / 10) }
  Shortcut { sequences: ["Ctrl+0"]; onActivated: win.zoom = 1 }
  Shortcut { sequences: ["Ctrl+Shift+C"]; enabled: win.now > 0; onActivated: win.act({ do: "copy", id: win.now }) }
  Shortcut { sequences: ["Ctrl+B"]; enabled: win.now > 0; onActivated: win.act({ do: "browser", id: win.now }) }
  Shortcut { sequences: ["F2"]; onActivated: kept.belt = win.folded ? "open" : "folded" }
  Shortcut { sequences: ["F11"]; onActivated: win.bare = !win.bare }
  Shortcut { sequences: ["Ctrl+Q"]; onActivated: win.close() }
  property bool bare: false
  readonly property bool film: !!reader && reader.full
  visibility: film ? Window.FullScreen : Window.AutomaticVisibility

  // Keys while the light is on the belt.
  Item {
    id: keys
    focus: true
    Keys.onPressed: function(e) {
      var k = e.key
      if (win.helping) { if (k === Qt.Key_Escape) win.helping = false; else if (k === Qt.Key_Down || k === Qt.Key_Up) help.scroll(k === Qt.Key_Down ? 60 : -60) }
      else if (e.modifiers & (Qt.ControlModifier | Qt.AltModifier)) return
      else if (k === Qt.Key_Right || k === Qt.Key_L) win.step(1)
      else if (k === Qt.Key_Left || k === Qt.Key_H) win.step(-1)
      else if (k === Qt.Key_Down || k === Qt.Key_J) win.goIn()
      else if (k === Qt.Key_Return || k === Qt.Key_Enter) { if (!e.isAutoRepeat) win.page && win.page.unsent ? win.send() : win.goIn() }
      else if (k === Qt.Key_Space) { if (!e.isAutoRepeat) win.done() }
      else if (k === Qt.Key_Tab || k === Qt.Key_Backtab) { var all = ["new", "sent", "done"]; win.pick(all[(all.indexOf(win.pile) + (k === Qt.Key_Tab ? 1 : 2)) % 3]) }
      else if (k === Qt.Key_Slash) win.finding = true
      else if (k >= Qt.Key_1 && k <= Qt.Key_9) { var p = win.cards[k - Qt.Key_1]; if (p) win.show(p.id) }
      else if (k === Qt.Key_Escape && win.bare) win.bare = false
      else return
      e.accepted = true
    }
  }
  onFindingChanged: if (!finding) keys.forceActiveFocus()
  onHelpingChanged: if (helping) keys.forceActiveFocus()

  // Notes typed a moment ago go into the file before the window goes.
  property bool leaving: false
  onClosing: function(e) {
    if (leaving || !reader || !reader.given) return
    e.accepted = false
    leaving = true
    late.start()
    reader.pull(function() { win.close() })
  }
  Timer { id: late; interval: 2500; onTriggered: win.close() }

  // ---- the band: what there is ----
  Rectangle {
    id: band
    width: parent.width
    visible: !win.bare && !win.film
    height: visible ? belt.y + belt.height : 0
    color: win.bandFill
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: win.line }

    Text { id: name; x: 16; y: 14; text: "ARTIFACTORY"; color: win.ink; font { family: win.family; pixelSize: 16; letterSpacing: 2.6; bold: true } }
    Text {
      anchors { left: name.right; leftMargin: 14; right: tools.left; rightMargin: 12; baseline: name.baseline }
      elide: Text.ElideRight; color: win.dim; font { family: win.family; pixelSize: 13 }
      text: [win.model.counts.new + (win.model.counts.new === 1 ? " needs you" : " need you"), win.model.counts.sent ? win.model.counts.sent + " with an agent" : ""].filter(Boolean).join(" · ")
    }
    Row {
      id: tools
      anchors { right: parent.right; rightMargin: 16 }
      y: 9; spacing: 8; z: 2
      Pill { win: main; visible: Math.abs(win.zoom - 1) > 0.01; label: Math.round(win.zoom * 100) + "% · reset"; onClicked: win.zoom = 1 }
      Pill { win: main; label: "/  find"; onClicked: win.finding = true }
    }
    ListView {
      id: chips
      x: 0; y: 48; z: 1
      width: parent.width; height: win.folded ? 0 : 30; visible: !win.folded
      leftMargin: 16; rightMargin: 16
      orientation: ListView.Horizontal; spacing: 6
      model: [{ pile: "new", name: "Needs you", n: win.model.counts.new }, { pile: "sent", name: "With the agent", n: win.model.counts.sent }, { pile: "done", name: "Done", n: win.model.counts.done }].concat(win.projects)
      delegate: Item {
        id: chip
        required property var modelData
        required property int index
        readonly property bool on: modelData.pile ? win.pile === modelData.pile : win.project === modelData.name
        width: box.width + (modelData.pile === "done" && win.projects.length ? 14 : 0); height: 30
        Rectangle {
          id: box
          width: words.implicitWidth + 24; height: 30; radius: 5
          color: chip.on ? win.paneFill : over.hovered ? win.rowFill : "transparent"
          border { width: 1; color: chip.on ? win.phosphorFaint : win.line }
          opacity: chip.on || over.hovered ? 1 : 0.7
          Row {
            id: words
            anchors.centerIn: parent
            spacing: 8
            Text { text: chip.modelData.name; textFormat: Text.PlainText; color: win.ink; font { family: win.family; pixelSize: 12; bold: chip.on } }
            Text { text: chip.modelData.n; color: chip.modelData.n ? win.hot : win.dim; font { family: win.family; pixelSize: 12 } }
          }
          HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
          TapHandler { onTapped: if (chip.modelData.pile) win.pick(chip.modelData.pile); else { win.project = chip.on ? "" : chip.modelData.name; if (win.index < 0 && win.cards.length) win.show(win.cards[0].id) } }
        }
      }
    }
    // Taller than its row by the reach of the glow, which would otherwise be cut off.
    ListView {
      id: belt
      y: (win.folded ? 48 : 88) - win.glowRoom
      width: parent.width; height: (win.cards.length ? win.folded ? 42 : 128 : 14) + win.glowRoom
      leftMargin: 16; rightMargin: 16
      orientation: ListView.Horizontal; spacing: 8; clip: true
      model: win.cards
      currentIndex: win.index
      highlightMoveDuration: 160; preferredHighlightBegin: 40; preferredHighlightEnd: width - 40; highlightRangeMode: ListView.ApplyRange
      delegate: Card { win: main; height: belt.height }
      WheelHandler { orientation: Qt.Vertical; onWheel: function(e) { belt.contentX = Math.max(-16, Math.min(Math.max(-16, belt.contentWidth - belt.width + 16), belt.contentX - e.angleDelta.y)) } }
    }
  }

  // ---- the open card: what it asks of you, and the way out ----
  Rectangle {
    id: head
    anchors.top: band.bottom
    width: parent.width; height: band.visible && win.page ? Math.max(48, ask.implicitHeight + 22) : 0
    visible: height > 0
    color: win.paneFill
    Text { id: word; visible: !!ask.text; anchors { left: parent.left; leftMargin: 18; verticalCenter: parent.verticalCenter } text: "FOR YOU"; color: win.hot; font { family: win.family; pixelSize: 11; letterSpacing: 1.4; bold: true } }
    Text {
      id: ask
      anchors { left: word.right; leftMargin: 16; right: way.left; rightMargin: 14; verticalCenter: parent.verticalCenter }
      text: win.page ? win.page.ask : ""; textFormat: Text.PlainText; color: win.ink
      wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight; font { family: win.family; pixelSize: 14 }
    }
    Text { visible: !ask.text && !!win.page; anchors { left: parent.left; leftMargin: 18; right: way.left; rightMargin: 14; verticalCenter: parent.verticalCenter } elide: Text.ElideMiddle; textFormat: Text.PlainText
      text: win.page ? win.page.path.replace(/^\/home\/[^\/]+/, "~") : ""; color: win.dim; font { family: win.family; pixelSize: 12 } }
    Row {
      id: way
      anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter }
      spacing: 8
      Pill { win: main; label: win.page && win.page.status === "done" ? "not done" : "done"; onClicked: win.done() }
      Pill {
        readonly property int n: win.page ? win.page.unsent : 0
        win: main; strong: n > 0; enabled: n > 0 && !win.sending
        label: win.sending ? "sending" : n ? "⏎  send " + win.notes(n) : "no new notes"
        onClicked: win.send()
      }
    }
  }

  Item {
    id: stage
    anchors { top: head.bottom; bottom: foot.top; left: parent.left; right: parent.right }
    Rectangle { anchors.fill: parent; color: win.paneFill }
    Repeater {
      id: pages
      model: Loaded { id: liveModel }
      Reader {
        required property int key
        pageId: key
        win: main
        anchors { fill: parent; leftMargin: win.film || win.bare ? 0 : 3 }
        current: win.now === key
        onAsked: function(what, more) {
          if (!current) return
          if (what === "send") win.send()
          else if (what === "escape") win.bare ? win.bare = false : win.goUp()
          else if (what === "pull") pull()
          else if (what === "link") win.act({ do: "link", url: more.url })
        }
      }
    }
    // The open card's own mark, down the side of its page.
    Rectangle { visible: win.now > 0 && !win.film && !win.bare; width: 3; height: parent.height; color: win.hot }
    Text {
      visible: !win.now
      anchors.centerIn: parent
      text: win.pile === "new" ? "Nothing needs you" : win.pile === "sent" ? "No agent has notes to answer" : "Nothing done yet"
      color: win.dim; font { family: win.family; pixelSize: 16 }
    }
    WheelHandler { acceptedModifiers: Qt.ControlModifier; onWheel: function(e) { win.zoom = Math.max(0.5, Math.min(3, Math.round(win.zoom * 10 + (e.angleDelta.y > 0 ? 1 : -1)) / 10)) } }

    Rectangle {
      visible: win.model.changed.indexOf(win.now) >= 0
      anchors { top: parent.top; topMargin: 12; horizontalCenter: parent.horizontalCenter }
      width: newer.implicitWidth + 32; height: 34; radius: 17; color: win.hot
      Text { id: newer; anchors.centerIn: parent; text: "The agent rewrote this page · show the new one"; color: win.bg; font { family: win.family; pixelSize: 13; bold: true } }
      HoverHandler { cursorShape: Qt.PointingHandCursor }
      TapHandler { onTapped: win.fresh() }
    }
    Rectangle {
      visible: win.searching
      anchors { top: parent.top; right: parent.right; margins: 12 }
      width: 300; height: 42; radius: 6; color: win.trayFill; border { width: 1; color: win.hot }
      TextField {
        id: field
        anchors { fill: parent; margins: 3 }
        color: win.ink; font { family: win.family; pixelSize: 14 }
        placeholderText: "Find on this page"; placeholderTextColor: win.dim; background: null
        onTextChanged: if (win.reader) win.reader.find(text, false)
        Keys.onPressed: function(e) {
          if (!win.reader) return
          if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) win.reader.find(text, !!(e.modifiers & Qt.ShiftModifier))
          else if (e.key === Qt.Key_Escape) { win.searching = false; win.reader.find("", false); win.goIn() }
          else return
          e.accepted = true
        }
      }
    }
  }
  onLiveChanged: liveModel.sync(live)

  // ---- the foot: what the keys do where the light is now, or what one just did ----
  Rectangle {
    id: foot
    anchors.bottom: parent.bottom
    width: parent.width; height: win.film || win.bare && !win.said ? 0 : 42
    visible: height > 0
    color: win.bg
    Text {
      anchors { left: parent.left; right: end.left; leftMargin: 18; rightMargin: 12; verticalCenter: parent.verticalCenter }
      elide: Text.ElideRight; textFormat: Text.PlainText; font { family: win.family; pixelSize: 12 }
      color: win.said ? (win.good ? win.hot : win.bad) : win.dim
      readonly property bool toSend: !!win.page && win.page.unsent > 0
      text: win.said || (!win.now ? "Tab  next pile   ·   /  find a page"
        : win.at === "page" ? (toSend ? "Enter  send   ·   " : "") + "Esc  belt   ·   Alt ←  →  page   ·   Ctrl D  done   ·   Ctrl F  find words"
        : "←  →  card   ·   " + (toSend ? "Enter  send   ·   ↓  read" : "Enter  read") + "   ·   Space  " + (win.page && win.page.status === "done" ? "not done" : "done") + "   ·   Tab  next pile")
    }
    Row {
      id: end
      anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter }
      spacing: 8
      Pill { win: main; visible: win.undo > 0 && win.said !== ""; label: "Ctrl Z  undo"; onClicked: win.bringBack() }
      Pill { win: main; label: "F1  all keys"; onClicked: win.helping = true }
    }
  }

  Find { win: main; visible: win.finding; anchors.fill: parent }
  Help { id: help; win: main; visible: win.helping; anchors.fill: parent }
}
