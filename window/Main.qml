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
  title: "Hotiron"
  readonly property var main: win     // what the parts are given: inside them "win" is their own
  color: bg
  // A window the graphics card turns down (its memory full, say) never shows, yet its program would live on and take
  // every page handed to it. It ends instead, so the program behind it can say why and the next open starts afresh.
  onSceneGraphError: function(error, message) { console.error("hotiron: the window cannot draw: " + message); Qt.exit(3) }

  // The strike's own letters, loaded here, before there is a page engine. The engine reads the list of fonts from threads of
  // its own, and a font added to the list while one of them reads it ends the program (2026-12-22). No other file loads one.
  FontLoader { id: letters; source: "fonts/NotoSans-Black-latin.woff2" }
  readonly property string black: letters.font.family

  property string address: Qt.application.arguments[Qt.application.arguments.length - 2]  // a ticket at first, good for one use
  readonly property string home: Qt.application.arguments[Qt.application.arguments.length - 1]
  property var model: ({ v: 0, piles: { new: [], sent: [], later: [], done: [] }, counts: { new: 0, sent: 0, later: 0, done: 0 }, changed: [], wanted: null, now: 0,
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
  readonly property color cardFill: mix(bg, Qt.color("black"), model.theme.mode === "light" ? 0.04 : 0.22)
  readonly property color paneFill: mix(bg, ink, 0.09)
  readonly property color trayFill: mix(bg, Qt.color("black"), model.theme.mode === "light" ? 0.05 : 0.18)
  readonly property color rowFill: mix(bg, ink, 0.06)
  readonly property color line: tint(ink, 0.13)
  readonly property color phosphor: hot.hsvHue < 0 ? hot : Qt.hsva(hot.hsvHue, Math.min(1, hot.hsvSaturation * 1.8), 1, 1)
  readonly property color phosphorFaint: tint(phosphor, 0.42)
  readonly property int glowRoom: 26

  property alias zoom: kept.zoom
  property alias ui: kept.ui           // how big the frame is drawn, round the page
  readonly property int rim: bare || film ? 0 : 12  // the room the frame takes round the page
  // A page is hottest when it has just come from its agent, and cools while it waits: half gone after two hours.
  function heat(p) { return p.status === "new" ? Math.pow(0.5, Math.max(0, model.now - p.changed) / 7200) : 0 }
  function hotness(h) {
    var white = model.theme.mode === "light" ? mix(phosphor, ink, 0.6) : Qt.color("#fff3d6"), coal = mix(cardFill, Qt.hsva(0.03, 0.8, 0.55, 1), 0.55)
    return h > 0.6 ? mix(phosphor, white, (h - 0.6) * 1.9) : h > 0.25 ? mix(Qt.hsva(0.045, 0.9, 0.85, 1), phosphor, (h - 0.25) / 0.35) : mix(coal, Qt.hsva(0.045, 0.9, 0.85, 1), h / 0.25)
  }
  // The colour a page goes by: its card's edge, and the line round it when it is open. That line never goes as dark as the coldest cards.
  function colourOf(p, open) { return p.status === "new" ? hotness(open ? Math.max(0.25, heat(p)) : heat(p)) : open ? mix(bg, hot, 0.45) : mix(bg, ink, 0.2) }
  readonly property bool wide: roomW > roomH * 1.15 && roomW >= 1000   // then the stack is a spine down the left
  readonly property real spine: !wide || bare || film ? 0 : spineAt(kept.spine)  // how wide the cards stand, under the band
  function spineAt(x) { return Math.max(260, Math.min(roomW * 0.45, x)) }
  readonly property bool folded: kept.belt === "folded" || kept.belt === "" && !wide && roomH < 900
  Settings { id: kept; location: "file://" + win.home + "/window.ini"; property real zoom: 1.0; property real ui: 1.0; property string belt: ""; property real spine: 366; property int strike: 5000 }
  // How long the strike plays after a send an agent took, in milliseconds: none, a quick drop of the anvil, or a few seconds.
  property alias strike: kept.strike
  readonly property var strikes: [{ ms: 0, name: "off" }, { ms: 700, name: "quick" }, { ms: 2000, name: "2 s" }, { ms: 3000, name: "3 s" }, { ms: 5000, name: "5 s" }]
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
      if (r.same) return Qt.callLater(watch)
      // The graphics card lost the page's drawing context and the page sits blank. Hotiron opens the window again
      // without the card, on the same page; this one closes the way Ctrl+Q does, so a note being typed is written down.
      if (r.leave) { win.lost = true; return win.close() }
      if (agentCarry.dragging) return again.start()  // the list holds still under the agent being carried
      var wanted = r.wanted && (!model.wanted || r.wanted[0] !== model.wanted[0]) ? r.wanted[1] : 0, first = model.v === 0
      if (r.late && (!model.late || r.late.id !== model.late.id)) tell(r.late.said, false)
      model = r
      if (stray && stray === now && page) { pile = pileOf(now); project = ""; stray = 0 }
      var come = function() { finding = helping = false; show(wanted, true) }
      if (wanted && (r.wanted[2] || !reader)) come()
      else if (wanted) reader.guest("writing()", function(busy) { busy ? tell("Your note is as you left it. Newer pages are waiting on the cards", true) : come() })
      else if (first && cards.length) show(cards[0].id, true)
      Qt.callLater(watch)
    })
  }
  Timer { id: again; interval: 500; onTriggered: win.watch() }
  function act(a, then) {
    request("POST", "act", a, function(r) {
      r = r || { failed: true, said: "Hotiron stopped answering", good: false }
      if (r.said) tell(r.said, r.good)
      if (r.show) show(r.show, true)
      if (then) then(r)
    })
  }
  Component.onCompleted: {
    // The window's parts go into one item, parts, so the strike can draw them into its glass without drawing itself.
    var kids = []; for (var i = 0; i < contentItem.children.length; i++) kids.push(contentItem.children[i])
    kids.forEach(function(c) { if (c !== parts && c !== forge) c.parent = parts })
    profile = storage.instance(); keys.forceActiveFocus()
    request("GET", "hello", null, function(r) { if (!r || !r.address) Qt.exit(4); else { address = r.address; watch() } })  // no address: nothing here could work, so the next open starts afresh
  }
  // The window standing still is written down, with what the machine was doing.
  Timer {
    property real due: 0
    interval: 500; repeat: true; running: win.active
    onRunningChanged: due = 0
    onTriggered: { var now = Date.now(); if (due && now - due > 900) win.act({ do: "slow", id: win.now, ms: now - due }); due = now + interval }
  }

  // ---- which pile, which project, which card ----
  readonly property var names: ["new", "later", "sent", "done"]  // the order of the chips, which Tab walks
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
    for (var k of names) for (var p of model.piles[k]) if (p.id === now) return p
    return null
  }
  readonly property var reader: { pages.count; now; for (var i = 0; i < pages.count; i++) { var it = pages.itemAt(i); if (it && it.pageId === now) return it } return null }
  property bool finding: false
  property bool helping: false
  property bool setting: false        // the settings book is open
  property bool searching: false
  property int sending: 0             // the page whose notes are on their way
  Timer { running: win.sending > 0; interval: 90000; onTriggered: { win.sending = 0; win.tell("No word on whether your notes went. Look at the agent before you send them again", false) } }
  readonly property string at: reader && reader.focused ? "page" : "belt"

  function pileOf(id) { for (var k of names) if (model.piles[k].some(function(p) { return p.id === id })) return k; return pile }
  // `into` puts the keyboard in the page; without it the light stays on the belt.
  function show(id, into) {
    // Kept loaded: the last five shown, newest first, so the page you just left (and its note) is never the one let go.
    // The page being sent stays until it is gone, however many are opened meanwhile.
    var others = live.filter(function(p) { return p !== id })
    var keep = others.filter(function(p, i) { return i < 4 || p === sending })
    others.forEach(function(old) { if (keep.indexOf(old) < 0) act({ do: "shut", id: old }) })
    live = [id].concat(keep)
    if (id !== trail[spot]) { trail = trail.slice(0, spot + 1).concat(id).slice(-60); spot = trail.length - 1 }
    sent.out(); if (zoom1.up) zoom1.drop(); paper.out()
    var k = pileOf(id); stray = known(id) ? 0 : id
    if (k !== pile) { pile = k; project = "" }
    if (project && !cards.some(function(p) { return p.id === id })) project = ""
    now = id
    searching = false
    if (into) goIn(); else keys.forceActiveFocus()
  }
  // The pages you were on, in order. A page that is done or sent is still there to go back to.
  property var trail: []
  property int spot: -1
  property int stray: 0               // shown before the desk had sent its card: a page done long ago, which no pile listed
  function travel(by) {
    if (by < 0 && paper.up) return paper.shut()   // back from a PDF is the page it was opened from
    var to = !now && by < 0 ? spot : spot + by  // nothing open: back is the one you just closed
    while (to >= 0 && to < trail.length && !known(trail[to])) to += by
    if (to < 0 || to >= trail.length) return tell(by < 0 ? "That is the first page you opened" : "That is the last page you opened", true)
    spot = to; show(trail[to], true)
  }
  function known(id) { return names.some(function(k) { return model.piles[k].some(function(p) { return p.id === id }) }) }
  function goIn() { if (paper.up) paper.take(); else if (reader) reader.take() }
  function stay() { sent.out(); goIn() }
  function goUp() { searching = false; keys.forceActiveFocus() }
  function step(by, into) { var s = cards; if (s.length) show(s[Math.max(0, Math.min(s.length - 1, index + by))].id, into) }
  function pick(k) { pile = k; project = ""; if (cards.length) show(cards[0].id); else { now = 0; keys.forceActiveFocus() } }
  // Answered or done: on to the next one that needs you, the keyboard where it was.
  function onward(from, into) {
    var i = cards.findIndex(function(p) { return p.id === from })
    if (i < 0) i = wasAt
    var rest = cards.filter(function(p) { return p.id !== from })
    if (rest.length) show(rest[Math.min(Math.max(i, 0), rest.length - 1)].id, into)
    else if (project) { project = ""; onward(from, into) }
    else { now = 0; keys.forceActiveFocus() }
  }

  // ---- what you do with one ----
  function send() {
    var r = reader, id = now, into = at === "page", shown = route   // what the button said, at the press
    if (!r) return
    if (sending) return tell("Your last notes are still on their way, so nothing was sent again. This window says when an agent has them", true)
    if (hands.hearing) return tell("You are still saying a note. Thumb up ends it, then send", false)
    sending = id; overdue = false
    wasAt = Math.max(0, index)
    var title = page ? page.title : ""
    // The strike starts on the key when there is something to send: notes not yet sent, or one still being written.
    // The answer to the send decides the blows. A send that could not go calls it off, and the window says why.
    var anvil = function() { if (anvils && sending === id && !win.striking) forge.item.begin() }
    if (page && page.unsent > 0) anvil(); else r.guest("writing()", function(busy) { if (busy) anvil() })
    r.finish(function(whole) { if (!whole) { sending = 0; callOff(); return tell("The picture in your note isn't in yet, so nothing was sent", false) } r.snapshot(function(state) {
      act({ do: "send", id: id, state: state, shown: shown.to || shown.how, session: shown.session }, function(got) {
        if (sending === id) sending = 0
        if (got.failed) return callOff()
        if (now !== id) { if (win.striking) forge.item.answer(null); if (overdue) tell(sent.said(got), got.good); return }
        got.title = title; got.page = id; sentInto = into
        if (got.unlabelled) tell("Sent, but " + got.unlabelled, false)
        // The 3D strike, where it is installed, decides the blows from the answer. Without it, the card: taken, the page
        // is in flight, and the next one that needs you comes up after the card's strike, or at once.
        // Notes the window did not know were there, taken all the same, strike now; so do ones whose answer came late.
        var play = function() {
          if (got.state === "ask") { callOff(); sent.light(got); keys.forceActiveFocus(); return }
          if (anvils && !win.striking && forge.item.went(got)) forge.item.begin()
          if (win.striking) forge.item.answer(got)
          else if (got.good && strike <= 0) { if (!got.unlabelled) tell(sent.said(got), true); closeSent() }
          else { sent.light(got); keys.forceActiveFocus() }
        }
        // The window was given back before this answer came. Whoever is writing another note by now is told, and left to it.
        if (overdue) r.guest("writing()", function(busy) { busy ? tell(sent.said(got), got.good) : play() }); else play()
      })
    }) })
  }
  property bool overdue: false        // the strike gave the window back before the send was answered
  function callOff() { if (striking) forge.item.cancel() }
  property int wasAt: 0
  property bool sentInto: false
  // Their yes to going somewhere the button didn't say: the card's own send, to the place the card named.
  function sendOn() {
    var n = sent.news
    if (!n || n.state !== "ask" || sending) return
    sending = n.page; sent.out(); tell("Starting it with your notes", true)
    act({ do: "send on", id: n.page, send: n.send, to: n.to }, function(got) {
      sending = 0
      if (got.failed) return
      got.title = n.title; got.page = n.page
      if (got.unlabelled) tell("Sent, but " + got.unlabelled, false)
      if (now !== n.page) return tell(sent.said(got), got.good)
      sent.light(got); keys.forceActiveFocus()
    })
  }
  function closeSent() { sent.out(); moveOn(sentInto) }
  function moveOn(into) {
    var id = now
    if (pile !== "new") { pile = "new"; project = ""; wasAt = 0 }  // sent from another pile: the next is still the one that needs you most
    onward(id, into)
  }
  function askToLeave(what) { if (sent.visible || striking) return; leave.ask(what); keys.forceActiveFocus() }
  function goToAgent() { var id = now; act({ do: "go", id: id, opened: !!(sent.news && sent.news.how) }, function() {}); closeSent() }
  // ---- a picture, a film or a sound, out of its page ----
  function query(a, then) { request("POST", "act", a, function(r) { then(r || {}) }) }
  // What a press of send will do for the open page: into its agent's prompt, wake it, open its own conversation again,
  // or a new agent. Asked when a page opens and every few seconds while it is open, so the button says it first.
  property var route: ({ how: "send" })
  function askRoute() { var id = now; if (!id) return; query({ do: "route", id: id }, function(r) { if (now === id) route = r.how ? r : { how: "send" } }) }
  onNowChanged: { leave.out(); route = { how: "send" }; askRoute() }
  Timer { running: win.now > 0 && win.visible; interval: 5000; repeat: true; onTriggered: win.askRoute() }
  property var zoomed: null           // the page a picture has grown out of
  function grow(from, spot, file) { zoomed = from; zoom1.open(spot, file) }
  function lift() { if (zoomed) zoomed.guest("lift()") }
  function whereNow(then) {
    var r = zoomed
    if (!r || !r.current) return then(null)
    r.guest("back()", function(s) { var b = null; try { b = JSON.parse(s) } catch (e) {} if (!b) return then(null)
      var z = r.engine.zoomFactor, p = r.engine.mapToItem(room, b.x * z, b.y * z); then({ x: p.x, y: p.y, w: b.w * z, h: b.h * z, seen: b.seen }) })
  }
  // , and . from wherever the keys are: the page's pictures and films, one after another (web/guest.js, gallery).
  function gallery(by) { var r = zoomed || reader; if (r) r.guest("gallery(" + by + ")") }
  function counted(t) { zoom1.count(t) }
  function unzoomNow() { if (zoom1.up) zoom1.drop() }
  function unzoom() { zoom1.shut() }
  function landed() { if (zoomed) { zoomed.guest("unzoom()"); zoomed.take() } zoomed = null; whole = false }
  property bool whole: false          // the grown picture on the whole screen
  // What is carried is written down whole before the drag starts. On Wayland the other program is told what a drag holds
  // the moment it begins, and a binding made from the file's own fields told it "undefined" and no path, so a browser
  // took nothing. X reads it only at the drop, which is why the X tests never saw it (tests/test_wayland.py does).
  function carry(file, picture) {
    hand.mime = { "text/uri-list": file.uri + "\r\n", "text/plain": file.path || file.uri }
    hand.picture = picture ? picture : /\.(png|jpe?g|gif|webp|svg)$/i.test(file.uri) && !file.remote ? file.uri : ""
    hand.file = file; Qt.callLater(hand.go)
  }
  Item {
    id: hand
    property var file: null
    property var mime: ({})
    property string picture: ""
    // This returns when the person lets go, wherever that is.
    function go() { if (file && !Drag.active) Drag.active = true }
    Drag.dragType: Drag.Automatic
    Drag.supportedActions: Qt.CopyAction
    Drag.proposedAction: Qt.CopyAction
    Drag.mimeData: mime
    Drag.imageSource: picture
    Drag.imageSourceSize: Qt.size(180, 180)
    Drag.hotSpot: Qt.point(12, 12)
    Drag.onDragFinished: { hand.Drag.active = false; hand.file = null; hand.mime = {}; hand.picture = "" }
  }
  property int undo: 0
  // Too big for now: out of the line, onto a pile of its own, until you sit down with it.
  function pin() {
    var id = now, into = at === "page"
    if (!id) return
    if (page && page.status === "later") return act({ do: "back", id: id }, function() { tell("Back on the pile that needs you", true) })
    var title = page ? page.title : "that page"
    var put = function() { act({ do: "pin", id: id }, function() { tell("Pinned for your full attention: " + title, true); undo = id; if (now === id) onward(id, into) }) }
    reader ? reader.pull(put) : put()
  }
  function done() {
    var id = now, into = at === "page"
    if (!id) return
    if (page && page.status === "done") return act({ do: "back", id: id }, function() { tell("Back on the pile that needs you", true) })
    var title = page ? page.title : "that page"
    var close = function() { act({ do: "done", id: id }, function(r) { if (r.failed) return; if (!r.said) tell("Done: " + title, true); undo = id; if (now === id) onward(id, into) }) }
    reader ? reader.pull(close) : close()
  }
  function bringBack() { if (undo) { var id = undo; undo = 0; act({ do: "back", id: id }, function() { said = ""; show(id, true) }) } }
  function fresh() { var r = reader; if (r) r.pull(function() { r.load() }) }

  function ago(t) {
    var s = model.now - t
    return s < 90 ? "now" : s < 5400 ? Math.round(s / 60) + " min" : s < 129600 ? Math.round(s / 3600) + " h" : Math.round(s / 86400) + " days"
  }
  function age(p) { return ago(p.status === "sent" && p.sent ? p.sent : p.status === "done" && p.done ? p.done : p.changed) }
  // One tooltip for the window (Tip.qml). A key, a scroll of the cards or a click anywhere closes it.
  function tipShow(item, t) { tips.show(item, t) }
  function tipHide(item) { tips.hide(item) }
  function notes(n) { return n + (n === 1 ? " note" : " notes") }
  function about(p) { return [p.project, p.status === "new" ? (p.held ? "needs you, notes not delivered" : "needs you") : p.status === "sent" ? "in flight with " + (p.agent || "the agent") : p.status === "later" ? "pinned" : "done", age(p), p.notes ? notes(p.notes) : ""].filter(Boolean).join(" · ") }

  property string said: ""
  property bool good: true
  function tell(text, ok) { said = text; good = ok !== false; quiet.interval = good ? 5000 : 12000; quiet.restart() }
  Timer { id: quiet; onTriggered: win.said = "" }

  // ---- keys over any page ----
  Shortcut { sequences: ["Ctrl+D"]; onActivated: win.done() }
  Shortcut { sequences: ["Ctrl+Z"]; enabled: win.undo > 0 && win.said !== ""; onActivated: win.bringBack() }
  Shortcut { sequences: ["Ctrl+Shift+F", "Ctrl+K"]; onActivated: { win.helping = win.setting = false; win.finding = !win.finding } }
  Shortcut { sequences: ["F1"]; onActivated: { win.finding = win.setting = false; win.helping = !win.helping } }
  Shortcut { sequences: ["Ctrl+,"]; onActivated: { win.finding = win.helping = false; win.setting = !win.setting } }
  // The count of unsent notes trails the page's own save by a moment, so a send right after a note is never refused
  // on it: the desk waits for the file to hold what is on screen, and says itself when there is nothing new.
  Shortcut { sequences: ["Ctrl+Shift+Return", "Ctrl+Shift+Enter"]; enabled: !sent.visible && !leave.visible && !win.striking; onActivated: win.page && win.reader ? win.send() : win.tell("No new notes to send", true) }
  Shortcut { sequences: ["Alt+Left"]; onActivated: win.travel(-1) }
  Shortcut { sequences: ["Alt+Right"]; onActivated: win.travel(1) }
  Shortcut { sequences: ["Ctrl+P"]; enabled: win.now > 0; onActivated: win.pin() }
  Shortcut { sequences: ["Ctrl+G"]; enabled: win.now > 0; onActivated: win.act({ do: "go", id: win.now }) }
  Shortcut { sequences: ["Ctrl+Tab", "Ctrl+PgDown"]; onActivated: win.step(1, true) }
  Shortcut { sequences: ["Ctrl+Shift+Tab", "Ctrl+PgUp"]; onActivated: win.step(-1, true) }
  Shortcut { sequences: ["Ctrl+R", "F5"]; onActivated: win.fresh() }
  Shortcut { sequences: ["Ctrl+F"]; enabled: win.now > 0; onActivated: { win.searching = true; field.forceActiveFocus(); field.selectAll() } }
  Shortcut { sequences: ["Ctrl+=", "Ctrl++"]; enabled: !paper.up; onActivated: win.pageBy(1) }
  Shortcut { sequences: ["Ctrl+-"]; enabled: !paper.up; onActivated: win.pageBy(-1) }
  Shortcut { sequences: ["Alt+=", "Alt++"]; onActivated: win.frameBy(1) }
  Shortcut { sequences: ["Alt+-"]; onActivated: win.frameBy(-1) }
  Shortcut { sequences: ["Alt+0"]; onActivated: win.ui = 1 }
  Shortcut { sequences: ["Ctrl+0"]; enabled: !paper.up; onActivated: win.zoom = 1 }
  Shortcut { sequences: ["Ctrl+Shift+H"]; onActivated: win.act({ do: "home" }) }
  Shortcut { sequences: ["Ctrl+Shift+C"]; enabled: win.now > 0; onActivated: win.act({ do: "copy", id: win.now }) }
  Shortcut { sequences: ["Ctrl+B"]; enabled: win.now > 0; onActivated: win.askToLeave({ page: true }) }
  Shortcut { sequences: ["F2"]; onActivated: kept.belt = win.folded ? "open" : "folded" }
  Shortcut { sequences: ["F11"]; onActivated: zoom1.up ? win.whole = !win.whole : win.bare = !win.bare }
  Shortcut { sequences: ["Ctrl+Q"]; onActivated: win.close() }
  Shortcut { sequences: ["Ctrl+H"]; enabled: hands.phase !== "off" || win.now > 0; onActivated: hands.toggle() }
  // Before anything else that Esc means, whatever page is open and whatever it is doing: the camera goes off.
  Shortcut { sequences: ["Escape"]; enabled: hands.on; onActivated: hands.stop("Camera off") }
  // A film on the whole screen goes back into its page. The engine leaves this key to the window that holds it.
  Shortcut { sequences: ["Escape"]; enabled: win.film && !hands.on; onActivated: win.reader.unfull() }
  Shortcut { sequences: ["Ctrl+M"]; enabled: hands.on; onActivated: hands.speak() }
  readonly property bool camera: hands.on
  readonly property bool over: zoom1.up || paper.up || sent.visible || leave.visible || finding || helping || setting   // something lies over the page
  property bool bare: false
  readonly property bool film: !!reader && reader.full
  visibility: film || whole ? Window.FullScreen : Window.AutomaticVisibility

  // Keys while the light is on the belt.
  Item {
    id: keys
    focus: true
    Keys.onPressed: function(e) { tips.hide(null)
      var k = e.key
      if (win.striking) { if (!e.isAutoRepeat) forge.item.skip(); return }
      if (leave.visible) leave.key(e)
      else if (sent.visible && sent.asks) { if (k === Qt.Key_Escape) win.stay(); else if ((k === Qt.Key_Return || k === Qt.Key_Enter) && !e.isAutoRepeat && !(e.modifiers & (Qt.ControlModifier | Qt.ShiftModifier | Qt.AltModifier))) sent.yes() }
      else if (sent.visible) { if (k === Qt.Key_Return || k === Qt.Key_Enter) { if (!e.isAutoRepeat && sent.news.can_go) win.goToAgent() } else if (k === Qt.Key_Escape) win.stay(); else return }
      else if (e.modifiers & (Qt.ControlModifier | Qt.AltModifier)) return
      else if (win.wide && (k === Qt.Key_Down || k === Qt.Key_J)) win.step(1)
      else if (win.wide && (k === Qt.Key_Up || k === Qt.Key_K)) win.step(-1)
      else if (win.wide && (k === Qt.Key_Right || k === Qt.Key_L)) win.goIn()
      else if (k === Qt.Key_Right || k === Qt.Key_L) win.step(1)
      else if (k === Qt.Key_Left || k === Qt.Key_H) win.step(-1)
      else if (k === Qt.Key_Down || k === Qt.Key_J) win.goIn()
      else if (k === Qt.Key_Return || k === Qt.Key_Enter) { if (!e.isAutoRepeat) win.goIn() }
      else if (k === Qt.Key_Question) win.helping = true
      else if (k === Qt.Key_Space) { if (!e.isAutoRepeat) win.done() }
      else if (k === Qt.Key_Tab || k === Qt.Key_Backtab) win.pick(win.names[(win.names.indexOf(win.pile) + (k === Qt.Key_Tab ? 1 : 3)) % 4])
      else if (k === Qt.Key_P) { if (!e.isAutoRepeat) win.pin() }
      else if (k === Qt.Key_A) { if (!e.isAutoRepeat) e.modifiers & Qt.ShiftModifier ? agentCarry.fresh() : agentCarry.pickupOpen() }
      else if (k === Qt.Key_Slash) win.finding = true
      else if (k === Qt.Key_Comma || k === Qt.Key_Period) { if (!e.isAutoRepeat) win.gallery(k === Qt.Key_Period ? 1 : -1) }
      else if (k >= Qt.Key_1 && k <= Qt.Key_9) { var p = win.cards[k - Qt.Key_1]; if (p) win.show(p.id) }
      else if (k === Qt.Key_Escape && win.bare) win.bare = false
      else return
      e.accepted = true
    }
  }
  onFindingChanged: if (!finding) keys.forceActiveFocus()
  // The keys card and the settings book each type into their own search box, and give the keys back when they close.
  onHelpingChanged: helping ? help.focusBox() : keys.forceActiveFocus()
  onSettingChanged: if (setting) { choices.fetch(); choices.focusBox() } else keys.forceActiveFocus()

  // Notes typed a moment ago go into the file before the window goes.
  property bool leaving: false
  property bool lost: false        // the card has let the page go: covered from now until the window opens again
  onClosing: function(e) {
    if (leaving || !reader || !reader.given) return
    e.accepted = false
    leaving = true
    late.start()
    reader.pull(function() { win.close() })
  }
  Timer { id: late; interval: 2500; onTriggered: win.close() }

  onLiveChanged: liveModel.sync(live)

  // The frame round the page grows and shrinks as a whole (Alt + and –, or Ctrl and the wheel over the frame); the page
  // inside keeps its own size (Ctrl + and –, or Ctrl and the wheel over the page) and stays sharp: see Reader.qml.
  readonly property real roomW: width / ui
  readonly property real roomH: height / ui
  readonly property Item roomItem: room
  function frameBy(step) { ui = Math.max(0.7, Math.min(1.8, Math.round(ui * 10 + step) / 10)) }
  function pageBy(step) { zoom = Math.max(0.5, Math.min(3, Math.round(zoom * 10 + step) / 10)) }
  Item {
    id: room
    width: win.roomW; height: win.roomH
    scale: win.ui; transformOrigin: Item.TopLeft
    // Ctrl and the wheel anywhere on the frame: the page has its own, which takes the wheel first.
    WheelHandler { acceptedModifiers: Qt.ControlModifier; onWheel: function(e) { win.frameBy(e.angleDelta.y > 0 ? 1 : -1) } }

    // ---- the band: what there is, across the whole top. On a wide window it is one row, and the cards hang under its left ----
    Rectangle {
      id: band
      width: parent.width
      visible: !win.bare && !win.film
      readonly property int row: 48  // the name's own row: neither the band nor the cards ask the other for it, or they go round
      height: !visible ? 0 : win.wide ? row : belt.y + belt.height
      color: win.bg
      MouseArea { // drag the spine's edge
        visible: win.wide; z: 5; x: win.spine - width; y: band.height; width: 7; height: belt.height; cursorShape: Qt.SizeHorCursor
        onPositionChanged: function(e) { kept.spine = win.spineAt(mapToItem(room, e.x, 0).x) }
      }

      Mark { id: mark; x: 16; y: 11; height: 22; body: win.ink; iron: win.hot }
      Text { id: name; x: mark.x + mark.width + 10; y: 14; text: "HOTIRON"; color: win.ink; font { family: win.family; pixelSize: 16; letterSpacing: 2.6; bold: true } }
      MouseArea {  // the mark and the name open the settings, where a person looks first for them
        id: brandPress
        x: mark.x - 6; y: 5; width: name.x + name.width + 6 - x; height: 34
        hoverEnabled: true; cursorShape: Qt.PointingHandCursor
        onClicked: { win.tipHide(brandPress); win.finding = win.helping = false; win.setting = !win.setting }
        onContainsMouseChanged: containsMouse ? win.tipShow(brandPress, { title: "Settings", words: "How long the strike plays after a send, the size of the frame and the page, and where the window opens.", keys: "Ctrl ," }) : win.tipHide(brandPress)
      }
      Text {
        anchors { left: name.right; leftMargin: 14; right: tools.left; rightMargin: 12; baseline: name.baseline }
        visible: !win.wide; elide: Text.ElideRight; color: win.dim; font { family: win.family; pixelSize: 13 }
        text: [win.model.counts.new + (win.model.counts.new === 1 ? " needs you" : " need you"), win.model.counts.later ? win.model.counts.later + " pinned" : "", win.model.counts.sent ? win.model.counts.sent + " in flight" : ""].filter(Boolean).join(" · ")
      }
      Row {
        id: tools
        anchors { right: parent.right; rightMargin: 16 }
        y: 9; spacing: 8; z: 2
        Pill { win: main; visible: Math.abs(win.zoom - 1) > 0.01 && band.width > name.x + name.width + 340; label: Math.round(win.zoom * 100) + "% · reset"; tip: ({ title: "Text size", words: "Back to the size the page was made at. Ctrl with + and – make it bigger and smaller.", keys: "Ctrl 0" }); onClicked: win.zoom = 1 }
        Pill { win: main; label: "/  find"; tip: ({ title: "Find a page", words: "Any page you have been handed, by its file's name or any word in it. A few letters of the name will do.", keys: "Ctrl Shift F" }); onClicked: win.finding = true }
        AgentPill { id: agentPill; win: main; carry: agentCarry }
      }
      ListView {
        id: chips
        // On a wide window between the name and the buttons, and there whether or not the cards are folded: hiding it would free no room.
        x: win.wide ? name.x + name.width + 14 : 0; y: win.wide ? 9 : 48; z: 1
        width: (win.wide ? tools.x - 12 : parent.width) - x; height: visible ? 30 : 0; visible: win.wide || !win.folded
        leftMargin: win.wide ? 0 : 16; rightMargin: win.wide ? 0 : 16; clip: true
        orientation: ListView.Horizontal; spacing: 6
        model: [{ pile: "new", name: "Needs you", n: win.model.counts.new }, { pile: "later", name: "Pinned", n: win.model.counts.later }, { pile: "sent", name: "In flight", n: win.model.counts.sent }, { pile: "done", name: "Done", n: win.model.counts.done }].concat(win.projects)
        delegate: Chip { win: main; last: modelData.pile === "done" && win.projects.length > 0 }
        WheelHandler { orientation: Qt.Vertical; onWheel: function(e) { chips.contentX = Math.max(-chips.leftMargin, Math.min(Math.max(-chips.leftMargin, chips.contentWidth - chips.width + chips.rightMargin), chips.contentX - e.angleDelta.y)) } }
      }
      // Taller than its row by the reach of the glow, which would otherwise be cut off.
      ListView {
        id: belt
        y: win.wide ? band.row : (win.folded ? 48 : 88) - win.glowRoom
        x: win.wide ? 16 : 0
        width: win.wide ? win.spine - 30 : parent.width; height: win.wide ? win.roomH - foot.height - y : (win.cards.length ? win.folded ? 42 : 128 : 14) + win.glowRoom
        leftMargin: win.wide ? 0 : 16; rightMargin: win.wide ? 0 : 16; bottomMargin: win.wide ? 2 : 0
        orientation: win.wide ? ListView.Vertical : ListView.Horizontal; spacing: 8; clip: true
        model: win.cards
        currentIndex: win.index
        // A new list puts it back on the first card, so it is told again which one is open, and that one is brought fully into view.
        onModelChanged: { currentIndex = Qt.binding(function() { return win.index }); Qt.callLater(seat) }
        onHeightChanged: Qt.callLater(seat)  // and after the window changes shape
        onWidthChanged: Qt.callLater(seat)
        function seat() {
          var c = currentItem
          if (!c || moving || win.index < 0) return
          if (win.wide) contentY = Math.max(c.y + c.height + 2 - height, Math.min(c.y, contentY))
          else contentX = Math.max(c.x + c.width + 16 - width, Math.min(c.x - 16, contentX))
        }
        highlightMoveDuration: 160; preferredHighlightBegin: 40; preferredHighlightEnd: (win.wide ? height : width) - 40; highlightRangeMode: ListView.ApplyRange
        onMovingChanged: if (moving) tips.hide(null)
        delegate: Card { win: main; width: win.wide ? belt.width : 226; height: win.wide ? (win.folded ? 46 : 116) : belt.height }
        WheelHandler { enabled: !win.wide; orientation: Qt.Vertical; onWheel: function(e) { belt.contentX = Math.max(-16, Math.min(Math.max(-16, belt.contentWidth - belt.width + 16), belt.contentX - e.angleDelta.y)) } }
      }
    }

    // ---- the open card: what it asks of you, and the way out ----
    Rectangle {
      id: head
      x: win.wide ? win.spine : win.rim; y: band.height
      width: parent.width - x - win.rim; height: band.visible && win.page ? nameBar.height + Math.max(56, ask.implicitHeight + 22) : 0
      visible: height > 0
      color: win.paneFill
      readonly property real low: nameBar.height / 2  // the FOR YOU row sits under the name bar
      // The name bar: the page's project and its whole title (the card has only the first words), and its file, which copies.
      Item {
        id: nameBar
        width: parent.width; height: 34
        Text {
          id: barProject
          anchors { left: parent.left; leftMargin: 18; baseline: barTitle.baseline }
          width: Math.min(implicitWidth, parent.width * 0.3); elide: Text.ElideRight; textFormat: Text.PlainText
          text: win.page ? win.page.project : ""; color: win.dim; font { family: win.family; pixelSize: 11; letterSpacing: 1.4; capitalization: Font.AllUppercase }
        }
        Text {
          id: barTitle
          anchors { left: barProject.right; leftMargin: barProject.text ? 12 : 0; right: file.left; rightMargin: 14; verticalCenter: parent.verticalCenter; verticalCenterOffset: 4 }
          elide: Text.ElideRight; textFormat: Text.PlainText; text: win.page ? win.page.title || "Untitled page" : ""
          color: win.ink; font { family: win.family; pixelSize: 13; bold: true }
        }
        Rectangle {
          id: file
          readonly property string where: win.page ? win.page.path.replace(/^\/home\/[^\/]+/, "~") : ""
          anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter; verticalCenterOffset: 4 }
          width: Math.min(290, fileName.implicitWidth + copyMark.implicitWidth + 29); height: 24; radius: 12
          color: fileMouse.containsMouse ? win.tint(win.ink, 0.14) : win.tint(win.ink, 0.07)
          border { width: 1; color: win.tint(win.ink, 0.22) }
          Text { id: fileName; anchors { left: parent.left; leftMargin: 11; right: copyMark.left; rightMargin: 7; verticalCenter: parent.verticalCenter } elide: Text.ElideMiddle; textFormat: Text.PlainText
            text: file.where.replace(/^.*\//, ""); color: win.ink; font { family: win.family; pixelSize: 12 } }
          Text { id: copyMark; anchors { right: parent.right; rightMargin: 11; verticalCenter: parent.verticalCenter } text: "⧉"; color: win.dim; font { family: win.family; pixelSize: 12 } }
          MouseArea { id: fileMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
            onClicked: { win.tipHide(file); win.act({ do: "path", id: win.now }) }
            onContainsMouseChanged: containsMouse ? win.tipShow(file, { title: "Copy where it is", words: file.where }) : win.tipHide(file) }
        }
      }
      Text { id: word; visible: !!ask.text; anchors { left: parent.left; leftMargin: 18; verticalCenter: parent.verticalCenter; verticalCenterOffset: head.low } text: "FOR YOU"; color: win.hot; font { family: win.family; pixelSize: 11; letterSpacing: 1.4; bold: true } }
      Text {
        id: ask
        anchors { left: word.right; leftMargin: 16; right: way.left; rightMargin: 14; verticalCenter: parent.verticalCenter; verticalCenterOffset: head.low }
        text: win.page ? win.page.ask : ""; textFormat: Text.PlainText; color: win.ink
        wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight; font { family: win.family; pixelSize: 14 }
      }
      Text { visible: !ask.text && !!win.page; anchors { left: parent.left; leftMargin: 18; right: way.left; rightMargin: 14; verticalCenter: parent.verticalCenter; verticalCenterOffset: head.low } elide: Text.ElideMiddle; textFormat: Text.PlainText
        text: win.page ? win.page.path.replace(/^\/home\/[^\/]+/, "~") : ""; color: win.dim; font { family: win.family; pixelSize: 12 } }
      Row {
        id: way
        anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter; verticalCenterOffset: head.low }
        spacing: 8
        Pill { win: main; anchors.verticalCenter: parent.verticalCenter; visible: !!win.page && win.page.status !== "done"; label: win.page && win.page.status === "later" ? "unpin" : "pin"
          tip: win.page && win.page.status === "later" ? { title: "Unpin", words: "Puts this page back in the line with the ones that need you.", keys: "Ctrl P" } : { title: "Pin", words: "Takes this page out of the line and keeps it under Pinned, for when you can give it your full attention. Its agent can't put it back.", keys: "Ctrl P" }; onClicked: win.pin() }
        Pill { win: main; anchors.verticalCenter: parent.verticalCenter; label: win.page && win.page.status === "done" ? "not done" : "done"
          tip: win.page && win.page.status === "done" ? { title: "Not done", words: "Puts this page back with the ones that need you.", keys: "Ctrl D" } : { title: "Done", words: "You have finished with this page. It moves to Done and the next one opens. Ctrl Z brings it back.", keys: "Ctrl D" }; onClicked: win.done() }
        Strike { win: main; n: win.page ? win.page.unsent : 0; busy: win.sending > 0; route: win.route; onClicked: win.send() }
      }
    }

    Item {
      id: stage
      anchors { top: head.bottom; bottom: foot.top; left: parent.left; right: parent.right; leftMargin: win.wide ? win.spine : win.rim; rightMargin: win.rim; bottomMargin: foot.visible ? Math.min(2, win.rim) : win.rim }
      Rectangle { anchors.fill: parent; color: win.paneFill }
      Repeater {
        id: pages
        model: Loaded { id: liveModel }
        Reader {
          required property int key
          pageId: key
          win: main
          anchors.fill: parent
          current: win.now === key
          onAsked: function(what, more) {
            if (!current) return
            if (what === "find") win.finding = true
            else if (what === "keys") win.helping = true
            else if (what === "back") win.travel(-1)
            else if (what === "forward") win.travel(1)
            else if (what === "before") win.step(-1, true)
            else if (what === "after") win.step(1, true)
            else if (what === "escape") win.bare ? win.bare = false : win.goUp()
            else if (what === "pull") pull()
            else if (what === "link") win.act({ do: "link", id: key, url: more.url, pressed: more.pressed }, function(r) { if (r.leave && current) win.askToLeave(r.leave); if (r.paper && current) paper.open(r.paper) })
          }
        }
      }
      Text {
        visible: !win.now
        anchors.centerIn: parent
        text: win.pile === "new" ? "Nothing needs you" : win.pile === "sent" ? "Nothing in flight" : win.pile === "later" ? "Nothing pinned for your full attention" : "Nothing done yet"
        color: win.dim; font { family: win.family; pixelSize: 16 }
      }
      // An engine without the card asks for it again fifty times a second, and the page flashes white and black each time.
      Rectangle { anchors.fill: parent; z: 5; visible: win.lost; color: win.paneFill
        Text { anchors.centerIn: parent; width: parent.width - 60; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; color: win.dim; font { family: win.family; pixelSize: 16 }
          text: "The graphics card stopped drawing this page. Opening it again without the card. Your notes are safe" } }
      WheelHandler { acceptedModifiers: Qt.ControlModifier; onWheel: function(e) { win.pageBy(e.angleDelta.y > 0 ? 1 : -1) } }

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
        text: win.said || agentCarry.foot || (paper.up ? "Drag  into any program   ·   Space  down   ·   O  your PDF program   ·   Esc  back to the page" : "") || (agentPill.hovered ? "Click for a new agent in this page's project, or drag it onto a card or the open page to pick that up" : "") || (!win.now ? "Tab  next pile   ·   /  find a page"
          : win.at === "page" ? (toSend ? "Ctrl Shift Enter  send   ·   " : "") + "Tab  next passage   ·   Enter  note on it   ·   ←  →  page   ·   /  find a page   ·   Alt ←  back   ·   " + (hands.on ? "Esc  camera off" : "Esc  cards")
          : (win.wide ? "↑  ↓" : "←  →") + "  card   ·   Enter  read   ·   " + (toSend ? "Ctrl Shift Enter  send" : "/  find") + "   ·   Space  " + (win.page && win.page.status === "done" ? "not done" : "done") + "   ·   Tab  next pile")
      }
      Row {
        id: end
        anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter }
        spacing: 8
        Pill { win: main; visible: win.undo > 0 && win.said !== ""; label: "Ctrl Z  undo"; tip: ({ title: "Undo", words: "Takes back what you just did to this page.", keys: "Ctrl Z" }); onClicked: win.bringBack() }
        Item { id: berth; visible: hands.on; width: hands.sill; height: 34 }   // where the camera's lamp sits while no hand is up
        GlyphButton { win: main; glyph: "cog"; tip: ({ title: "Settings", words: "How long the strike plays after a send, the size of the frame and the page, and where the window opens.", keys: "Ctrl ," }); onClicked: { win.helping = win.finding = false; win.setting = true } }
        GlyphButton { win: main; glyph: "?"; tip: ({ title: "All keys", words: "Every key Hotiron knows, on one card.", keys: "F1" }); onClicked: win.helping = true }
      }
    }

    Hearth {
      win: main; visible: win.rim > 0 && win.now > 0
      opacity: agentCarry.drop && agentCarry.drop.id && agentCarry.drop.id !== win.now ? 0.3 : 1  // the agent carried to another page: that one is lit
      readonly property Item on: belt.currentItem
      pane: Qt.rect(head.x, head.y, head.width, head.height + stage.height)
      // Only a card that shows whole in the list is joined to its page. One scrolled out of sight is not.
      readonly property real cardTop: on ? belt.y + on.y - belt.contentY : 0
      readonly property real cardLeft: on ? on.x - belt.contentX : 0
      readonly property bool whole: !!on && (win.wide ? cardTop >= belt.y - 1 && cardTop + on.height <= belt.y + belt.height + 1 : cardLeft >= -1 && cardLeft + on.width <= belt.width + 1)
      card: !whole || win.index < 0 ? Qt.rect(0, 0, 0, 0) : win.wide ? Qt.rect(belt.x, cardTop, win.spine - belt.x, on.height) : Qt.rect(cardLeft, belt.y + win.glowRoom, on.width, on.height - win.glowRoom)
    }
    Sent { id: sent; win: main; anchors { fill: parent; leftMargin: win.spine; topMargin: band.height } length: win.strike; onGo: win.goToAgent(); onSendOn: win.sendOn(); onStay: win.stay(); onFinished: win.closeSent() }
    Paper { id: paper; win: main; anchors { fill: parent; leftMargin: win.spine; topMargin: band.height; bottomMargin: foot.height } }
    // The mouse's back and forward buttons, over everything that isn't the page itself.
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.BackButton | Qt.ForwardButton; onPressed: function(e) { win.travel(e.button === Qt.BackButton ? -1 : 1) } }
    Leave { id: leave; win: main; anchors { fill: parent; leftMargin: win.spine; topMargin: band.height }
      onNo: { out(); win.goIn() }
      onYes: function(what, always) {
        var r = win.reader
        out(); win.goIn()
        if (what.apps) win.act({ do: "app", id: win.now, apps: what.apps, always: always }, function(got) { if (!got.failed && r) r.load() })
        else win.act(what.page ? { do: "browser", id: win.now } : { do: "leave", url: what.url, always: always })
      } }
    // A page with a running app in it says so once it is being read, and nothing else is in the way.
    Timer { interval: 400; repeat: true; running: win.at === "page" && !!win.reader && win.reader.apps.length > 0 && !win.over && !win.striking
      onTriggered: { var a = win.reader.apps; win.reader.apps = []; win.askToLeave({ apps: a }) } }
    Zoom { id: zoom1; win: main }
    // Over the page, and over whatever covers it: a camera that is on is never out of sight.
    Hands { id: hands; win: main; x: stage.x; y: stage.y; width: stage.width; height: stage.height
      foot: foot.visible && !win.bare ? Qt.point(end.x + berth.x - stage.x, foot.y + 4 - stage.y) : null }
    Tip { id: tips; win: main }
    Find { win: main; visible: win.finding; anchors.fill: parent }
    Help { id: help; win: main; visible: win.helping; anchors.fill: parent }
    Book { id: choices; win: main; visible: win.setting; anchors.fill: parent }
    Carry { id: agentCarry; win: main; belt: belt; chipRows: [chips]; head: head; stage: stage; camera: hands.on; pill: agentPill; brand: [mark, name] }
  }
  // The strike (Forge.qml): sending, drawn as an anvil and a hammer on the window's glass. It loads only where Qt Quick 3D is
  // installed and [strike] on is not false in config.toml; otherwise the card (Sent.qml) says what happened, as it always has.
  Item { id: parts; anchors.fill: parent }
  readonly property bool striking: !!forge.item && forge.item.running
  readonly property bool anvils: !!forge.item && strike > 0  // the settings' "off" is off for the anvil too
  Loader {
    id: forge
    anchors.fill: parent
    active: !win.model.strike || win.model.strike.on !== false
    source: "Forge.qml"
    asynchronous: true                                            // built while the window is already up
    onLoaded: { item.win = main; item.stage = parts }
    Connections {
      target: forge.item
      ignoreUnknownSignals: true
      function onTired() { win.overdue = true; if (win.sending) win.tell("Your notes are still on their way. This window says when an agent has them", true) }
      function onAway() { win.moveOn(false) }                            // the next page opens under the broken glass
      function onDone(n) { var went = !!n && n.state === "delivered"; if (n && !went) sent.light(n); if (went && win.sentInto) win.goIn(); else keys.forceActiveFocus() }
    }
  }
}
