import QtQuick
import "../window"

// Draws nothing. Builds the frame for each case it is given and prints the line, for test_hearth.py.
Item {
  id: probe
  width: 1200; height: 900
  QtObject {
    id: stub
    property bool wide: true
    property var page: null
    property string at: "page"
    property color phosphor: "orange"
    property color bg: "black"
    property color paneFill: "grey"
    function colourOf(p, open) { return "orange" }
    function tint(c, a) { return c }
  }
  Hearth { id: h; win: stub }
  Component.onCompleted: {
    var cases = JSON.parse(Qt.application.arguments[Qt.application.arguments.length - 1]), out = []
    for (var i = 0; i < cases.length; i++) {
      var c = cases[i]
      stub.wide = c.wide
      h.pane = Qt.rect(c.pane[0], c.pane[1], c.pane[2], c.pane[3]); h.card = Qt.rect(c.card[0], c.card[1], c.card[2], c.card[3])
      out.push(h.line.map(function(p) { return [Math.round(p.x * 10) / 10, Math.round(p.y * 10) / 10] }))
    }
    console.warn("LINES " + JSON.stringify(out))
    Qt.quit()
  }
}
