import QtQuick
import QtQuick.Shapes

// The sign for an agent, as on the Do Everything Strap: an A and a G that share a leg, with a cursor in the A's
// doorway. On a filled button the sign is one colour, so a gap round the cursor keeps it apart from the legs.
Item {
  id: mark
  required property var win
  property bool filled: false
  property color ink: filled ? win.bg : win.ink
  property color light: filled ? "transparent" : win.hot
  implicitWidth: 18.5; implicitHeight: 16
  width: implicitWidth; height: implicitHeight
  Shape {
    anchors.fill: parent
    preferredRendererType: Shape.CurveRenderer
    ShapePath {
      strokeWidth: -1; fillColor: mark.ink
      PathSvg { path: mark.filled ? "M18.50 0.00 L4.39 0.00 L0.00 16.00 L3.48 16.00 L4.10 13.77 L4.10 10.56 L4.98 10.56 L6.66 4.43 L8.34 10.56 L9.22 10.56 L9.22 13.77 L9.54 14.94 L9.54 16.00 L18.50 16.00 L18.50 7.36 L12.42 7.36 L12.42 10.40 L15.14 10.40 L15.14 12.64 L12.39 12.64 L9.85 3.36 L18.50 3.36 Z M5.06 11.52 L5.06 16.00 L8.26 16.00 L8.26 11.52 Z"
        : "M18.50 0.00 L4.39 0.00 L0.00 16.00 L3.48 16.00 L6.66 4.43 L9.54 14.94 L9.54 16.00 L18.50 16.00 L18.50 7.36 L12.42 7.36 L12.42 10.40 L15.14 10.40 L15.14 12.64 L12.39 12.64 L9.85 3.36 L18.50 3.36 Z" }
    }
    ShapePath {
      strokeWidth: -1; fillColor: mark.light
      PathSvg { path: "M8.26 11.52 L8.26 16.00 L5.06 16.00 L5.06 11.52 Z" }
    }
  }
}
