import QtQuick

// A round gel button that shows one glyph and no words: the cog for the settings, the question mark for the keys.
// The cog is drawn, not taken from a font, so it looks the same on every machine. What it does is in its tooltip.
Rectangle {
  id: button
  required property var win
  property string glyph: "cog"             // "cog", or any single character
  property var tip: null                   // { title, words, keys }
  property int size: 30
  signal clicked()
  readonly property bool lit: mouse.containsMouse
  readonly property color ink: lit ? win.hot : win.ink
  width: size; height: size; radius: size / 2
  border { width: 1; color: lit ? win.hot : win.tint(win.ink, 0.24) }
  gradient: Gradient {
    GradientStop { position: 0; color: button.win.tint(button.win.ink, button.lit ? 0.22 : 0.15) }
    GradientStop { position: 0.55; color: button.win.tint(button.win.ink, 0.06) }
    GradientStop { position: 1; color: button.win.tint(button.lit ? button.win.hot : button.win.ink, button.lit ? 0.18 : 0.04) }
  }
  // the wet line along the top of the gel
  Rectangle { x: button.size * 0.22; y: 2; width: button.size * 0.56; height: Math.max(2, button.size * 0.12); radius: height / 2; color: Qt.rgba(1, 1, 1, button.lit ? 0.22 : 0.13) }

  Canvas {
    id: cog
    visible: button.glyph === "cog"
    anchors.centerIn: parent
    width: Math.round(button.size * 0.58); height: width
    antialiasing: true
    property color ink: button.ink
    onInkChanged: requestPaint()
    onPaint: {
      var c = getContext("2d"), r = width / 2, teeth = 8, outer = r, inner = r * 0.74, hole = r * 0.32
      c.reset(); c.translate(r, r); c.fillStyle = ink
      c.beginPath()
      for (var i = 0; i < teeth; i++) {  // each tooth is a flat top with sloped sides
        var a = i * 2 * Math.PI / teeth, w = Math.PI / teeth
        c.lineTo(inner * Math.cos(a - w * 0.62), inner * Math.sin(a - w * 0.62))
        c.lineTo(outer * Math.cos(a - w * 0.34), outer * Math.sin(a - w * 0.34))
        c.lineTo(outer * Math.cos(a + w * 0.34), outer * Math.sin(a + w * 0.34))
        c.lineTo(inner * Math.cos(a + w * 0.62), inner * Math.sin(a + w * 0.62))
      }
      c.closePath(); c.fill()
      c.globalCompositeOperation = "destination-out"
      c.beginPath(); c.arc(0, 0, hole, 0, 2 * Math.PI); c.fill()
    }
  }
  Text {
    visible: button.glyph !== "cog"
    anchors.centerIn: parent; anchors.verticalCenterOffset: 1
    text: button.glyph; textFormat: Text.PlainText; color: button.ink
    font { family: button.win.family; pixelSize: Math.round(button.size * 0.56); bold: true }
  }
  MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
    onClicked: { button.win.tipHide(button); button.clicked() }
    onContainsMouseChanged: containsMouse ? button.win.tipShow(button, button.tip) : button.win.tipHide(button) }
}
