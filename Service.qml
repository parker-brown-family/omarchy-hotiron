import QtQuick
import Quickshell
import Quickshell.Io

// Keeps the launcher entry in place and knows how many pages are waiting, from a
// file the stack writes. The window is a program of its own: nothing else of this
// runs while it is shut.
Item {
  id: root
  property var shell: null
  property var manifest: null
  readonly property string pluginDir: decodeURIComponent(String(Qt.resolvedUrl(".")).replace(/^(file|qs):\/\//, "").replace(/\/$/, ""))
  readonly property string stateDir: (Quickshell.env("XDG_STATE_HOME") || Quickshell.env("HOME") + "/.local/state") + "/artifactory"
  property int waiting: -1  // not known yet

  function open() { Quickshell.execDetached([pluginDir + "/bin/artifactory"]) }
  Component.onCompleted: Quickshell.execDetached([pluginDir + "/bin/artifactory", "setup", "--quiet"])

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

  IpcHandler {
    target: "artifactory"
    function open(): void { root.open() }
  }
}
