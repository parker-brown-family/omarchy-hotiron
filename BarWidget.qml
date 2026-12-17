import QtQuick
import Quickshell
import qs.Commons
import qs.Ui

// The stack folded into the bar: how many pages are waiting for you.
Panel {
  id: root
  manageIpc: false

  property var service: null
  function resolveService() {
    var shell = bar ? bar.shell : null
    var found = shell && typeof shell.serviceFor === "function" ? shell.serviceFor(moduleName) : null
    if (found !== service) service = found
  }
  onBarChanged: resolveService()
  onModuleNameChanged: resolveService()
  Component.onCompleted: resolveService()
  Timer { interval: 1000; repeat: true; running: !root.service; onTriggered: root.resolveService() }

  readonly property string icon: "\u{F0E5C}"  // nf-md-layers_triple
  readonly property int waiting: service ? service.waiting : -1

  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: root.bar && root.bar.vertical || root.waiting < 1 ? root.icon : root.icon + " " + root.waiting
    active: root.waiting > 0
    horizontalMargin: 8.75
    verticalPadding: 8.75
    tooltipText: "Artifactory"
    onPressed: function(b) { if (root.service) root.service.open() }
  }
}
