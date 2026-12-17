import QtQuick
import QtQuick.Effects

// The Strap's phosphor: full on the lit thing, faint on the card the light went
// down from. It sits behind its parent, so the parent's own fill keeps text readable.
Item {
  id: glow
  required property var win
  property bool lit: false
  property bool kin: false
  anchors.fill: parent
  z: -1
  opacity: lit ? 1 : kin ? 0.3 : 0
  visible: opacity > 0
  Behavior on opacity { NumberAnimation { duration: glow.lit ? 0 : 450; easing.type: Easing.OutQuad } }
  RectangularShadow { anchors.fill: parent; radius: 6; color: win.tint(win.phosphor, 0.75); blur: 20; spread: 4 }
  RectangularShadow { anchors.fill: parent; radius: 6; color: win.phosphor; blur: 8; spread: 2 }
}
