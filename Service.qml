import QtQuick
import Quickshell
import Quickshell.Io

// Starts the window, keeps the launcher entry in place, and knows how many pages are
// waiting, from a file the stack writes. Nothing else of this runs while the window is shut.
Item {
  id: root
  property var shell: null
  property var manifest: null
  readonly property string pluginDir: decodeURIComponent(String(Qt.resolvedUrl(".")).replace(/^(file|qs):\/\//, "").replace(/\/$/, ""))
  readonly property string stateDir: (Quickshell.env("XDG_STATE_HOME") || Quickshell.env("HOME") + "/.local/state") + "/hotiron"
  property int waiting: -1  // not known yet

  // The window's own process, a child of this shell: that is how Terminal Delight knows
  // the notes came from here and not from some program using the name.
  // It also says here when the person presses the agent button: a code, which Terminal Delight
  // then asks about, so the new agent opens without asking them again. Only this process writes this pipe.
  Process {
    id: reader
    onExited: settler.running = true
    stdout: SplitParser { onRead: function(line) { var m = /^hotiron-pressed ([0-9a-f]{32})$/.exec(line); if (m) root.presses[m[1]] = Date.now() } }
  }
  property var presses: ({})
  function wasPressed(code) {
    var at = presses[code]
    delete presses[code]
    return at !== undefined && Date.now() - at < 10000
  }
  // Notes still waiting at Terminal Delight's door when the window closes: this hears what became of them, then ends.
  Process { id: settler; command: [root.pluginDir + "/bin/hotiron", "settle"] }
  function open(id) {
    if (reader.running) { Quickshell.execDetached([pluginDir + "/bin/hotiron"]); return }
    reader.command = [pluginDir + "/bin/hotiron", "window"].concat(/^\d+$/.test(id || "") ? [id] : [])
    reader.running = true
  }
  Component.onCompleted: { Quickshell.execDetached([pluginDir + "/bin/hotiron", "setup", "--quiet"]); settler.running = true }

  FileView {
    id: count
    path: root.stateDir + "/bar.json"
    watchChanges: true
    printErrors: false
    onFileChanged: reload()
    onLoaded: { try { var n = JSON.parse(text()).waiting; root.waiting = typeof n === "number" ? n : -1 } catch (e) { root.waiting = -1 } }
    onLoadFailed: later.start()
  }
  Timer { id: later; interval: 5000; onTriggered: count.reload() }

  // The window was open when the last shell went: a restart or a plugin reload took it down, not the person,
  // so it opens again. Read once, as the shell starts; the window clears it when the person closes it.
  FileView {
    path: root.stateDir + "/was-open"
    printErrors: false
    onLoaded: if (!reader.running) root.open("")
  }

  // Nothing here may lead to a send or open an agent: any program can call these.
  IpcHandler {
    target: "hotiron"
    function open(id: string): string { if (!reader.running) root.open(id); return "yes" }
    // Yes once, for a code the window's own process said it made for a press.
    function pressed(code: string): string { return root.wasPressed(code) ? "yes" : "no" }
    function started(pid: string): string { return [reader, settler].some(function(p) { return p.running && String(p.processId) === pid }) ? "yes" : "no" }
  }
}
