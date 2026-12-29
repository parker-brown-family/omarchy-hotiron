import QtQuick
import "../window"

// Draws nothing. Works out where the strike's hammer and iron are, moment by moment, and prints it, for test_swing.py.
Item {
  id: probe
  QtObject { id: stub
    property var model: ({ strike: {}, ground: "" })
    property color bg: "black"; property color ink: "white"; property color hot: "orange"; property color bad: "red"; property color paneFill: "grey"
    property string family: "monospace"; property string black: "sans-serif"
    function notes(n) { return n + " notes" }
    function query(q, then) { then({}) } }
  Forge { id: f; win: stub; width: 1280; height: 800 }
  Component.onCompleted: {
    var cases = JSON.parse(Qt.application.arguments[Qt.application.arguments.length - 1]), out = []
    cases.forEach(function(c) {
      stub.model = { strike: c.strike, ground: "" }
      var tl = f.tl = f.timeline(c.kind, 0), S = tl.strikes, last = S[S.length - 1], seen = []
      for (var t = tl.hammer[1]; t < last + .3; t += 1 / 240) { var h = f.hammerAt(t), face = h.h + f.reach * Math.sin(h.a) - f.faceD * Math.cos(h.a), b = f.bendAt(t, face), P = f.spine(b), under = function(q) { return f.tip.z + q.z - f.ironT * Math.cos(q.a) - .56 }
        seen.push({ t: t, hand: h.h, angle: h.a * f.deg, over: face - f.ironTop(b), bend: b * f.deg, hot: under(P[0]), cold: under(P[P.length - 1]) }) }
      out.push({ strikes: S, fall: tl.swings[tl.swings.length - 1] * (1 - f.stroke.hang), touch: f.stroke.give * f.pk(), bent: f.bent * f.deg, up: f.ironUp * f.deg, seen: seen })
    })
    f.tl = null
    console.warn("SWING " + JSON.stringify(out))
    Qt.quit()
  }
}
