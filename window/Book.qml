import QtQuick
import QtQuick.Controls
import "keys.js" as KeyList
import "fuzzy.js" as Fuzzy

// Ctrl+,: the settings, as a book over the window, laid out as Terminal Delight lays out its own: a spine of pages on
// the left, the open page's rows on the right, and one search over every row of every page in the header. A row is
// its name, what it does, and its controls; the whole row is the target. Each setting stays where it was already
// kept: the strike's length and the two sizes in window.ini, the place in place.json, the screen and how the strike
// plays in config.toml.
//
// With the search empty the keys start on the spine: ↑ ↓ walk its pages and the open page follows, → or Enter steps
// into that page's rows, Esc closes. In the rows: ↑ ↓ choose a row, ← → change it, Enter presses its button, and Esc,
// or ← on a row with nothing to change, goes back to the spine. Tab and PgDn turn to the next page from either.
// With words in the search: ↑ ↓ choose a result, Enter goes to it, Esc clears.
Rectangle {
  id: root
  required property var win
  color: Qt.rgba(win.bg.r * 0.5, win.bg.g * 0.5, win.bg.b * 0.5, 0.82)

  readonly property var pages: [
    { id: "sending", name: "Sending", glyph: "➤", says: "What happens once your notes are sent." },
    { id: "reading", name: "Reading", glyph: "¶", says: "How big the page is, the frame round it, and what a click on a link does." },
    { id: "window", name: "Window", glyph: "▣", says: "Where the window opens on your desktop." },
    { id: "keys", name: "Keys", glyph: "⌨", says: "Every key Hotiron knows. F1 shows the same list over any page." },
    { id: "files", name: "Files", glyph: "≡", says: "Where each setting is kept, so you can copy it to another machine or put it back." }]
  property string page: "sending"
  property int row: 0          // the lit row on the open page
  property int pick: 0         // the lit result while searching
  property bool inPage: false  // where ↑ ↓ go: the spine's pages, or the open page's rows
  property var info: ({ place: null, screen: "tall", new_agent: "ask", links: "ask", apps: "ask", keeps: false, tuned: {}, ranges: {}, files: { window: "window.ini", place: "place.json", config: "config.toml" } })
  property string news: ""
  property bool newsGood: true
  readonly property int strikeAt: Math.max(0, win.strikes.findIndex(function(s) { return s.ms === win.strike }))
  readonly property bool searching: box.text.trim() !== ""

  // Every row of every page. `kind` names its controls; `keys` is the key that does the same anywhere.
  readonly property var rows: build(info)
  function build(info) {
    return [
      { page: "sending", kind: "strike", name: "Strike", kept: "window.ini", keys: "",
        says: "After a send an agent took, how long the strike plays before the next page that needs you opens. The big anvil keeps its own times, further down. Off: neither plays, and the next page opens at once. A send nobody took always waits for you." },
      { page: "sending", kind: "word", as: "new_agent", name: "When its agent can't take them", kept: "config.toml", keys: "",
        says: "Ask first: a card says which agent or conversation your notes would go to instead, and waits for your yes. Straight away: that one is opened with them at once, and the card says so after." },
      { page: "sending", kind: "flag", as: "on", name: "The strike plays", kept: "config.toml", keys: "",
        says: "Off: no anvil and no hammer, only the card saying where your notes went. Enter turns it on or off." },
      { page: "sending", kind: "flag", as: "words", name: "Words after the smash", kept: "config.toml", keys: "",
        says: "STRUCK, and who has your notes, once the glass breaks, or SENT while they are on their way to an agent. Off, the strike plays without them. Enter turns them on or off." },
      { page: "sending", kind: "style", as: "style", name: "The word", kept: "config.toml", keys: "",
        says: "What the strike says once the glass breaks: STRUCK torn like a bad signal, or the quiet word that glows." },
      { page: "sending", kind: "style", as: "look", name: "The anvil", kept: "config.toml", keys: "",
        says: "Forged steel, or a shiny plastic toy in the opposite of your theme's colour. Either way the glass breaks into your wallpaper." }]
      .concat(dials.map(function(d) { return { page: "sending", kind: "dial", as: d[0], name: d[1], says: d[2] + " Enter puts it back as tuned.", kept: "config.toml", keys: "" } }))
      .concat([
      { page: "reading", kind: "page", name: "Page size", kept: "window.ini", keys: "Ctrl +  –  0", says: "The page itself, bigger or smaller: every page you open. Enter puts it back as made." },
      { page: "reading", kind: "frame", name: "Frame size", kept: "window.ini", keys: "Alt +  –  0", says: "The frame round the page, bigger or smaller. The page keeps its own size. Enter puts it back as made." },
      { page: "reading", kind: "word", as: "links", name: "Links you click", kept: "config.toml", keys: "",
        says: "Ask first: a link to a website or a mail address shows you where it goes, and waits for your yes. Straight away: it opens when you click it. One that a page's script made up still shows you its address first, because your notes could be hidden in it." },
      { page: "reading", kind: "word", as: "apps", name: "Apps in a page", kept: "config.toml", keys: "",
        says: "Some pages show an app running on this machine, which the page can pass your notes to before you send them. Ask first: the app waits for your yes, once for each page. Straight away: it shows as the page opens." },
      { page: "window", kind: "place", name: "Place", kept: "place.json", keys: "Ctrl Shift H",
        says: info.place ? "It opens at " + info.place + ", and Super H brings it back there." : "No place kept. Put the window where you want it among your tiles, at the size you want, and keep it here." },
      { page: "window", kind: "screen", name: "Opens on", kept: "config.toml", keys: "",
        says: "While no place is kept: the upright screen, when you have one, or wherever you are. From the next time it opens." }])
      .concat(KeyList.rows.filter(function(k) { return k[0] !== "" }).map(function(k) { return { page: "keys", kind: "key", name: k[0], says: k[1], kept: "", keys: "" } }))
      .concat([["window.ini", "The strike, the page and frame sizes, and how the cards are folded", info.files.window],
               ["place.json", "Where the window opens, kept with Ctrl Shift H", info.files.place],
               ["config.toml", "Which screen it opens on while no place is kept, what a send does when its agent can't take it, whether links you click and apps in a page wait for your yes, and how the strike plays", info.files.config]]
        .map(function(f) { return { page: "files", kind: "file", name: f[0], says: f[1], path: f[2], kept: "", keys: "" } }))
  }

  readonly property var pageRows: rows.filter(function(r) { return r.page === root.page })
  readonly property var results: searching
    ? Fuzzy.find(box.text, rows.map(function(r) { return [r.name, r.says, root.named(r.page), r.keys, r.as || ""] })).map(function(h) { return { r: rows[h.index], marks: h.marks } })
    : []

  function named(id) { var p = pages.find(function(p) { return p.id === id }); return p ? p.name : "" }
  function fetch() { news = ""; win.query({ do: "settings" }, function(r) { if (r.files) info = r }) }
  function focusBox() { box.text = ""; box.forceActiveFocus() }
  function hold() { box.forceActiveFocus() }
  function hear(r) { if (r.files) info = r; news = r.said || ""; newsGood = r.good !== false }
  function open(id, at) { page = id; row = at || 0; pick = 0; view.contentY = 0 }
  function walk(by) { var i = pages.findIndex(function(p) { return p.id === root.page }); open(pages[Math.max(0, Math.min(pages.length - 1, i + by))].id) }
  function take(i) { row = i; inPage = true }
  function turn(by) { var i = pages.findIndex(function(p) { return p.id === root.page }); open(pages[(i + by + pages.length) % pages.length].id) }
  function go(hit) {
    if (!hit) return
    var same = rows.filter(function(r) { return r.page === hit.r.page })
    open(hit.r.page, same.indexOf(hit.r)); inPage = true; box.text = ""
  }
  // The strike's numbers, in the order config.toml lists them: the key, the row's name, what it does, the step ← → takes,
  // and how the number is written. The ranges come from the window's settings call, from the same table the strike reads.
  readonly property var dials: [
    ["hold", "The word stays", "How long STRUCK stays on screen at pace 1, in seconds. A faster pace shortens it too.", 0.25, " s"],
    ["clunks", "Anvil clunks", "How many times the anvil lands and bounces before the hammer comes.", 1, ""],
    ["strikes", "Blows", "How many times the hammer strikes. The first is a tap to find the place, and the last one smashes the glass.", 1, ""],
    ["swing", "Hammer swing", "How long the hammer takes to come down, in seconds.", 0.1, " s"],
    ["gap", "Between blows", "From one blow to the next, in seconds: the rebound, the lift and the swing.", 0.1, " s"],
    ["gone", "Broken for", "How long the glass stays broken before the pieces come home, in seconds.", 0.1, " s"],
    ["rebuild", "Rebuild", "The pieces home, the weld, and the window standing up again, in seconds.", 0.1, " s"],
    ["pace", "Strike pace", "How fast the whole strike plays: 2 is twice as fast, 0.5 half.", 0.1, "×"],
    ["tilt", "Tilt", "How far the window lies back before the anvil lands, in degrees.", 5, "°"],
    ["shake", "Shake", "How hard the window shakes at each blow. 0 keeps it still.", 0.1, ""],
    ["sparks", "Sparks", "How many sparks fly from each blow. 0 is none.", 0.1, ""],
    ["flash", "Flash", "How bright the flash is at each blow. 0 is none.", 0.1, ""]]
  function dial(key) { return dials.find(function(d) { return d[0] === key }) }
  function shown(key, v) { var d = dial(key); return (d[3] >= 1 ? Math.round(v) : v.toFixed(2)) + d[4] }
  function range(key) { return (info.ranges || {})[key] || null }

  // A row's own change, from ← → or its controls. A row with nothing to change gives ← back to the spine.
  function changes(r) { return ["strike", "page", "frame", "screen", "word", "style", "flag", "dial"].indexOf(r.kind) >= 0 }
  function change(r, by) {
    Qt.callLater(hold)
    if (r.kind === "strike") win.strike = win.strikes[Math.max(0, Math.min(win.strikes.length - 1, strikeAt + by))].ms
    else if (r.kind === "page") win.pageBy(by)
    else if (r.kind === "frame") win.frameBy(by)
    else if (r.kind === "screen") screen(by < 0 ? "tall" : "here")
    else if (r.kind === "word") word(r.as, words[r.as][by < 0 ? 0 : 1][0])
    else if (r.kind === "style") strike(r.as, picks[r.as][by < 0 ? 0 : 1][0])
    else if (r.kind === "flag") strike(r.as, by > 0)
    else if (r.kind === "dial") { var g = range(r.as); if (g) strike(r.as, Math.max(g[0], Math.min(g[1], Math.round((played(r.as) + by * dial(r.as)[3]) * 100) / 100))) }
  }
  // and its button, from Enter
  function press(r) {
    Qt.callLater(hold)
    if (r.kind === "page") win.zoom = 1
    else if (r.kind === "frame") win.ui = 1
    else if (r.kind === "place") win.query({ do: "home" }, hear)
    else if (r.kind === "flag") strike(r.as, !played(r.as))
    else if (r.kind === "dial" && info.tuned[r.as] !== undefined) strike(r.as, info.tuned[r.as])
  }
  // How the strike plays: what the window was handed, or as tuned until it has been
  readonly property var picks: ({
    style: [["glitch", "torn signal", "STRUCK tears in like a bad signal, in the theme's colours."], ["glow", "glow", "The quiet word that glows, with the count of notes under it."]],
    look: [["steel", "steel", "A forged anvil, in your theme's own colour."], ["plastic", "plastic", "A moulded toy under hard lamps."]] })
  function played(key) { var s = win.model.strike || {}; return s[key] !== undefined ? s[key] : info.tuned[key] !== undefined ? info.tuned[key] : key === "style" ? "glitch" : key === "look" ? "steel" : key === "on" || key === "words" ? true : 0 }
  function strike(key, to) { if (played(key) !== to) win.query({ do: "strike", key: key, to: to }, hear) }
  readonly property var words: ({
    new_agent: [["ask", "ask first", "Nothing starts until you have seen where your notes would go."], ["straight", "straight away", "A send always lands: another agent is started with your notes, without asking."]],
    links: [["ask", "ask first", "A card shows the whole address, and it opens on your yes."], ["straight", "straight away", "A click opens it in your browser or your mail."]],
    apps: [["ask", "ask first", "The app shows on your yes, once for each page."], ["straight", "straight away", "The app shows as the page opens."]] })
  function word(key, to) { if (info[key] !== to) win.query({ do: key, to: to }, hear) }
  function screen(to) { if (info.screen !== to) win.query({ do: "screen", to: to }, hear) }
  function pct(v) { return Math.round(v * 100) + "%" }

  onVisibleChanged: if (visible) { pick = 0; inPage = false; view.contentY = 0 }
  // The lit row stays in sight as ↑ ↓ move it: the Sending page has more rows than fit
  function reveal(i) {
    var it = lines.itemAt(i)
    if (!it) return
    if (it.y < view.contentY) view.contentY = Math.max(0, it.y - 8)
    else if (it.y + it.height > view.contentY + view.height) view.contentY = Math.min(Math.max(0, surface.height - view.height), it.y + it.height + 8 - view.height)
  }
  onRowChanged: if (!searching) Qt.callLater(reveal, row)
  onPickChanged: if (searching) Qt.callLater(reveal, pick)
  MouseArea { anchors.fill: parent; hoverEnabled: true; onClicked: win.setting = false; onWheel: {} }

  Rectangle {
    id: book
    anchors { fill: parent; leftMargin: 24; rightMargin: 24; topMargin: 16; bottomMargin: 16 }
    radius: 10; color: win.paneFill; border { width: 1; color: win.tint(win.hot, 0.6) }
    MouseArea { anchors.fill: parent; onClicked: Qt.callLater(root.hold) }  // a click on the book stays in the book

    // ---- the header: where you are, the search, and the way out ----
    Item {
      id: head
      anchors { left: parent.left; right: parent.right; top: parent.top; margins: 18 }
      height: 40
      Row {
        id: crumb
        anchors.verticalCenter: parent.verticalCenter; spacing: 8
        Text { text: "Settings"; color: win.dim; font { family: win.family; pixelSize: 14 } }
        Text { text: "/"; color: win.tint(win.ink, 0.35); font { family: win.family; pixelSize: 14 } }
        Text { text: root.searching ? "Search" : root.named(root.page); color: win.ink; font { family: win.family; pixelSize: 14; bold: true } }
      }
      TextField {
        id: box
        anchors { left: crumb.right; leftMargin: 24; right: shut.left; rightMargin: 14; verticalCenter: parent.verticalCenter }
        height: 38; leftPadding: 12; rightPadding: found.width + 16
        font { family: win.family; pixelSize: 14 }
        color: win.ink; placeholderText: "Find a setting or a key"; placeholderTextColor: win.dim
        background: Rectangle { radius: 6; color: win.trayFill; border { width: 1; color: root.searching ? win.hot : win.tint(win.ink, 0.12) } }
        onTextChanged: { root.pick = 0; view.contentY = 0 }
        Keys.onPressed: function(e) {
          var k = e.key, rs = root.pageRows, r = rs[root.row]
          if (root.searching) {
            if (k === Qt.Key_Down || k === Qt.Key_Up) root.pick = Math.max(0, Math.min(root.results.length - 1, root.pick + (k === Qt.Key_Down ? 1 : -1)))
            else if (k === Qt.Key_Return || k === Qt.Key_Enter) root.go(root.results[root.pick])
            else if (k === Qt.Key_Escape) text = ""
            else return
          }
          else if (k === Qt.Key_Tab || k === Qt.Key_PageDown) root.turn(1)
          else if (k === Qt.Key_Backtab || k === Qt.Key_PageUp) root.turn(-1)
          else if (!root.inPage) {
            if (k === Qt.Key_Down || k === Qt.Key_Up) root.walk(k === Qt.Key_Down ? 1 : -1)
            else if (k === Qt.Key_Right || k === Qt.Key_Return || k === Qt.Key_Enter) { if (rs.length) root.take(0) }
            else if (k === Qt.Key_Escape) win.setting = false
            else return
          }
          else if (k === Qt.Key_Down || k === Qt.Key_Up) root.row = (root.row + (k === Qt.Key_Down ? 1 : rs.length - 1)) % Math.max(1, rs.length)
          else if (k === Qt.Key_Left && !(r && root.changes(r))) root.inPage = false
          else if (k === Qt.Key_Left || k === Qt.Key_Right) { if (r) root.change(r, k === Qt.Key_Left ? -1 : 1) }
          else if (k === Qt.Key_Return || k === Qt.Key_Enter) { if (r) root.press(r) }
          else if (k === Qt.Key_Escape) root.inPage = false
          else return
          e.accepted = true
        }
        Text { id: found; visible: root.searching; anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
          text: root.results.length; color: win.dim; font { family: win.family; pixelSize: 12 } }
      }
      Pill { id: shut; anchors { right: parent.right; verticalCenter: parent.verticalCenter } win: root.win; label: "✕"
        tip: ({ title: "Close settings", keys: "Esc" }); onClicked: win.setting = false }
    }
    Rectangle { id: rule; anchors { left: parent.left; right: parent.right; top: head.bottom; topMargin: 14 } height: 1; color: win.line }

    // ---- the spine: every page ----
    Column {
      id: spine
      anchors { left: parent.left; top: rule.bottom; leftMargin: 12; topMargin: 12 }
      width: 200; spacing: 2
      Repeater {
        model: root.pages
        Rectangle {
          required property var modelData
          readonly property bool lit: !root.searching && root.page === modelData.id
          width: spine.width; height: 34; radius: 6
          color: lit ? win.tint(win.hot, 0.18) : over.hovered ? win.tint(win.hot, 0.08) : "transparent"
          border { width: 1; color: lit && !root.inPage ? win.tint(win.hot, 0.55) : "transparent" }  // the keys are here
          HoverHandler { id: over; cursorShape: Qt.PointingHandCursor }
          TapHandler { onTapped: { box.text = ""; root.open(modelData.id); root.inPage = false; Qt.callLater(root.hold) } }
          Text { x: 10; width: 22; anchors.verticalCenter: parent.verticalCenter; text: modelData.glyph; color: lit ? win.hot : win.dim; font { pixelSize: 14 } }
          Text { x: 38; anchors.verticalCenter: parent.verticalCenter; text: modelData.name; color: lit ? win.ink : win.tint(win.ink, 0.78); font { family: win.family; pixelSize: 14; bold: lit } }
        }
      }
    }
    Rectangle { id: seam; anchors { left: spine.right; leftMargin: 12; top: rule.bottom; bottom: foot.top; bottomMargin: 8 } width: 1; color: win.line }

    // ---- the working surface: the open page, or what the search found ----
    Flickable {
      id: view
      anchors { left: seam.right; right: parent.right; top: rule.bottom; bottom: foot.top; leftMargin: 22; rightMargin: 18; topMargin: 16; bottomMargin: 8 }
      clip: true; contentHeight: surface.height; boundsBehavior: Flickable.StopAtBounds
      ScrollBar.vertical: ScrollBar {}
      Column {
        id: surface
        width: Math.min(view.width - 10, 880); spacing: 6
        Text { text: root.searching ? (root.results.length ? "Found" : "Nothing has those words") : root.named(root.page); color: win.ink; font { family: win.family; pixelSize: 20; bold: true } }
        Text { visible: !root.searching; width: parent.width; bottomPadding: 10; wrapMode: Text.Wrap; color: win.dim; font { family: win.family; pixelSize: 13 }
          text: (root.pages.find(function(p) { return p.id === root.page }) || {}).says || "" }
        Item { visible: root.searching; width: 1; height: 8 }
        Repeater {
          id: lines
          model: root.searching ? root.results : root.pageRows.map(function(r) { return { r: r, marks: null } })
          Line { required property var modelData; required property int index; book: root; item: modelData.r; marks: modelData.marks; at: index
            lit: root.searching ? root.pick === index : root.inPage && root.row === index }
        }
        Text { visible: root.news !== "" && !root.searching; width: parent.width; topPadding: 8; text: root.news; textFormat: Text.PlainText; wrapMode: Text.Wrap; color: root.newsGood ? win.hot : win.bad; font { family: win.family; pixelSize: 13 } }
      }
    }
    Text {
      id: foot
      anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 16 }
      wrapMode: Text.Wrap; color: win.dim; font { family: win.family; pixelSize: 12 }
      text: root.searching ? "↑ ↓  choose   ·   Enter  go to it   ·   Esc  clear"
                           : root.inPage ? "↑ ↓  choose   ·   ← →  change   ·   Enter  press   ·   Tab  next page   ·   Esc  back to the pages"
                           : "Type to find   ·   ↑ ↓  pages   ·   →  Enter  into this page   ·   Tab  next page   ·   Esc  close"
    }
  }

  // One row: its name and what it does on the left, its controls on the right. A press anywhere on it lights it.
  component Line: Rectangle {
    id: line
    required property var book
    property var item
    property var marks: null
    property int at
    property bool lit
    readonly property var win: book.win
    width: parent ? parent.width : 0; height: Math.max(inner.height, tools.height) + 22; radius: 6
    color: lit ? win.tint(win.hot, 0.08) : over.hovered ? win.tint(win.ink, 0.04) : "transparent"
    border { width: 1; color: lit ? win.tint(win.hot, 0.55) : "transparent" }
    HoverHandler { id: over }
    TapHandler { onTapped: { if (book.searching) book.go(book.results[line.at]); else book.take(line.at); Qt.callLater(book.hold) } }
    Column {
      id: inner
      x: 12; y: 11; width: parent.width - 24 - (tools.width ? tools.width + 16 : 0); spacing: 4
      Row {
        spacing: 10
        Rectangle { visible: line.item.kind === "key"; width: cap.implicitWidth + 14; height: 24; radius: 4; color: win.cardFill; border { width: 1; color: win.tint(win.ink, 0.3) }
          Text { id: cap; anchors.centerIn: parent; textFormat: Text.StyledText; text: Fuzzy.lit(line.item.name, line.marks ? line.marks[0] : [], win.hot); color: win.ink; font { family: win.family; pixelSize: 12; bold: true } } }
        Text { visible: line.item.kind !== "key"; textFormat: Text.StyledText; text: Fuzzy.lit(line.item.name, line.marks ? line.marks[0] : [], win.hot)
          color: line.lit ? win.hot : win.ink; font { family: win.family; pixelSize: 14; bold: true } }
        Text { visible: book.searching; anchors.verticalCenter: parent.verticalCenter; text: book.named(line.item.page); color: win.dim; font { family: win.family; pixelSize: 11 } }
      }
      Text { width: parent.width; wrapMode: Text.Wrap; textFormat: Text.StyledText; color: line.item.kind === "key" ? win.ink : win.dim; font { family: win.family; pixelSize: 12 }
        text: Fuzzy.lit(line.item.says, line.marks ? line.marks[1] : [], win.hot) + (line.item.keys ? "  ·  " + Fuzzy.lit(line.item.keys, line.marks ? line.marks[3] : [], win.hot) : "") + (line.item.kept ? "  ·  kept in " + line.item.kept : "") + (line.item.as ? " as " + Fuzzy.lit(line.item.as, line.marks ? line.marks[4] : [], win.hot) : "") }
      Text { visible: line.item.kind === "file"; width: parent.width; elide: Text.ElideMiddle; textFormat: Text.PlainText; text: line.item.path || ""; color: win.ink; font { family: win.family; pixelSize: 12 } }
    }
    Row {
      id: tools
      anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
      spacing: 6
      Repeater { model: line.item.kind === "strike" ? win.strikes : []
        Pill { required property var modelData; win: line.win; label: modelData.name; strong: modelData.ms === line.win.strike
          tip: ({ title: modelData.ms ? "Strike for " + modelData.name : "No strike", words: modelData.ms === 0 ? "The next page opens the moment your notes are taken." : modelData.ms < 1000 ? "The anvil drops, and the next page opens." : "The strike plays for " + modelData.name.replace(" s", " seconds") + ", then the next page opens." })
          onClicked: { book.take(line.at); line.win.strike = modelData.ms; Qt.callLater(book.hold) } } }
      Repeater { model: line.item.kind === "page" || line.item.kind === "frame" ? [line.item.kind] : []
        Row { required property string modelData; spacing: 6
          readonly property bool isPage: modelData === "page"
          Pill { win: line.win; label: "–"; tip: ({ title: parent.isPage ? "Smaller page" : "Smaller frame", keys: parent.isPage ? "Ctrl –" : "Alt –" }); onClicked: { book.take(line.at); book.change(line.item, -1) } }
          Text { anchors.verticalCenter: parent.verticalCenter; width: 52; horizontalAlignment: Text.AlignHCenter; text: book.pct(parent.isPage ? line.win.zoom : line.win.ui); color: line.win.ink; font { family: line.win.family; pixelSize: 14; bold: true } }
          Pill { win: line.win; label: "+"; tip: ({ title: parent.isPage ? "Bigger page" : "Bigger frame", keys: parent.isPage ? "Ctrl +" : "Alt +" }); onClicked: { book.take(line.at); book.change(line.item, 1) } }
          Pill { win: line.win; label: "as made"; enabled: Math.abs((parent.isPage ? line.win.zoom : line.win.ui) - 1) > 0.01; tip: ({ title: parent.isPage ? "Page as made" : "Frame as made", keys: parent.isPage ? "Ctrl 0" : "Alt 0" }); onClicked: { book.take(line.at); book.press(line.item) } }
        } }
      Repeater { model: line.item.kind === "style" ? book.picks[line.item.as] : []
        Pill { required property var modelData; win: line.win; label: modelData[1]; strong: book.played(line.item.as) === modelData[0]
          tip: ({ title: modelData[1].charAt(0).toUpperCase() + modelData[1].slice(1), words: modelData[2] }); onClicked: { book.take(line.at); book.strike(line.item.as, modelData[0]); Qt.callLater(book.hold) } } }
      Repeater { model: line.item.kind === "flag" ? [[false, "off"], [true, "on"]] : []
        Pill { required property var modelData; win: line.win; label: modelData[1]; strong: book.played(line.item.as) === modelData[0]
          tip: ({ title: line.item.name + ": " + modelData[1] }); onClicked: { book.take(line.at); book.strike(line.item.as, modelData[0]); Qt.callLater(book.hold) } } }
      Repeater { model: line.item.kind === "dial" ? [line.item.as] : []
        Row { required property string modelData; spacing: 6
          readonly property real now: book.played(modelData)
          readonly property var span: book.range(modelData)
          readonly property real tuned: book.info.tuned[modelData] === undefined ? now : book.info.tuned[modelData]
          Pill { win: line.win; label: "–"; enabled: !!parent.span && parent.now > parent.span[0]; tip: ({ title: "Less", words: parent.span ? "Down to " + book.shown(parent.modelData, parent.span[0]) : "" }); onClicked: { book.take(line.at); book.change(line.item, -1) } }
          Text { anchors.verticalCenter: parent.verticalCenter; width: 60; horizontalAlignment: Text.AlignHCenter; text: book.shown(parent.modelData, parent.now); color: line.win.ink; font { family: line.win.family; pixelSize: 14; bold: true } }
          Pill { win: line.win; label: "+"; enabled: !!parent.span && parent.now < parent.span[1]; tip: ({ title: "More", words: parent.span ? "Up to " + book.shown(parent.modelData, parent.span[1]) : "" }); onClicked: { book.take(line.at); book.change(line.item, 1) } }
          Pill { win: line.win; label: "as tuned"; enabled: Math.abs(parent.now - parent.tuned) > 0.001; tip: ({ title: "As tuned", words: "As it was tuned in the workshop: " + book.shown(parent.modelData, parent.tuned) + "." }); onClicked: { book.take(line.at); book.press(line.item) } }
        } }
      Repeater { model: line.item.kind === "place" ? [1] : []
        Pill { required property var modelData; win: line.win; strong: line.lit; enabled: book.info.keeps; label: "⏎  Keep it here"
          tip: book.info.keeps ? { title: "Keep it here", words: "The window opens here from now on, this size, on this screen and workspace.", keys: "Ctrl Shift H" } : { title: "Keep it here", words: "Only Hyprland can keep the window's place." }
          onClicked: { book.take(line.at); book.press(line.item) } } }
      Repeater { model: line.item.kind === "word" ? book.words[line.item.as] : []
        Pill { required property var modelData; win: line.win; label: modelData[1]; strong: book.info[line.item.as] === modelData[0]
          tip: ({ title: modelData[1].charAt(0).toUpperCase() + modelData[1].slice(1), words: modelData[2] }); onClicked: { book.take(line.at); book.word(line.item.as, modelData[0]); Qt.callLater(book.hold) } } }
      Repeater { model: line.item.kind === "screen" ? [["tall", "the upright screen", "That is where a page is read. With one screen, it opens there."], ["here", "where you are", "On whichever screen you are using when it opens."]] : []
        Pill { required property var modelData; win: line.win; label: modelData[1]; strong: (book.info.screen === "here") === (modelData[0] === "here")
          tip: ({ title: modelData[1].charAt(0).toUpperCase() + modelData[1].slice(1), words: modelData[2] }); onClicked: { book.take(line.at); book.screen(modelData[0]); Qt.callLater(book.hold) } } }
    }
  }
}
