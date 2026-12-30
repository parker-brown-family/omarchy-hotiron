import QtQuick
import QtWebEngine

// One open page. Each is served at an address of its own, so no two share storage.
Item {
  id: root
  required property int pageId
  required property var win           // Main.qml
  property bool current: false
  property var given: null            // what the desk said about this page
  property bool ready: false
  property var apps: []               // running apps its agent named that the person hasn't been asked about yet
  property string last: ""
  property int looks: 0               // so an older look at the page can't undo a newer one
  property real touched: 0            // when the person last pressed something in the page
  property string pressed: ""         // the link to the web or the mail they pressed, if it was one
  function link(url) { var on = Date.now() - touched < 3000 ? pressed : ""; touched = 0; pressed = ""; asked("link", { url: url.toString(), pressed: on }) }
  readonly property bool full: view.isFullScreen
  function unfull() { view.triggerWebAction(WebEngineView.ExitFullScreen) }
  readonly property bool focused: view.activeFocus
  property bool wanted: false         // take the keyboard once it is up
  visible: current

  signal asked(string what, var more)
  property var bits: ({})             // a pasted picture arrives in parts
  property var media: ({})            // what was pressed on the page: its file once that is known, and what to do with it then
  property bool held: false           // the button is still down on it
  readonly property alias engine: view
  function got(key, r) {
    var m = media[key]
    if (!m) return
    m.file = r && r.uri ? r : null; m.known = true
    act(key)
  }
  function act(key) {
    var m = media[key]
    if (!m || !m.known) return
    if (!m.file && (m.zoom || m.drag)) { win.tell("That one can't be taken out of its page", false); if (m.zoom) guest("unzoom()") }
    else if (m.zoom) { var z = view.zoomFactor, p = view.mapToItem(win.roomItem, m.zoom.x * z, m.zoom.y * z); win.grow(root, { x: p.x, y: p.y, w: m.zoom.w * z, h: m.zoom.h * z }, m.file) }
    else if (m.drag && held) win.carry(m.file)
    else if (!m.drag) return            // only pressed so far
    delete media[key]
  }
  function gather(m, then) {
    var got = bits[m.key] = bits[m.key] || []
    got[m.n] = m.part
    if (got.filter(function(x) { return x !== undefined }).length < m.of) return
    delete bits[m.key]
    then(got.join(""))
  }
  function guest(code, then) { if (ready) view.runJavaScript("hotiron." + code, WebEngineScript.ApplicationWorld, then || function() {}); else if (then) then(null) }
  // A note still being written goes in first, and gets a moment to reach the file.
  // `then` hears false when a pasted picture never got into its note.
  function finish(then) { settle.then = then; settle.tries = 0; settle.done = false; settle.look() }
  Timer {
    id: settle
    property var then: null
    property int tries: 0
    property bool done: false
    interval: 250
    function look() { root.guest("finish()", function(ok) { settle.done = ok !== false; settle.restart() }) }
    onTriggered: {
      if (!done && ++tries < 40) return look()
      var f = then; then = null
      if (f) f(done)
    }
  }

  // Two spellings of one address are the same: the desk writes a space in a folder's name as %20, and the engine reads it back as a space.
  function bare(u) { return Qt.url(u.toString()).toString().split("#")[0] }
  // A page that never comes up is said to be one, not left as an empty frame.
  Timer { interval: 15000; running: root.current && root.given !== null && !root.ready; onTriggered: { console.warn("hotiron: page " + root.pageId + " has not loaded in 15 seconds"); win.tell("This page hasn't loaded. Ctrl+R tries again", false) } }
  function load() {
    ready = false
    win.act({ do: "open", id: pageId }, function(r) {
      if (r.failed) return
      given = r
      apps = r.apps || []
      var first = WebEngine.script(), guest = WebEngine.script()
      first.name = "first"; first.injectionPoint = WebEngineScript.DocumentCreation; first.worldId = WebEngineScript.MainWorld
      first.sourceCode = r.boot || ";"
      guest.name = "guest"; guest.injectionPoint = WebEngineScript.DocumentCreation; guest.worldId = WebEngineScript.ApplicationWorld
      guest.sourceCode = r.guest
      view.userScripts.collection = [first, guest]
      last = ""
      if (bare(view.url) === bare(r.url)) view.reloadAndBypassCache()
      else view.url = r.url
    })
  }
  Component.onCompleted: load()

  readonly property var ask: ({
    // Built by the briefing skill: it saves itself, and knows what was scrolled past.
    brief: "(function(){var b=window.BriefReading,n=window.BriefNotes;if(!n)return '';if(b)b.checkpoint();var s=n.snapshot();"
      + "s.passed=b?(b.summary().split('\\n').filter(function(l){return l.indexOf('Scrolled past:')===0})[0]||''):'';return JSON.stringify(s)})()",
    // Older pages with the notes kit keep their notes in the browser.
    kit: "(function(){var f=window.NOTES_FILE||location.pathname.split('/').pop()||'decision-brief.html';"
      + "function g(k,id){try{var v=JSON.parse(localStorage.getItem(k+f)||'null');if(v&&typeof v==='object'&&!Array.isArray(v))return v}catch(e){}"
      + "try{return JSON.parse(document.getElementById(id).textContent||'{}')}catch(e){return {}}}"
      + "var p=document.querySelector('.notes-persistence');if(p)p.textContent='Saved in this file';"
      + "return JSON.stringify({notes:g('notes:','report-notes'),concurs:g('concurs:','report-concurs'),label:f,"
      + "anchors:[].map.call(document.querySelectorAll('.notable'),function(e){return {nid:e.dataset.nid,title:e.dataset.ntitle}})})})()"
  })
  // What the page shows now, as an object, or null when it isn't up.
  function snapshot(then) {
    if (!given || !ready) return then(null)
    var nonce = given.nonce
    var got = function(s) { var v = null; try { v = JSON.parse(s); if (v) v.at = [nonce, ++root.looks] } catch (e) {} then(v, s) }
    if (ask[given.kind]) view.runJavaScript(ask[given.kind], WebEngineScript.MainWorld, got)
    else view.runJavaScript("hotiron.pull()", WebEngineScript.ApplicationWorld, got)
  }
  function pull(then) {
    if (!given || given.kind === "brief") return then ? then() : undefined
    snapshot(function(state, text) {
      if (!state || text === last) return then ? then() : undefined
      last = text
      win.act({ do: "pull", id: pageId, state: state }, function(r) { if (r.failed) last = ""; if (then) then() })
    })
  }
  Timer { interval: 900; repeat: true; running: root.ready; onTriggered: if (root.current) root.pull() }
  onCurrentChanged: {
    if (current) view.lifecycleState = WebEngineView.LifecycleState.Active
    else { wanted = false; pull(function() { if (!root.current) { root.guest("rest()"); asleep.restart() } }) }
  }
  // Left behind: its sound and film stop, and then so does the rest of it, until you come back.
  Timer { id: asleep; interval: 2000; onTriggered: if (!root.current) view.lifecycleState = WebEngineView.LifecycleState.Frozen }

  // ---- a page that stopped drawing is woken ----
  // The engine can stop drawing a page while its window is away (on another workspace, behind a tab) and not start
  // again when the window comes back: the page shows its last picture and won't scroll until Hotiron is restarted.
  // So while this page is in front of a window in use, it is asked once a second to draw one frame, and says how many
  // it has drawn. One that drew nothing since the last ask is woken: hidden and shown to the engine, made Active again,
  // and moved a pixel and back, which makes it draw anew. One still not drawing two seconds later is loaded again;
  // its notes are in the file already, and a note half typed waits in the browser for the page to come back.
  readonly property bool watched: current && ready && win.active && !win.striking
  property int seen: -1            // frames the page said it had drawn, at the last ask
  property bool answered: true
  property int misses: 0
  property bool woke: false
  property bool reloaded: false    // loaded again, and hasn't drawn since: a page that is only slow is never loaded over and over
  property int nudge: 0            // the pixel the view is moved by, for one frame
  onWatchedChanged: { seen = -1; answered = true; misses = 0; if (watched && current) { asleep.stop(); view.lifecycleState = WebEngineView.LifecycleState.Active } }
  Timer { id: pulse; interval: 1000; repeat: true; triggeredOnStart: true; running: root.watched; onTriggered: root.listen() }
  function listen() {
    if (!answered) return stuck(false)          // the last ask is still unanswered: nothing in the page is running
    answered = false
    guest("beat()", function(n) {
      root.answered = true
      if (typeof n !== "number" || !root.watched) return
      if (root.seen >= 0 && n <= root.seen) root.stuck(true)
      else if (root.seen >= 0) {
        if (root.woke) { root.woke = false; console.warn("hotiron: page " + root.pageId + " is drawing again"); win.tell("This page had stopped drawing, and was woken", true) }
        root.misses = 0; root.reloaded = root.given_up = false
      }
      root.seen = n
    })
  }
  property bool given_up: false    // the desk was told once that nothing here draws
  function stuck(heard) {
    if (++misses === 1) return wake(heard)
    // Opened again, its script answers, and still not one frame: it isn't slow, there is nothing to draw it with.
    if (reloaded && heard && misses >= 5 && !given_up) {
      given_up = true
      console.warn("hotiron: page " + pageId + " draws nothing even opened again")
      return win.query({ do: "blank", id: pageId }, function() {})
    }
    if (misses < 3 || reloaded) return
    console.warn("hotiron: page " + pageId + " still drew nothing after it was woken; loading it again")
    misses = 0; seen = -1; answered = true; woke = false; reloaded = true
    load()
    win.tell("This page had stopped drawing, so it was opened again. Your notes are as you left them", true)
  }
  function wake(heard) {
    // Written down, so the next time leaves evidence of what the engine and the window were doing.
    console.warn("hotiron: page " + pageId + " drew nothing for a second" + (heard ? "" : " and its script did not answer")
      + "; window visibility " + win.visibility + ", page lifecycle " + view.lifecycleState + ", engine recommends " + view.recommendedState + "; waking it")
    woke = true
    view.visible = false
    view.lifecycleState = WebEngineView.LifecycleState.Frozen
    view.lifecycleState = WebEngineView.LifecycleState.Active
    view.visible = true
    nudge = 1; unnudge.restart()
  }
  Timer { id: unnudge; interval: 120; onTriggered: root.nudge = 0 }
  // A hand's move, in the script world the page can't reach. Places are in the page's own pixels.
  function hand(move, args, then) {
    if (!ready) return then ? then(null) : undefined
    view.runJavaScript("hotiron.hand." + move + "(" + (args || []).map(function(a) { return JSON.stringify(a) }).join(",") + ")", WebEngineScript.ApplicationWorld, then || function() {})
  }
  function take() { wanted = true; if (ready) view.forceActiveFocus() }
  function find(text, back) { view.findText(text, back ? WebEngineView.FindBackward : 0) }
  function photograph() {
    // Reading pixels back off a busy graphics card stops the window, so once for each version of a page, and never over a film.
    if (!ready || view.width <= 0 || !given.photograph) return
    guest("playing()", function(on) {
      if (on || !root.current) return
      given.photograph = false
      view.grabToImage(function(shot) { shot.saveToFile(win.home + "/thumbs/" + root.pageId + ".png") }, Qt.size(300, Math.round(300 * view.height / view.width)))
    })
  }
  Timer { id: portrait; interval: 1800; onTriggered: if (root.current) root.photograph() }

  WebEngineView {
    id: view
    // Drawn at the screen's own size whatever the frame's size, so the page stays sharp (Main.qml, ui).
    width: parent.width * win.ui - root.nudge; height: parent.height * win.ui
    scale: 1 / win.ui; transformOrigin: Item.TopLeft
    zoomFactor: win.zoom
    // Ctrl and the wheel over the page are the engine's own: take what it chose, so it is kept and shown.
    onZoomFactorChanged: if (root.current && Math.abs(zoomFactor - win.zoom) > 0.01) win.zoom = Math.round(zoomFactor * 100) / 100
    backgroundColor: root.given && root.given.kind === "markdown" ? win.bg : "white"  // a page that names no colour is on white paper
    opacity: root.ready ? 1 : 0
    Behavior on opacity { NumberAnimation { duration: 140 } }
    profile: win.profile
    settings.fullScreenSupportEnabled: true
    settings.javascriptCanAccessClipboard: true
    settings.focusOnNavigationEnabled: false
    settings.scrollAnimatorEnabled: true
    settings.pdfViewerEnabled: true
    onFullScreenRequested: function(r) { r.accept() }
    onPermissionRequested: function(p) { p.deny() }  // a page may put words on the clipboard when pressed, and never read it
    onNavigationRequested: function(r) {
      if (!r.isMainFrame) return
      if (root.given && root.bare(r.url) === root.bare(root.given.url)) return
      if (r.url.toString() === "about:blank") return
      r.reject()
      var asked = r.navigationType === WebEngineNavigationRequest.LinkClickedNavigation || r.navigationType === WebEngineNavigationRequest.FormSubmittedNavigation
      if (asked && Date.now() - root.touched < 3000) root.link(r.url)
    }
    onNewWindowRequested: function(r) { if (r.userInitiated) root.link(r.requestedUrl) }
    onLoadingChanged: function(i) {
      if (i.status === WebEngineView.LoadSucceededStatus) {
        root.ready = true
        portrait.restart()
      } else if (i.status === WebEngineView.LoadFailedStatus) win.tell("Couldn't load the page: " + i.errorString, false)
    }
    onRenderProcessTerminated: function(how) { if (how !== WebEngineView.NormalTerminationStatus) { root.ready = false; if (win.sending === root.pageId) { win.sending = 0; win.callOff() } win.tell("The page crashed. Ctrl+R loads it again", false) } }
    onJavaScriptConsoleMessage: function(level, text) {
      if (!root.given || text.indexOf(root.given.nonce) !== 0) return
      try { var m = JSON.parse(text.slice(root.given.nonce.length)) } catch (e) { return }
      if (m.what === "up") { root.ready = true; if (root.current && root.wanted) root.take(); return }
      if (m.what === "touch") { root.touched = Date.now(); root.pressed = m.link || ""; return }
      if (m.what === "film") { said.show(m.said); return }
      if (m.what === "shut") { win.unzoom(); return }
      // A step of the gallery (, and .): a film fills the screen in the page, a picture grows over it as a click does.
      if (m.what === "shown") { if (!root.current) return; if (m.film) { win.unzoomNow(); said.show(m.said) } else win.counted(m.said); return }
      if (m.what === "attend") { win.act({ do: "attend", id: root.pageId, parts: m.parts }); return }
      if (m.what === "grab") { root.media = {}; root.media[m.key] = {}; root.held = true; return }
      if (m.what === "dropped") { root.held = false; return }
      if (m.what === "lost") return root.got(m.key, null)
      if (m.what === "file") { win.query({ do: "file", id: root.pageId, url: m.url }, function(r) { root.got(m.key, r) }); return }
      if (m.what === "bytes") return root.gather(m, function(all) { win.query({ do: "bytes", id: root.pageId, type: m.type, data: all }, function(r) { root.got(m.key, r) }) })
      if (m.what === "drag" || m.what === "zoom") { if (root.current && root.media[m.key]) { root.media[m.key][m.what] = m; root.act(m.key) } return }
      if (m.what === "picture") {
        root.gather(m, function(all) { win.act({ do: "picture", id: root.pageId, data: all }, function(r) {
          root.guest("pasted(" + JSON.stringify(m.key) + "," + JSON.stringify(r.path || "") + ")")
          if (r.path) win.tell("Picture kept with your note", true)
          else if (!r.said) win.tell("That picture couldn't be kept, so it isn't in your note", false)
        }) })
        return
      }
      root.asked(m.what, m)
    }
  }

  // What a film's key just did, over the film: its speed, its sound, where it went. The window's foot is hidden on the whole screen.
  Rectangle {
    id: said
    function show(t) { words.text = String(t).slice(0, 40); opacity = 1; fade.restart() }
    anchors { top: parent.top; horizontalCenter: parent.horizontalCenter; topMargin: 32 }
    width: words.implicitWidth + 36; height: 42; radius: 21
    color: Qt.rgba(0, 0, 0, 0.72)
    opacity: 0; visible: opacity > 0
    Behavior on opacity { NumberAnimation { duration: 160 } }
    Text { id: words; anchors.centerIn: parent; textFormat: Text.PlainText; color: win.hot; font { family: win.family; pixelSize: 18; bold: true } }
    Timer { id: fade; interval: 900; onTriggered: said.opacity = 0 }
  }
}
