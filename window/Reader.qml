import QtQuick
import QtWebEngine

// One open page. Each is served at an address of its own, so no two share storage.
Item {
  id: root
  required property int pageId
  required property var desk          // Main.qml
  property bool current: false
  property var given: null            // what the desk said about this page
  property bool ready: false
  property string last: ""
  readonly property bool full: view.isFullScreen
  readonly property bool playing: view.recentlyAudible
  readonly property string pageTitle: view.title
  visible: current

  signal asked(string what, var more)

  function load() {
    ready = false
    desk.act({ do: "open", id: pageId }, function(r) {
      if (r.failed) return
      given = r
      var first = WebEngine.script(), guest = WebEngine.script()
      first.name = "first"; first.injectionPoint = WebEngineScript.DocumentCreation; first.worldId = WebEngineScript.MainWorld
      first.sourceCode = r.boot || ";"
      guest.name = "guest"; guest.injectionPoint = WebEngineScript.DocumentCreation; guest.worldId = WebEngineScript.ApplicationWorld
      guest.sourceCode = r.guest
      view.userScripts.collection = [first, guest]
      last = ""
      if (view.url.toString() === r.url) view.reloadAndBypassCache()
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
    var got = function(s) { var v = null; try { v = JSON.parse(s) } catch (e) {} then(v, s) }
    if (ask[given.kind]) view.runJavaScript(ask[given.kind], WebEngineScript.MainWorld, got)
    else view.runJavaScript("artifactory.pull()", WebEngineScript.ApplicationWorld, got)
  }
  function pull(then) {
    if (!given || given.kind === "brief") return then ? then() : undefined
    snapshot(function(state, text) {
      if (!state || text === last) return then ? then() : undefined
      last = text
      desk.act({ do: "pull", id: pageId, state: state }, function(r) { if (r.failed) last = ""; if (then) then() })
    })
  }
  Timer { interval: 900; repeat: true; running: root.ready; onTriggered: if (root.current) root.pull() }
  onCurrentChanged: {
    if (current) { view.lifecycleState = WebEngineView.LifecycleState.Active; take() }
    else { photograph(); pull() }
  }
  function take() { view.forceActiveFocus() }
  function find(text, back) { view.findText(text, back ? WebEngineView.FindBackward : 0) }
  function photograph() {
    if (ready && view.width > 0)
      view.grabToImage(function(shot) { if (shot.saveToFile(desk.home + "/thumbs/" + root.pageId + ".png")) desk.act({ do: "shot" }) }, Qt.size(300, Math.round(300 * view.height / view.width)))
  }
  Timer { id: portrait; interval: 1800; onTriggered: if (root.current) root.photograph() }

  WebEngineView {
    id: view
    anchors.fill: parent
    zoomFactor: desk.zoom
    backgroundColor: root.given && root.given.kind === "markdown" ? desk.c.background : "white"  // a page that names no colour is on white paper
    opacity: root.ready ? 1 : 0
    Behavior on opacity { NumberAnimation { duration: 140 } }
    profile: desk.profile
    settings.fullScreenSupportEnabled: true
    settings.javascriptCanAccessClipboard: true
    settings.focusOnNavigationEnabled: false
    settings.scrollAnimatorEnabled: true
    settings.pdfViewerEnabled: true
    onFullScreenRequested: function(r) { r.accept() }
    onPermissionRequested: function(p) { p.permissionType === WebEnginePermission.PermissionType.ClipboardReadWrite ? p.grant() : p.deny() }
    onNavigationRequested: function(r) {
      if (!r.isMainFrame) return
      var bare = function(u) { return u.toString().split("#")[0] }
      if (root.given && bare(r.url) === bare(root.given.url)) return
      if (r.url.toString() === "about:blank") return
      r.reject()
      if (r.navigationType === WebEngineNavigationRequest.LinkClickedNavigation || r.navigationType === WebEngineNavigationRequest.FormSubmittedNavigation)
        root.asked("link", { url: r.url.toString() })
    }
    onNewWindowRequested: function(r) { if (r.userInitiated) root.asked("link", { url: r.requestedUrl.toString() }) }
    onLoadingChanged: function(i) {
      if (i.status === WebEngineView.LoadSucceededStatus) {
        root.ready = true
        if (root.current) root.take()
        portrait.restart()
      } else if (i.status === WebEngineView.LoadFailedStatus) desk.tell("Couldn't load the page: " + i.errorString, false)
    }
    onRenderProcessTerminated: function(how) { if (how !== WebEngineView.NormalTerminationStatus) { root.ready = false; desk.tell("The page crashed. Ctrl+R loads it again", false) } }
    onJavaScriptConsoleMessage: function(level, text) {
      if (!root.given || text.indexOf(root.given.nonce) !== 0) return
      try { var m = JSON.parse(text.slice(root.given.nonce.length)) } catch (e) { return }
      if (m.what === "up") { root.ready = true; if (root.current) root.take(); return }
      root.asked(m.what, m)
    }
  }
}
